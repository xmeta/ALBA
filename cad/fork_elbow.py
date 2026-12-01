"""Two-sided spindle / fixed fork trade screen; not released CAD or stiffness proof.
Keep the rotor bearing stations and masses from the load-filtered cantilever
comparison. Add a second support rather than claiming that a pin is massless.
All coordinates mm except explicitly SI fields. Static proof + sampled load.
"""
import argparse
import itertools
import json
import math
from pathlib import Path
from envelope import ROOT, load_model, Part, clearance
from refine_layout import CANDIDATES, candidate_parts
from elbow_stack import report as baseline_report, annular_mass
from lightweight_elbow import report as trade_report, BEARINGS, RESERVE_KG, STRESS_SCREEN_MPA


def pin_reactions(loads, a, b):
    """Scalar same-direction signed point loads, supports a,b, units N/mm."""
    if not all(math.isfinite(x) for x in (a,b)) or not a < b:
        raise ValueError('invalid support positions')
    if any(not (math.isfinite(f) and a <= z <= b) for z,f in loads):
        raise ValueError('load outside span or nonfinite')
    return (-sum(f*(b-z)/(b-a) for z,f in loads),
            -sum(f*(z-a)/(b-a) for z,f in loads))


def section_moment(loads, a, b, x):
    ra,_=pin_reactions(loads,a,b)
    if not a<=x<=b: raise ValueError('section outside span')
    return ra*(x-a)+sum(f*max(0.,x-z) for z,f in loads)


def rotor_to_shaft(force, z, spacing):
    # Rotor force transfers to shaft at the two bearing centers, preserving force/moment.
    a,b=-spacing/2,spacing/2
    return [(a,force*(b-z)/spacing),(b,force*(z-a)/spacing)]


def fork_parts(m,reach,width,thickness,post_radius,d,a,b):
    # Local fixed fork envelope at q1=0 (elbow center at L1,0).
    x=m.arm.L1*1000
    return [Part('near_rail','fork',(x-reach,0),(x,0),width/2,a,thickness/2),
           Part('far_rail','fork',(x-reach,0),(x,0),width/2,b,thickness/2),
           Part('post','fork',(x-reach,0),(x-reach,0),post_radius,(a+b)/2,(b-a)/2),
           *[Part(n,'fork',(x,0),(x,0),d/2+3,z,thickness/2) for n,z in [('near_collar',a),('far_collar',b)]]]


def local_pairs(m,parts,q2):
    existing=candidate_parts(m,0.,q2,CANDIDATES['reduced_chord_and_offset'])
    return [(p,q) for p,q in itertools.product(parts,existing) if q.group in {'upper','remote_end','remote_span','fore'}]

def _candidate(m, ref, f, reach, width, thickness, post_radius):
    # Same bearings, rotating parts, and existing insert allocations. The added
    # fork is intentionally not treated as a mass-free boundary condition.
    bearing=next(b for b in BEARINGS if b.name==ref['bearing'])
    spacing=ref['spacing_mm']; d=bearing.bore_mm; di=ref['shaft_id_mm']
    offset=CANDIDATES['reduced_chord_and_offset'].forearm_z_mm
    a=min(ref['root_z_mm'],-(m.belts.remote_width*500+4+3+thickness/2))
    b=offset+9+3+thickness/2
    proof=m.belts.remote_proof_reaction
    components=dict(ref['components_kg'])
    # Shaft crosses the added far support; both ends extend through half plate.
    components['shaft']=annular_mass(d/2,di/2,b-a+thickness,7850.)
    # Separate allocations; collar and rail overlap can overcount mass. Real
    # post attachments, fillets, bolts, retention and upper bridge are absent.
    components['two_fork_rails_proxy']=2*reach*width*thickness*1e-9*2810.
    components['fork_post_proxy']=math.pi*post_radius**2*(b-a)*1e-9*2810.
    components['two_support_collars_proxy']=2*annular_mass(d/2+3,d/2,thickness,2810.)
    load_cases=[rotor_to_shaft(proof,0.,spacing),rotor_to_shaft(f,offset,spacing)]
    stations=sorted({a,b,-spacing/2,spacing/2})
    # Independent vector directions: sum absolute scalar influence values.
    moment=max(sum(abs(section_moment(loads,a,b,x)) for loads in load_cases) for x in stations)/1000
    reactions=[sum(abs(pin_reactions(loads,a,b)[j]) for loads in load_cases) for j in range(2)]
    I=math.pi/64*(d**4-di**4)*1e-12
    shaft_stress=moment*(d/2000)/I/1e6
    # Single isolated rail, worst transverse in-plane force, no post flexibility.
    # Not an upper bound on assembled deflection or stress.
    rail_I=thickness*width**3/12
    rail_load=max(reactions)
    rail_stress=rail_load*reach*(width/2)/rail_I
    rail_deflection=rail_load*reach**3/(3*70000*rail_I)
    parts=fork_parts(m,reach,width,thickness,post_radius,d,a,b)
    static_min=float('inf'); moving_min=float('inf'); sampled_min=float('inf'); worst=None
    # Fixed relative to upper arm, so q1=0 sufficient for these LOCAL interfaces.
    # Forearm distances are 1-Lipschitz in point displacement; outer radius
    # L2+15+9 mm is conservative for represented forearm capsules.
    for q2 in range(-150,151,5):
        for p,q in local_pairs(m,parts,q2):
            gap=clearance(p,q)
            if gap<sampled_min:
                sampled_min=gap; worst=[p.name,q.name,q2]
            if q.group=='fore':
                # exact axial separation if sufficient, otherwise grid gap + debit
                axial=abs(p.z-q.z)-p.half-q.half
                debit=(m.arm.L2*1000+24)*math.radians(2.5)
                moving_min=min(moving_min,max(axial,gap-debit))
            else:static_min=min(static_min,gap)
    # max(axial,gap-debit) is a valid lower bound on signed clearance, including
    # the negative overlap proxy (the piecewise clearance is Lipschitz in xy).
    gap=min(static_min,moving_min)
    total=sum(components.values())
    budget=ref['subtotal_kg']+ref['budget_remaining_after_reserve_kg']+RESERVE_KG
    flags={'mass_with_reserve':total+RESERVE_KG<=budget,
           'radial_ratio':ref['exploratory_filters']['radial_ratio'],
           'shaft_bending':shaft_stress<=STRESS_SCREEN_MPA,
           'local_proxy_gap':gap>=m.geometry.link_belt_separation_min*1000,
           'isolated_rail_stress_hypothesis':rail_stress<=STRESS_SCREEN_MPA}
    return dict(reach_mm=reach,rail_width_mm=width,rail_thickness_mm=thickness,post_radius_mm=post_radius,
                support_z_mm=[a,b],components_kg=components,subtotal_kg=total,
                extra_mass_vs_cantilever_kg=total-ref['subtotal_kg'],
                support_reaction_screen_N=reactions,shaft_moment_screen_Nm=moment,
                unnotched_shaft_stress_MPa=shaft_stress,isolated_rail_stress_MPa=rail_stress,
                isolated_rail_deflection_mm=rail_deflection,local_static_gap_mm=static_min,local_sampled_min_gap_mm=sampled_min,local_sampled_worst_pair_and_q2=worst,
                local_forearm_continuous_gap_lower_mm=moving_min,local_proxy_gap_lower_mm=gap,
                exploratory_filters=flags,all_exploratory_filters=all(flags.values()))


def report(m):
    trade=trade_report(m)
    ref=min((r for r in trade['cases'] if r['exploratory_filters']['radial_ratio'] and r['exploratory_filters']['nominal_bending']),key=lambda r:r['subtotal_kg'])
    f=max(r['sampled_distal_resultant_N'] for r in baseline_report(m)['loads'])
    rows=[_candidate(m,ref,f,*p) for p in itertools.product((60.,80.),(12.,20.,28.),(4.,6.),(4.,6.))]
    return dict(status='FORK_TRADE_ONLY_OPEN',reference=ref,budget_kg=trade['budget_kg'],reserve_kg=RESERVE_KG,
                reference_reduction_required_kg=-ref['budget_remaining_after_reserve_kg'],case_count=len(rows),
                passing_count=sum(r['all_exploratory_filters'] for r in rows),cases=rows,
                scope='Ideal two-pin spindle; same rotor bearing loads. Independent proof plus sampled distal resultant. Local fork vs upper/remote/forearm envelopes only, q2 continuous lower bound for represented geometry. No base, payload, connection block, shaft retention, tooth geometry, tolerances, or assembled stiffness; rail bending assumes a fixed root, post and bridge flexibility omitted. 150 MPa is a comparison hypothesis, not an aluminium allowable. Added mass allocations can overlap; not actual CAD mass or a lower bound. No adoption.')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--report',type=Path,default=ROOT/'results/cad_fork_elbow.json');args=ap.parse_args()
    args.report.write_text(json.dumps(report(load_model(ROOT/'config/nominal.toml')),indent=2)+'\n')
