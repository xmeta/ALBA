"""THK RE outer-ring-rotation elbow trade. Only conditional section screens.
Units mm, N, kg. No selection, qualification or actual CAD mass claim.
"""
import argparse
from dataclasses import dataclass,asdict,replace
import itertools
import json
import math
from pathlib import Path
from envelope import ROOT,load_model,Part,clearance
from refine_layout import CANDIDATES,candidate_parts,pair_lower_bounds
from elbow_stack import report as baseline_report,annular_mass
from lightweight_elbow import BEARINGS,RESERVE_KG
from fork_elbow import fork_parts,local_pairs,report as fork_report
from adaptive_gap import certify,moving_radius

CATALOG='https://tech.thk.com/en/products/pdfs/en_a18_026.pdf#page=2'
FORMULA='https://tech.thk.com/en/products/pdf/en_b18_008.pdf#page=1'
@dataclass(frozen=True)
class Ring:
    name:str; d:float; D:float; dp:float; B:float; ds_max:float; Dh_min:float
    C_N:float; C0_N:float; mass_kg:float
RINGS=(Ring('RE 2008',20,36,29,8,24.5,32.5,3230,3100,.04),
       Ring('RE 2508',25,41,34,8,29.5,37.5,3630,3830,.05),
       Ring('RE 3010',30,55,43.5,10,37.5,48.5,7350,8360,.12),
       Ring('RE 3510',35,60,48.5,10,42.5,53.5,7640,9120,.13),
       Ring('RE 4010',40,65,53.5,10,47.5,58.5,8330,10600,.16))


def equivalent_radial(Fr,M_Nmm,Fa,dp):
    if not all(math.isfinite(x) and x>=0 for x in (Fr,M_Nmm,Fa,dp)) or dp<=0: raise ValueError('invalid load')
    return Fr+2*M_Nmm/dp+.44*Fa


def _evaluate(m,b,z,offset,base):
    # Private study data derived from the caller's m in report only.
    # Inner ring fixed and clamped both sides; outer ring rotates. Annular
    # mass proxies exclude bolt patterns, actual teeth and attachment bridges.
    half=b.B/2; root=min(-19.5,z-half-3); wall=2.5; flange=2.
    hub=b.D/2+wall; rim_inner=31.; rim_outer=34.5
    if not (hub<rim_inner and z-half>=-12.5 and z+half<=12.5 and z+half+flange<offset):
        return dict(bearing=b.name,ring_z_mm=z,forearm_z_mm=offset,status='INCOMPATIBLE_STATIONS')
    steel=7850.; alu=2810.; r=b.d/2; ri=r-3
    mass={'ring_catalogue':b.mass_kg,'steel_stub':annular_mass(r,ri,z+half+flange-root,steel),
          'two_inner_clamp_shoulders':2*annular_mass(b.ds_max/2,r,flange,steel),
          'outer_seat':annular_mass(hub,b.D/2,b.B,alu),
          'two_outer_clamp_shoulders':2*annular_mass(hub,b.Dh_min/2,flange,alu),
          'rotor_extension':annular_mass(hub,b.D/2,offset-(z+half+flange),alu),
          'rim':annular_mass(rim_outer,rim_inner,25,alu),
          'web':annular_mass(rim_inner,hub,2.5,alu),
          'inserts':2*annular_mass(8.8,6,m.bond.bond_overlap_mm,alu)}
    # Web at z=ring center; rim full 25 mm covers it. No volume overlap with seat.
    proof=m.belts.remote_proof_reaction; f=max(x['sampled_distal_resultant_N'] for x in base['loads'])
    Fr=proof+f; M=proof*abs(z)+f*abs(offset-z); P=equivalent_radial(Fr,M,0.,b.dp)
    static_ratio=b.C0_N/P
    # Local ideal cantilever root before ring; bearing moment transmitted
    # through inner-ring seat. Same independent force sum, no notch or contact stresses.
    moment=(proof*abs(root)+f*abs(offset-root))/1000
    I=math.pi/4*((r/1000)**4-(ri/1000)**4)
    stress=moment*r/1000/I/1e6
    layout=replace(CANDIDATES['reduced_chord_and_offset'],forearm_z_mm=offset)
    existing=candidate_parts(m,0,0,layout); E=(m.arm.L1*1000,0.)
    # Full disk proxies at new coaxial stations. Only compare to upper and fore
    # spars; bearing-to-rim/drive contact intentionally excluded. Stub-to-rotor
    # nesting specified by annular station dimensions, not these full disks.
    parts=[Part('fixed_stub','new',E,E,b.ds_max/2,(root+z+half+flange)/2,(z+half+flange-root)/2),
           Part('outer_seat_extension','new',E,E,hub,(z-half-flange+offset)/2,(offset-z+half+flange)/2)]
    gaps=[dict(pair=p.name+' / '+q.name,gap_mm=clearance(p,q)) for p,q in itertools.product(parts,existing) if q.group in ('upper','fore')]
    # Circular disks centered at E have rotation-invariant distance to either
    # spar group. Also retain all old represented pair bounds for this layout.
    local=min(x['gap_mm'] for x in gaps); old=pair_lower_bounds(m,layout)[0]['lower_bound_mm']
    total=sum(mass.values()); budget=base['mass']['available_combined_elbow_budget_kg']
    flags=dict(mass_with_reserve=total+RESERVE_KG<=budget,proof_ratio_2=static_ratio>=2,
               local_proxy_gap=min(local,old)>=4.,root_stress_hypothesis=stress<=150.)
    return dict(bearing=b.name,ring_z_mm=z,forearm_z_mm=offset,status='TRADE_ONLY_OPEN',
                components_kg=mass,subtotal_kg=total,remaining_after_reserve_kg=budget-total-RESERVE_KG,
                radial_force_screen_N=Fr,tilting_moment_screen_Nm=M/1000,axial_force_assumed_N=0.,
                equivalent_radial_N=P,C0_over_proof_plus_sampled=static_ratio,
                root_stress_proxy_MPa=stress,local_pairs=gaps,local_gap_mm=local,
                old_pair_lower_mm=old,combined_gap_lower_mm=min(local,old),filters=flags,passes=all(flags.values()))


def adaptive_fork(m):
    fr=fork_report(m); x=max(fr['cases'],key=lambda r:r['local_proxy_gap_lower_mm'])
    ref=fr['reference']; b=next(b for b in BEARINGS if b.name==ref['bearing'])
    parts=fork_parts(m,x['reach_mm'],x['rail_width_mm'],x['rail_thickness_mm'],x['post_radius_mm'],b.bore_mm,*x['support_z_mm'])
    pairs=local_pairs(m,parts,0.); out=[]; E=(m.arm.L1*1000,0.)
    for p,q in pairs:
        if q.group!='fore':
            v=clearance(p,q); r=dict(status='PROVEN_PROXY' if v>=3 else 'VIOLATION_SAMPLE',lower_mm=v,sample_min_mm=v,samples=1)
        else:
            def g(a):
                return clearance(p,next(v for v in candidate_parts(m,0.,a,CANDIDATES['reduced_chord_and_offset']) if v.name==q.name))
            r=certify(g,moving_radius(q,E),abs(p.z-q.z)-p.half-q.half)
        out.append(dict(pair=p.name+' / '+q.name,**r))
    status='VIOLATION_SAMPLE' if any(r['status']=='VIOLATION_SAMPLE' for r in out) else ('UNPROVEN' if any(r['status']=='UNPROVEN' for r in out) else 'PROVEN_PROXY')
    return dict(candidate={k:x[k] for k in ('reach_mm','rail_width_mm','rail_thickness_mm','post_radius_mm','support_z_mm')},prior_lower_mm=x['local_proxy_gap_lower_mm'],status=status,lower_mm=min(r['lower_mm'] for r in out),sample_min_mm=min(r['sample_min_mm'] for r in out),pairs=out)


def report(m):
    base=baseline_report(m); cases=[_evaluate(m,b,z,o,base) for b,z,o in itertools.product(RINGS,(0.,5.),(30.,35.))]
    valid=[r for r in cases if r['status']=='TRADE_ONLY_OPEN']
    return dict(status='MOMENT_TRADE_ONLY_OPEN',catalogue_source=CATALOG,formula_source=FORMULA,edition='515-1E',accessed='2026-12-01',catalogue=[asdict(b) for b in RINGS],
                budget_kg=base['mass']['available_combined_elbow_budget_kg'],reserve_kg=RESERVE_KG,case_count=len(cases),compatible_count=len(valid),passing_count=sum(r['passes'] for r in valid),cases=cases,adaptive_fork=adaptive_fork(m),
                scope='Independent 2 kN proof plus sampled distal resultant, not actual simultaneous load or comprehensive operating bound. THK equivalent radial formula, axial load assumed zero. Proof ratio 2 is comparison only; THK guidance 2 without impact/vibration, 5 with, recommends >=7 considering dynamic performance. 4 mm proxy threshold includes hypothetical 1 mm debit. No fatigue, bolt/clamp, bridge, fit, preload, deformation, actual teeth, cable, full CAD or mass acceptance.')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--report',type=Path,default=ROOT/'results/cad_moment_elbow.json');args=ap.parse_args()
    args.report.write_text(json.dumps(report(load_model(ROOT/'config/nominal.toml')),indent=2)+'\n')
