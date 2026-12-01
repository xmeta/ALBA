"""Conditional two-support reaction screen for SKF stock hypotheses.

Loads on the shaft, not catalog equivalent bearing loads. No fit, preload,
axial force, bearing life, or proof acceptance.
"""
import argparse
import json
import math
from pathlib import Path
import numpy as np
from envelope import ROOT,load_model
from elbow_tension_sensitivity import report as tension_report,manifest as tension_manifest
from elbow_distal_loads import report as distal_report,manifest as distal_manifest
from integrated_elbow import resultant_series,MOVES
from system_trade import trajectory
from dataclasses import replace
from evidence_contract import digest,_read
from elbow_web_relocation import report as web_report,manifest as web_manifest
from elbow_adapter_relief import report as relief_report

VERSION='alba-paired-support-reaction-v2'
FORE_Z=30.
BELT_Z=0.

def geometry(c,web,relief,seed):
    """Derive from validated stock stations; reject unsupported asymmetric lanes."""
    if (c['parent_case_id']!=web['case_id'] or
        c['parent_relief_id']!=web['design_key']['parent_relief_id'] or
        c['parent_relief_id']!=relief['relief_id'] or
        c['parent_concept_id']!=relief['design_key']['parent_concept_id'] or
        c['parent_concept_id']!=seed['concept_id'] or
        len({c['bearing'],web['bearing'],relief['bearing'],seed['design_key']['bearing']})!=1 or
        c['adapter_mode']!=web['adapter_mode'] or c['adapter_mode']!=relief['mode']):
        raise ValueError('geometry parent identity mismatch')
    stations={a['name']:a for a in web['stations']}
    prior={a['name']:a for a in relief['stations']}
    if len(stations)!=len(web['stations']) or len(prior)!=len(relief['stations']):
        raise ValueError('duplicate station')
    for name in ('shaft','bearing_negative','bearing_positive'):
        if any(stations[name][k]!=prior[name][k] for k in ('owner','ri','ro','z0','z1')):
            raise ValueError('modified support station')
    shaft=stations['shaft'];a=stations['bearing_negative'];b=stations['bearing_positive']
    z0=(a['z0']+a['z1'])/2;z1=(b['z0']+b['z1'])/2
    key=seed['design_key']
    bridge,=[x for x in seed['attachment_boxes'] if x['name']=='fore_bridge']
    if not (shaft['owner']=='upper' and a['owner']==b['owner']=='bearing' and
            z0==-z1 and z1>0 and shaft['z0']<z0 and shaft['z1']>=b['z1'] and
            shaft['ro']==a['ri']==b['ri'] and 0<=shaft['ri']<shaft['ro'] and
            key['spacing_mm']==2*z1 and key['shaft_id_mm']==2*shaft['ri'] and
            bridge['owner']=='fore' and bridge['box_mm'][4]==FORE_Z and FORE_Z>z1):
        raise ValueError('unsupported support geometry')
    return z1,shaft['z0'],shaft['ro'],shaft['ri']

def weights(z,s):
    return ((s-z)/(2*s),(s+z)/(2*s))

def support_loads(belt,fore,s):
    """Signed loads transmitted TO the stationary shaft at z=-s,+s."""
    a,b=weights(BELT_Z,s);c,d=weights(FORE_Z,s)
    return a*belt+c*fore,b*belt+d*fore

def force_bound(m,p,v,a):
    arm=m.arm;mt=p+arm.tool_mass;mass=arm.m2+mt
    return mass*9.81+(mass*arm.L1+arm.m2*arm.c2+mt*arm.L2)*math.hypot(a,v*v)

def peak(x):
    return float(np.max(np.linalg.norm(x,axis=1)))

def benchmark(m,c,b,t,geom):
    s,root,ro,ri=geom
    mass,x,I=c['fore_mass_com_I']
    alt=replace(m,arm=replace(m.arm,m2=mass,c2=x,I2=I))
    p,T=b['payload_kg'],b['T_s']
    F=force_bound(alt,p,b['velocity_bound_rad_s'],b['acceleration_bound_rad_s2'])
    section=math.pi*(ro**4-ri**4)/(4*ro)
    coeff=weights(FORE_Z,s)
    # The common-mode hypothesis has no dependence on torque within a
    # taut scenario. Reuse samples across extra torque assumptions.
    prepared={}
    for name,delta in MOVES.items():
        q,w,a=trajectory(T,delta)
        fore=resultant_series(alt,p,q,w,a)
        direction=-np.column_stack((np.cos(q[:,0]),np.sin(q[:,0])))
        prepared[name]=(fore,direction)
    calculated={}
    scenarios=[]
    for x in t['scenarios']:
        P=x['assumed_common_mode_N'];E=x['hypothetical_additive_abs_Nm']
        R=x['conditional_belt_reaction_N']
        common=dict(assumed_common_mode_N=P,hypothetical_additive_abs_Nm=E,
                    conditional_belt_reaction_N=R,physical_gates='OPEN')
        if R is None:
            scenarios.append(dict(**common,status='TENSION_HYPOTHESIS_INFEASIBLE',loads=None))
            continue
        if P not in calculated:
            left_bound=R/2+abs(coeff[0])*F;right_bound=R/2+abs(coeff[1])*F
            moment_bound=(abs(root)*R+abs(FORE_Z-root)*F)/1000
            moves={}
            for name,(fore,direction) in prepared.items():
                belt=R*direction
                left,right=support_loads(belt,fore,s)
                # The shaft root bending vector magnitude equals the norm of
                # the weighted transverse forces (90-degree rotation omitted).
                moment=((BELT_Z-root)*belt+(FORE_Z-root)*fore)/1000
                L,U,M=peak(left),peak(right),peak(moment)
                if L>left_bound+1e-8 or U>right_bound+1e-8 or M>moment_bound+1e-8:
                    raise ValueError('sample exceeds conditional triangle bound')
                moves[name]=dict(sample_count=len(fore),sampled_left_radial_N=L,
                    sampled_right_radial_N=U,sampled_root_bending_Nm=M,
                    sampled_unnotched_bending_MPa=M*1000/section)
            calculated[P]=dict(ideal_distal_force_box_bound_N=F,
                left_radial_triangle_bound_N=left_bound,right_radial_triangle_bound_N=right_bound,
                root_bending_triangle_bound_Nm=moment_bound,
                unnotched_root_bending_triangle_bound_MPa=moment_bound*1000/section,
                moves=moves)
        scenarios.append(dict(**common,status='CONDITIONAL_LOADS_ONLY_OPEN',loads=calculated[P]))
    return scenarios

def report(evidence_dir):
    tension=tension_report(evidence_dir);distal=distal_report(evidence_dir)
    if tension['parent_manifest']!=distal_manifest(distal):raise ValueError('parent evidence mismatch')
    m=load_model(ROOT/'config/nominal.toml')
    by={(x['parent_case_id'],x['payload_kg'],x['T_s']):x for x in tension['cases']}
    web=web_report(evidence_dir);rel=relief_report(evidence_dir)
    if distal['parent_manifest']!=web_manifest(web):raise ValueError('web parent mismatch')
    ws={x['case_id']:x for x in web['cases']};rs={x['relief_id']:x for x in rel['cases']}
    integrated=_read(ROOT/'results/cad_integrated_elbow.json')
    if distal['integrated_parent_sha256']!=digest(integrated):raise ValueError('integrated parent mismatch')
    seeds={x['concept_id']:x for x in integrated['candidates']}
    if len(ws)!=len(web['cases']) or len(rs)!=len(rel['cases']) or len(seeds)!=len(integrated['candidates']):raise ValueError('duplicate parent identity')
    cases=[]
    for c in distal['cases']:
        geom=geometry(c,ws[c['parent_case_id']],rs[c['parent_relief_id']],seeds[c['parent_concept_id']])
        for b in c['benchmarks']:
            t=by[c['parent_case_id'],b['payload_kg'],b['T_s']]
            if t['bearing']!=c['bearing']:raise ValueError('bearing identity mismatch')
            cases.append(dict(parent_case_id=c['parent_case_id'],parent_relief_id=c['parent_relief_id'],parent_concept_id=c['parent_concept_id'],bearing=c['bearing'],
                adapter_mode=c['adapter_mode'],web_mode=c['web_mode'],side_gap_mm=c['side_gap_mm'],
                payload_kg=b['payload_kg'],T_s=b['T_s'],parent_local_pass=c['parent_local_pass'],
                support_z_mm=[-geom[0],geom[0]],root_z_mm=geom[1],shaft_radii_mm=list(geom[2:]),
                scenarios=benchmark(m,c,b,t,geom)))
    return dict(study_version=VERSION,status='CONDITIONAL_PAIRED_SUPPORT_LOAD_ONLY_OPEN',
                parent_manifest=tension_manifest(tension),distal_manifest=distal_manifest(distal),
                load_lanes_mm=dict(belt=BELT_Z,fore=FORE_Z),cases=cases,
                actual_bearing_equivalent_load_N=None,actual_bearing_life=None,actual_proof_sufficient=None,
                limitations=['Two ideal simple radial supports; all distal resultant placed at z=30 mm, belt resultant at z=0. Not actual distributed bearing loads or rotor inertia distribution.',
                             'Belt force points toward shoulder and magnitude is the assumed taut constant common-mode reaction. Additional torque affects feasibility only, not this assumed reaction.',
                             'Sampled trajectories plus arbitrary-angle rigid-body force triangle bounds; excludes axial loading, tilt, preload, stiffness, friction, dynamic belt effects, shock and faults.',
                             'Root stress is unnotched pure bending proxy, not combined stress, fatigue or allowable. No catalog equivalent load, rating, proof sufficiency or release.'])

def manifest(r):
    return dict(study_version=VERSION,parent_report_sha256=r['parent_manifest']['canonical_report_sha256'],
                distal_report_sha256=r['distal_manifest']['canonical_report_sha256'],canonical_report_sha256=digest(r))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence-dir',type=Path,default=ROOT/'results')
    p.add_argument('--report',type=Path,required=True)
    p.add_argument('--manifest',type=Path,required=True)
    a=p.parse_args();r=report(a.evidence_dir)
    a.report.write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
    a.manifest.write_text(json.dumps(manifest(r),indent=2,allow_nan=False)+'\n')
