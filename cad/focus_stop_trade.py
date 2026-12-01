"""Join same-ID focus evidence and sample illustrative linear stops, not a safe stop envelope."""
import argparse
from dataclasses import replace
import itertools
import json
from pathlib import Path
import numpy as np
from fore_motor_cycle import report as regenerate_motor
from fore_remote_envelope import continuous_summary,evaluate as remote_evaluate
from fore_insert_trade import demand
from envelope import ROOT,load_model
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from drive_intake_traces import split_linear_work
from alba2_model import inverse_dynamics,electrical_power_series,power_and_speed_limit

VERSION='alba-focus-stop-trade-v1'
SIGNS=tuple(itertools.product((-1.,1.),repeat=2))
POSES=((0.,0.),(30.,-30.))
N=101

def stop(m,p,setting,D,v,T,pose,sign):
    t=np.linspace(0.,T,N);v0=v*np.array(sign);q0=np.radians(pose)
    q=q0+(t-t*t/(2*T))[:,None]*v0
    w=(1-t/T)[:,None]*v0;a=np.broadcast_to(-v0/T,w.shape)
    tau=np.asarray([inverse_dynamics(m,x,y,z,p,setting) for x,y,z in zip(q,w,a)])
    rel=w[:,1]-w[:,0];drag=np.where(abs(rel)>1e-8,D*np.sign(rel),0.)
    tau+=np.column_stack((-drag,drag))
    motor,speed,current,copper,mechanical,axis,bus,_=electrical_power_series(m,tau,w,a)
    pos,neg=split_linear_work(bus,np.diff(t))
    brake=[split_linear_work(mechanical[:,i],np.diff(t))[1] for i in range(2)]
    angle=np.degrees(q[:,1]-q[:,0])
    return dict(initial_pose_deg=list(pose),initial_velocity_signs=list(sign),sample_count=N,
        final_pose_deg=np.degrees(q[-1]).tolist(),
        relative_angle_range_deg=[float(np.min(angle)),float(np.max(angle))],
        relative_joint_range_sampled=bool(np.all((angle>=m.joint.q2_min_deg)&(angle<=m.joint.q2_max_deg))),
        motor_peak_abs_torque_Nm=np.max(abs(motor),axis=0).tolist(),
        motor_peak_abs_speed_rad_s=np.max(abs(speed),axis=0).tolist(),
        motor_peak_abs_phase_current_A=np.max(abs(current),axis=0).tolist(),
        bus_peak_source_W=float(max(0,np.max(bus))),bus_peak_regeneration_W=float(max(0,-np.min(bus))),
        source_energy_J=pos,regen_energy_J=neg,motor_negative_mechanical_energy_J=brake,
        sampled_peak_model_guard=power_and_speed_limit(m,motor,speed,bus,m.limits.minimum_bus_voltage),
        peak_phase_reference_met=bool(np.all(abs(current)<=m.motor.peak_current)),
        actual_stop_feasible=None,actual_brake_energy_capacity=None)

def report(m,motor,remote,insert,low,handoff,axial,web,seed,distal):
    _compare(regenerate_motor(m,insert,low,handoff,axial,web,seed,distal),motor,'motor parent')
    if remote['insert_report_sha256']!=digest(insert):raise ValueError('remote parent mismatch')
    ins={x['case_id']:x for x in insert['cases']};rems={x['case_id']:x for x in remote['cases']}
    cuts={x['case_id']:x['ideal_rim_to_bridge_path']['minimum_moment_sum_mm3'] for x in low['cases']}
    rows=[]
    for c in motor['cases']:
        cid=c['case_id'];old=ins[cid];rr=rems[cid];K=cuts[old['design_key']['parent_case_id']]
        _compare(remote_evaluate(m,old,K),rr,'remote focus case')
        u,f=c['upper_mass_com_I'],c['fore_mass_com_I'];alt=replace(m,arm=replace(m.arm,m1=u[0],c1=u[1],I1=u[2],m2=f[0],c2=f[1],I2=f[2]))
        cases=[]
        for p,scope,T,D in itertools.product((3.,5.),('benchmark','configured'),(.1,.2,.5),(0.,.25,1.)):
            z=[x for x in rr['scenarios'] if (x['payload_kg'],x['speed_scope'],x['stop_time_s'],x['relative_drag_Nm'])==(p,scope,T,D)]
            if len(z)!=3:raise ValueError('remote scenario population mismatch')
            lower=max(x['strict_common_mean_lower_boundary_N'] for x in z);upper=m.belts.remote_proof_reaction/2
            F=max(max(x['normal_force_bound_N'],x['stop_force_bound_N']) for x in z)
            Q=max(max(x['normal_bound_Nm'],x['stop_bound_Nm']) for x in z)
            v=z[0]['initial_speed_bound_rad_s']
            for setting in (0.,3.,5.):
                normals=[x for x in c['cycles'] if (x['payload_kg'],x['setting_kg'],x['relative_drag_Nm'])==(p,setting,D)]
                if len(normals)!=4:raise ValueError('normal cycle population mismatch')
                samples=[stop(alt,p,setting,D,v,T,pose,sign) for pose,sign in itertools.product(POSES,SIGNS)]
                cases.append(dict(payload_kg=p,speed_scope=scope,stop_time_s=T,relative_drag_Nm=D,setting_kg=setting,
                    remote_open_lower_N=lower,remote_open_upper_N=upper,remote_open_interval_nonempty=lower<upper,
                    illustrative_strict_reserve_10N_and_reference_50N=lower+10<upper-25,
                    normal_rated_rms_reference_all=all(x['rated_torque_rms_reference_met'] for x in normals),
                    normal_sampled_peak_guard_all=all(x['model_sampled_peak_guard_at_min_bus'] for x in normals),
                    remote_full_torque_cut_demand_MPa=Q*1000/K,
                    conditional_full_body_insert_demand=demand(F,Q,old['design_key']['overlap_mm'],old['design_key']['bore_radius_mm']),
                    stop_samples=samples,all_listed_stop_samples_peak_model_guard=all(x['sampled_peak_model_guard'] for x in samples),
                    all_listed_stop_samples_relative_joint_range=all(x['relative_joint_range_sampled'] for x in samples),
                    actual_combined_feasibility=None))
        rows.append(dict(case_id=cid,design_key=c['design_key'],bearing=c['bearing'],total_allocated_mass_kg=c['total_allocated_mass_kg'],
            candidate_all_drag_intervals=continuous_summary([rr],m.belts.remote_proof_reaction),scenarios=cases))
    if len(rows)!=16 or any(len(x['scenarios'])!=108 for x in rows):raise ValueError('focus population changed')
    flat=[x for c in rows for x in c['scenarios']]
    return dict(study_version=VERSION,case_count=len(rows),scenario_count=len(flat),stop_sample_trace_count=sum(len(x['stop_samples']) for x in flat),
        motor_report_sha256=digest(motor),remote_report_sha256=digest(remote),
        focus_all_drag_intervals=continuous_summary([rems[c['case_id']] for c in rows],m.belts.remote_proof_reaction),
        cases=rows,actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Only finite samples at two initial poses and four velocity corners; not an arbitrary-pose motor bound or admissible trajectory.',
            'Linear ramp starts with nonzero acceleration and ends at its left limit; no impact, jerk, actual brake engagement or holding transition.',
            'Relative joint-range check is not complete configuration clearance or cable validation. Out-of-range examples retained.',
            'Remote box, normal cycles and stop samples share hypothesis IDs but are different scopes; no simultaneous measured loads.',
            'Bus voltage is a model reference, not terminal voltage or voltage-speed feasibility. Mechanical negative energy is not actual brake energy.',
            'No motor, belt, joint, stop, material, thermal, cost or hardware approval.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results')
    p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_fore_motor_cycle.json'),load('cad_fore_remote_envelope.json'),
        load('cad_fore_insert_trade.json'),load('cad_low_overhang_interfaces.json'),load('cad_domestic_stock_handoff.json'),
        load('cad_domestic_axial_trade.json'),load('cad_elbow_web_relocation.json'),load('cad_integrated_elbow.json'),load('cad_elbow_distal_loads.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
