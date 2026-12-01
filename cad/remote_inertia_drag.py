"""Conditional J2 inertia allocation and relative joint drag.

No identification of real stage inertia or friction, no actual envelope.
"""
import argparse
import json
import math
from pathlib import Path
import numpy as np
from envelope import ROOT,load_model
from drive_intake_traces import model_for,prepare,trace,SETTINGS
from integrated_elbow import MOVES
from elbow_distal_loads import report as distal_report,manifest as distal_manifest
from evidence_contract import digest

VERSION='alba-remote-inertia-drag-v1'
FRACTIONS=(0.,.5,1.)
DRAGS=(0.,.25,1.)
# Same threshold as existing motor-side motion proxy, applied to relative velocity.
MOTION_EPS=1e-8

def components(distal,a2,relative_speed,J,f,D):
    if not all(type(x) in (int,float) and math.isfinite(x) for x in (J,f,D)) or J<0 or not 0<=f<=1 or D<0:
        raise ValueError('invalid allocation or drag')
    distal,a2,relative_speed=map(lambda x:np.asarray(x,dtype=float),(distal,a2,relative_speed))
    if distal.shape!=a2.shape or distal.shape!=relative_speed.shape or not all(np.isfinite(x).all() for x in (distal,a2,relative_speed)):
        raise ValueError('invalid state')
    downstream=f*J*a2
    upstream=(1-f)*J*a2
    drag=np.where(np.abs(relative_speed)>MOTION_EPS,D*np.sign(relative_speed),0.)
    remote=distal+downstream+drag
    if not all(np.isfinite(x).all() for x in (downstream,upstream,drag,remote)):raise ValueError('nonfinite load')
    return downstream,upstream,drag,remote

def evaluate(m,c,b,name,delta):
    p,T=b['payload_kg'],b['T_s']
    alt=model_for(m,c)
    q,w,a,gross,distal=prepare(alt,p,T,delta)
    J=m.drive.extra_inertia2
    radius=m.belts.remote_teeth*m.belts.pitch/(2*math.pi)
    speed=w[:,1]-w[:,0]
    # Cycle peak magnitudes need both signed drag directions at each state,
    # since return has reversed velocity and unchanged acceleration.
    base_loads={setting:trace(alt,p,T,setting,(q,w,a,gross,distal),0) for setting in SETTINGS}
    scenarios=[]
    for f in FRACTIONS:
        for D in DRAGS:
            down,up,drag,out=components(distal,a[:,1],speed,J,f,D)
            _,_,back_drag,back=components(distal,a[:,1],-speed,J,f,D)
            if not np.allclose(down+up,J*a[:,1],rtol=1e-12,atol=1e-12):
                raise ValueError('inertia conservation failure')
            B=b['ideal_distal_box_bound_Nm']+f*J*b['acceleration_bound_rad_s2']+D
            maximum=max(float(np.max(np.abs(out))),float(np.max(np.abs(back))))
            if maximum>B+1e-8:raise ValueError('conditional sample exceeds box')
            # J2 primary generalized load residual changes by +drag, J1 by
            # -drag: a hypothetical internal joint friction pair. Inertia
            # reassignment does not alter the old total J2 extra inertia.
            # Explicitly record the matched/mismatched settings separately
            # without claiming these are actual individual primary belt torques.
            primary=[]
            for setting in SETTINGS:
                arr=base_loads[setting]
                load1=arr[:,11];load2=arr[:,12];balance2=arr[:,18]
                for tau,loss in ((out,drag),(back,back_drag)):
                    if not np.allclose(tau+up-balance2,load2+loss,rtol=1e-11,atol=1e-10):
                        raise ValueError('conditional primary/remote torque closure failure')
                primary.append(dict(setting_kg=setting,
                    j1_generalized_load_cycle_peak_Nm=float(max(np.max(np.abs(load1-drag)),np.max(np.abs(load1-back_drag)))),
                    j2_generalized_load_cycle_peak_Nm=float(max(np.max(np.abs(load2+drag)),np.max(np.abs(load2+back_drag))))))
            scenarios.append(dict(downstream_fraction=f,downstream_extra_inertia_kgm2=f*J,
                upstream_extra_inertia_kgm2=(1-f)*J,relative_drag_Nm=D,
                sampled_outbound_min_signed_Nm=float(np.min(out)),sampled_outbound_max_signed_Nm=float(np.max(out)),
                sampled_return_min_signed_Nm=float(np.min(back)),sampled_return_max_signed_Nm=float(np.max(back)),
                sampled_cycle_abs_peak_Nm=maximum,conditional_box_bound_Nm=B,
                conditional_effective_tension_difference_bound_N=B/radius,
                sampled_peak_drag_dissipation_W=float(np.max(drag*speed)),
                primary_generalized_load_sensitivities=primary,physical_gates='OPEN'))
    return dict(parent_case_id=c['parent_case_id'],bearing=c['bearing'],payload_kg=p,T_s=T,
                move=name,sample_count_each_move=len(q),parent_local_pass=c['parent_local_pass'],scenarios=scenarios)

def report(evidence_dir):
    parent=distal_report(evidence_dir);m=load_model(ROOT/'config/nominal.toml')
    cases=[evaluate(m,c,b,name,delta) for c in parent['cases'] for b in c['benchmarks'] for name,delta in MOVES.items()]
    return dict(study_version=VERSION,status='CONDITIONAL_INERTIA_DRAG_ONLY_OPEN',
                parent_manifest=distal_manifest(parent),total_j2_extra_inertia_kgm2=m.drive.extra_inertia2,
                downstream_fraction_hypotheses=list(FRACTIONS),relative_drag_hypotheses_Nm=list(DRAGS),
                cases=cases,actual_downstream_inertia_kgm2=None,actual_joint_drag_Nm=None,
                actual_transmitted_envelope=None,actual_fault_envelope=None,command_guard_approved=False,physical_gates='OPEN',
                limitations=['Existing lumped J2 extra inertia is partitioned, not added; both hypothetical components rotate at absolute phi2. No repartition of already allocated rotor stock or motor inertia.',
                             'Hypothetical internal Coulomb drag opposes relative motion, zero inside a velocity deadband; no stiction, preload, transmission loss identification or fault load. Its generalized reaction pair is (-Dsign,+Dsign) in required torque.',
                             'Remote required torque = ideal distal + downstream inertia torque + relative drag. Remaining upstream inertia minus upstream balance closes J2 generalized load. Neither this nor primary residual is actual belt load.',
                             'Box bound applies only to the stated conditional model; 0/.25/1 Nm and 0/.5/1 fractions are arbitrary sensitivities, not physical bounds. No complete transmitted load, vendor sizing, safety or guard.'])

def manifest(r):
    return dict(study_version=VERSION,parent_report_sha256=r['parent_manifest']['canonical_report_sha256'],canonical_report_sha256=digest(r))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence-dir',type=Path,default=ROOT/'results')
    p.add_argument('--report',type=Path,required=True)
    p.add_argument('--manifest',type=Path,required=True)
    a=p.parse_args();r=report(a.evidence_dir)
    a.report.write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
    a.manifest.write_text(json.dumps(manifest(r),indent=2,allow_nan=False)+'\n')
