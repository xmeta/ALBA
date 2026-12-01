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
from system_trade import distal_coefficients
from alba2_model import electrical_power_series,minimum_jerk
from elbow_tension_sensitivity import COMMON_N,tension_state
from elbow_distal_loads import report as distal_report,manifest as distal_manifest
from evidence_contract import digest

VERSION='alba-remote-inertia-drag-v3'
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

def move_bound(m,p,b,delta,f,D):
    B,H,G=distal_coefficients(m,p)
    a=b['acceleration_bound_rad_s2'];v=b['velocity_bound_rad_s']
    a1=a*abs(delta[0])/60;a2=a*abs(delta[1])/60;v1=v*abs(delta[0])/60
    # Equal absolute trajectories imply delta angle=0 identically.
    coupling=H*a1 if delta[0]==delta[1] else H*math.hypot(a1,v1*v1)
    return (B+f*m.drive.extra_inertia2)*a2+coupling+G+(0. if delta[0]==delta[1] else D)

def work(y,T):
    """Uniform-node trapezoid for a single move; dwells have zero power."""
    return float(np.sum((y[:-1]+y[1:])*.5)*(T/(len(y)-1)))

def inertia_work(J,w,a,wr,ar,T):
    """Separately integrate signed outward and return work, compare endpoints."""
    wo=work(J*a*w,T);wb=work(J*ar*wr,T)
    ko=.5*J*(w[-1]**2-w[0]**2);kb=.5*J*(wr[-1]**2-wr[0]**2)
    return dict(outbound_sampled_work_J=wo,return_sampled_work_J=wb,
                outbound_kinetic_energy_change_J=float(ko),return_kinetic_energy_change_J=float(kb),
                sampled_net_work_J=wo+wb)

def tension_projection(bound,radius,common,proof):
    plus=tension_state(bound,radius,common);minus=tension_state(-bound,radius,common)
    R=plus['conditional_belt_radial_reaction_N']
    return dict(common_mode_N=common,positive_endpoint=plus,negative_endpoint=minus,
                conditional_positive_tension=R is not None,
                conditional_belt_only_reaction_N=R,
                arithmetic_proof_reference_margin_N=proof-R if R is not None else None,
                actual_proof_sufficient=None)

def evaluate(m,c,b,name,delta):
    p,T=b['payload_kg'],b['T_s']
    alt=model_for(m,c)
    q,w,a,gross,distal=prepare(alt,p,T,delta)
    J=m.drive.extra_inertia2
    radius=m.belts.remote_teeth*m.belts.pitch/(2*math.pi)
    speed=w[:,1]-w[:,0]
    _,wr,ar=minimum_jerk(np.linspace(0.,T,len(q)),T,math.radians(delta[1]),0.)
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
            M=move_bound(alt,p,b,delta,f,D)
            if maximum>M+1e-8 or M>B+1e-8:raise ValueError('conditional sample exceeds box')
            # Time-reversed return has opposite velocity and drag at each state.
            w1,w2=w[:,0],w[:,1]
            W1=work(-drag*w1+back_drag*w1,T)
            W2=work(drag*w2-back_drag*w2,T)
            Wd=work((drag-back_drag)*speed,T)
            ideal_work=2*D*abs(math.radians(delta[1]-delta[0]))
            # The absolute phi2 extra inertia is velocity-even; work cancels.
            iwdown=inertia_work(f*J,w2,a[:,1],wr,ar,T)
            iwup=inertia_work((1-f)*J,w2,a[:,1],wr,ar,T)
            iwtotal=inertia_work(J,w2,a[:,1],wr,ar,T)
            for k,value in iwtotal.items():
                if not math.isclose(iwdown[k]+iwup[k],value,abs_tol=1e-10):raise ValueError('inertia work partition mismatch')
            for iw in (iwdown,iwup,iwtotal):
                for phase in ('outbound','return'):
                    if not math.isclose(iw[phase+'_sampled_work_J'],iw[phase+'_kinetic_energy_change_J'],abs_tol=1e-9):raise ValueError('inertia work endpoint mismatch')
            if not math.isclose(W1+W2,Wd,abs_tol=1e-9) or Wd<0:raise ValueError('drag work closure failure')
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
                # Recompute the existing primary loss proxy after adding the
                # drag pair, not add a second copy of that proxy to old work.
                load=np.column_stack((load1,load2));ratios=np.array([m.drive.N1,m.drive.N2])
                rotor=a*ratios**2*m.motor.rotor_inertia
                net_load=np.zeros(2);net_motor=np.zeros(2);loss_work=np.zeros(2)
                for vel,g in ((w,drag),(-w,back_drag)):
                    shifted=load+np.column_stack((-g,g))
                    mt,omega,*_=electrical_power_series(alt,shifted+rotor,vel,a)
                    port=mt-a*ratios*m.motor.rotor_inertia
                    lp=shifted*vel;mp=port*omega
                    for k in range(2):
                        net_load[k]+=work(lp[:,k],T);net_motor[k]+=work(mp[:,k],T)
                        loss_work[k]+=work(mp[:,k]-lp[:,k],T)
                if not np.allclose(net_load,[W1,W2],atol=1e-8,rtol=1e-10) or not np.allclose(net_motor,net_load+loss_work,atol=1e-8,rtol=1e-10) or np.any(loss_work< -1e-8):raise ValueError('primary work closure failure')
                primary.append(dict(setting_kg=setting,
                    generalized_load_net_work_J=net_load.tolist(),motor_port_net_work_J=net_motor.tolist(),
                    recomputed_primary_proxy_loss_work_J=loss_work.tolist(),
                    j1_generalized_load_cycle_peak_Nm=float(max(np.max(np.abs(load1-drag)),np.max(np.abs(load1-back_drag)))),
                    j2_generalized_load_cycle_peak_Nm=float(max(np.max(np.abs(load2+drag)),np.max(np.abs(load2+back_drag))))))
            scenarios.append(dict(downstream_fraction=f,downstream_extra_inertia_kgm2=f*J,
                upstream_extra_inertia_kgm2=(1-f)*J,relative_drag_Nm=D,
                sampled_outbound_min_signed_Nm=float(np.min(out)),sampled_outbound_max_signed_Nm=float(np.max(out)),
                sampled_return_min_signed_Nm=float(np.min(back)),sampled_return_max_signed_Nm=float(np.max(back)),
                sampled_cycle_abs_peak_Nm=maximum,conditional_box_bound_Nm=B,
                conditional_effective_tension_difference_bound_N=B/radius,
                move_specific_conditional_box_bound_Nm=M,
                move_specific_effective_tension_difference_bound_N=M/radius,
                move_specific_tension_projections=[tension_projection(M,radius,P,m.belts.remote_proof_reaction) for P in COMMON_N],
                sampled_peak_drag_dissipation_W=float(np.max(drag*speed)),
                sampled_cycle_drag_work_J=Wd,sampled_cycle_drag_generalized_work_J=[W1,W2],
                deadband_free_exact_drag_work_J=ideal_work,deadband_and_quadrature_difference_J=ideal_work-Wd,
                sampled_cycle_downstream_inertia_net_work_J=iwdown['sampled_net_work_J'],sampled_cycle_upstream_inertia_net_work_J=iwup['sampled_net_work_J'],
                inertia_work_by_partition=dict(downstream=iwdown,upstream=iwup,total=iwtotal),
                primary_generalized_load_sensitivities=primary,physical_gates='OPEN'))
    return dict(parent_case_id=c['parent_case_id'],bearing=c['bearing'],payload_kg=p,T_s=T,
                move=name,sample_count_each_move=len(q),parent_local_pass=c['parent_local_pass'],scenarios=scenarios)

def report(evidence_dir):
    parent=distal_report(evidence_dir);m=load_model(ROOT/'config/nominal.toml')
    cases=[evaluate(m,c,b,name,delta) for c in parent['cases'] for b in c['benchmarks'] for name,delta in MOVES.items()]
    return dict(study_version=VERSION,status='CONDITIONAL_INERTIA_DRAG_ONLY_OPEN',
                parent_manifest=distal_manifest(parent),total_j2_extra_inertia_kgm2=m.drive.extra_inertia2,
                downstream_fraction_hypotheses=list(FRACTIONS),relative_drag_hypotheses_Nm=list(DRAGS),
                common_mode_hypotheses_N=list(COMMON_N),tension_projection_scope='MOVE_SPECIFIC_CONDITIONAL_BOX_NO_EXTRA_TORQUE',
                cases=cases,actual_downstream_inertia_kgm2=None,actual_joint_drag_Nm=None,
                actual_transmitted_envelope=None,actual_fault_envelope=None,command_guard_approved=False,physical_gates='OPEN',
                limitations=['Existing lumped J2 extra inertia is partitioned, not added; both hypothetical components rotate at absolute phi2. No repartition of already allocated rotor stock or motor inertia.',
                             'Hypothetical internal Coulomb drag opposes relative motion, zero inside a velocity deadband; no stiction, preload, transmission loss identification or fault load. Its generalized reaction pair is (-Dsign,+Dsign) in required torque.',
                             'Remote required torque = ideal distal + downstream inertia torque + relative drag. Remaining upstream inertia minus upstream balance closes J2 generalized load. Neither this nor primary residual is actual belt load.',
                             'Generic box retains arbitrary-angle scope; move-specific box uses fixed trajectory relationships and component kinematic bounds. Neither is an actual transmitted envelope.',
                             'Cycle work uses paired outbound/return samples and trapezoids; dwells have zero power. Compare with deadband-free analytic drag work, not a rigorous quadrature error bound. Recompute primary efficiency proxy after adding joint drag; no identified loss allocation.',
                             'Project move-specific bound onto fixed mean loaded tension with strict positivity only; no legacy E=0/10/20 addition, manufacturer minimum slack or approved installed tension. Belt-only reaction and reference margin are not combined shaft loads or proof sufficiency.',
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
