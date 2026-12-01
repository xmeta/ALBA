"""Same-mass normal/stop remote tension study. No operating authorization."""
import argparse
from dataclasses import replace
import itertools
import json
import math
from pathlib import Path
from fore_insert_trade import report as regenerate
from envelope import ROOT,load_model
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from remote_inertia_drag import FRACTIONS,DRAGS,move_bound
from integrated_elbow import MOVES
from elbow_tension_sensitivity import COMMON_N,tension_state
from elbow_bearing_reactions import force_bound
from domestic_axial_trade import project
from system_trade import distal_coefficients

VERSION='alba-fore-remote-envelope-v2'
STOP_TIMES=(.1,.2,.5)
SPEED_SCOPES=('benchmark','configured')

def screen(m,normal,stop,F,Fs,P,K,support):
    radius=m.belts.remote_teeth*m.belts.pitch/(2*math.pi)
    peak=max(normal,stop);R=2*P
    n=tension_state(normal,radius,P);s=tension_state(stop,radius,P)
    both=n['low_span_N']>0 and s['low_span_N']>0
    loads=None
    if both:
        a=project(support,F,R,31.);b=project(support,Fs,R,31.)
        loads={k:max(a[k],b[k]) for k in a}
    # Proof reference is merely arithmetic; never an established allowable.
    margin=m.belts.remote_proof_reaction-R
    return dict(common_N=P,normal_low_N=n['low_span_N'],stop_low_N=s['low_span_N'],
        combined_high_N=P+peak/(2*radius),normal_positive=n['low_span_N']>0,stop_positive=s['low_span_N']>0,
        combined_positive=both,conditional_belt_reaction_N=R if both else None,
        arithmetic_proof_reference_margin_N=margin if both else None,
        positive_and_strictly_below_proof_reference=both and margin>0,
        conditional_combined_support_upper_bounds=loads,
        conditional_full_bound_cut_demand_MPa=1000*peak/K if K>0 else None,
        actual_feasibility=None)

def evaluate(m,c,K):
    M,C,I=c['fore_mass_com_I'];alt=replace(m,arm=replace(m.arm,m2=M,c2=C,I2=I))
    s,root,ro=(10.,-22.,8.5) if c['bearing']=='61903-2RS1' else (12.,-24.,10.)
    support=dict(support_z_mm=[-s,s],root_z_mm=root,shaft_radii_mm=[ro,6.])
    out=[]
    for b in c['benchmarks']:
        p,T=b['payload_kg'],b['T_s'];v=1.875*math.pi/3/T;a=10/math.sqrt(3)*math.pi/3/T**2
        B,H,G=distal_coefficients(alt,p);F=force_bound(alt,p,v,a)
        bench=dict(velocity_bound_rad_s=v,acceleration_bound_rad_s2=a)
        radius=m.belts.remote_teeth*m.belts.pitch/(2*math.pi)
        for f,D in itertools.product(FRACTIONS,DRAGS):
            moves={name:move_bound(alt,p,bench,delta,f,D) for name,delta in MOVES.items()}
            normal=max(moves.values())
            for scope,duration in itertools.product(SPEED_SCOPES,STOP_TIMES):
                sv=v if scope=='benchmark' else m.limits.link_absolute_speed_rad_s
                sa=sv/duration;Fs=force_bound(alt,p,sv,sa)
                stop=(B+f*m.drive.extra_inertia2)*sa+H*math.hypot(sa,sv*sv)+G+D
                out.append(dict(payload_kg=p,T_s=T,downstream_fraction=f,relative_drag_Nm=D,speed_scope=scope,stop_time_s=duration,
                    initial_speed_bound_rad_s=sv,normal_move_bounds_Nm=moves,normal_bound_Nm=normal,stop_bound_Nm=stop,
                    normal_force_bound_N=F,stop_force_bound_N=Fs,
                    strict_common_mean_lower_boundary_N=max(normal,stop)/(2*radius),
                    common_modes=[screen(m,normal,stop,F,Fs,P,K,support) for P in COMMON_N]))
    return dict(case_id=c['case_id'],design_key=c['design_key'],bearing=c['bearing'],
        fore_mass_com_I=c['fore_mass_com_I'],cut_minimum_moment_mm3=K,scenarios=out,
        actual_qualified=False,physical_gates='OPEN')

def summary(cases):
    rows={}
    for c in cases:
        for z in c['scenarios']:
            for p in z['common_modes']:
                key=(z['payload_kg'],z['speed_scope'],z['stop_time_s'],p['common_N'])
                a=rows.setdefault(key,dict(total=0,both=0,both_strict_reference=0,maximum_required_common_N=0.,minimum_low_span_N=None))
                a['total']+=1;a['both']+=p['combined_positive'];a['both_strict_reference']+=p['positive_and_strictly_below_proof_reference']
                a['maximum_required_common_N']=max(a['maximum_required_common_N'],z['strict_common_mean_lower_boundary_N'])
                lo=min(p['normal_low_N'],p['stop_low_N'])
                a['minimum_low_span_N']=lo if a['minimum_low_span_N'] is None else min(lo,a['minimum_low_span_N'])
    return [dict(payload_kg=k[0],speed_scope=k[1],stop_time_s=k[2],common_N=k[3],**v) for k,v in sorted(rows.items())]

def continuous_summary(cases,proof):
    """Intersection of open P intervals for all listed hypotheses, not hardware limits."""
    grouped={}
    for c in cases:
        for z in c['scenarios']:
            key=(z['payload_kg'],z['speed_scope'],z['stop_time_s'])
            identity=dict(case_id=c['case_id'],downstream_fraction=z['downstream_fraction'],relative_drag_Nm=z['relative_drag_Nm'])
            grouped.setdefault(key,[]).append((z['strict_common_mean_lower_boundary_N'],identity))
    out=[]
    for k,values in sorted(grouped.items()):
        lower=max(q for q,_ in values);upper=proof/2
        reserve=[]
        for slack,reference in itertools.product((0.,10.,25.,50.),(0.,50.,100.,200.)):
            lo,hi=lower+slack,upper-reference/2
            # Strictly greater than requested slack and strictly greater
            # than requested reference margin, including zero.
            P=(lo+hi)/2 if lo<hi else None
            reserve.append(dict(requested_strict_low_span_reserve_N=slack,requested_strict_reference_margin_N=reference,
                open_lower_N=lo,open_upper_N=hi,nonempty=lo<hi,
                illustrative_midpoint_N=P,
                worst_low_span_at_midpoint_N=P-lower if P is not None else None,
                worst_high_span_at_midpoint_N=P+lower if P is not None else None,
                reference_margin_at_midpoint_N=proof-2*P if P is not None else None))
        out.append(dict(payload_kg=k[0],speed_scope=k[1],stop_time_s=k[2],hypothesis_count=len(values),
            minimum_required_boundary_N=min(q for q,_ in values),
            maximum_required_boundary_N=lower,strict_reference_upper_N=upper,
            open_interval_nonempty=lower<upper,open_interval_width_N=max(0.,upper-lower),
            low_span_reserve_supremum_N=upper-lower if lower<upper else None,
            limiting_hypotheses=[identity for q,identity in values if q==lower],
            fixed_grid_common_modes_covering_all=[P for P in COMMON_N if lower<P<upper],
            reserve_sensitivity=reserve,actual_installed_tension=None))
    return out

def report(m,insert,low,handoff,axial,web,seed):
    _compare(regenerate(low,handoff,axial,web,seed,m),insert,'fore insert')
    cuts={x['case_id']:x['ideal_rim_to_bridge_path']['minimum_moment_sum_mm3'] for x in low['cases']}
    cases=[evaluate(m,c,cuts[c['design_key']['parent_case_id']]) for c in insert['cases']]
    if len(cases)!=96 or any(len(c['scenarios'])!=108 for c in cases):raise ValueError('population changed')
    return dict(study_version=VERSION,insert_report_sha256=digest(insert),case_count=len(cases),
        scenario_count=sum(len(c['scenarios'])*len(COMMON_N) for c in cases),summary=summary(cases),continuous_summary=continuous_summary(cases,m.belts.remote_proof_reaction),cases=cases,
        limitations=['Only ideal distal rigid body plus hypothetical extra-inertia allocation and relative drag.',
            'Positive tension for every value in the conditional box is sufficient within this model; failure is not a proof of actual stop failure.',
            'Combined projections are triangle bounds at the same assumed common mode, not time-coincident measured loads.',
            '2 kN proof reference is not a working limit; no capacity, installation tension, actual fault, motor guard, joint strength or stop approval.'],
        actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results')
    p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    result=report(load_model(ROOT/'config/nominal.toml'),load('cad_fore_insert_trade.json'),load('cad_low_overhang_interfaces.json'),
        load('cad_domestic_stock_handoff.json'),load('cad_domestic_axial_trade.json'),load('cad_elbow_web_relocation.json'),load('cad_integrated_elbow.json'))
    a.report.write_text(json.dumps(result,separators=(',',':'),allow_nan=False)+'\n')
