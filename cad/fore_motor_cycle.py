"""Updated normal-cycle electromechanical model on selected insert hypotheses."""
import argparse
from dataclasses import replace
import json
import math
from pathlib import Path
import numpy as np
from fore_insert_trade import report as regenerate_insert
from envelope import ROOT,load_model
from evidence_contract import digest,_compare
from elbow_distal_loads import manifest as distal_manifest
from transmission_evidence_ledger import read_json
from drive_intake_traces import prepare,SETTINGS,split_linear_work
from integrated_elbow import MOVES
from remote_inertia_drag import DRAGS,MOTION_EPS
from alba2_model import balancer_support_torque,electrical_power_series,power_and_speed_limit

VERSION='alba-fore-motor-cycle-v1'
FOCUS_LENGTH=30.
FOCUS_RADII=(4.5,5.5)

def cycle(m,p,T,dwell,prepared,setting,D):
    q,w,a,gross,_=prepared
    if len(q)!=1001 or dwell<=0:raise ValueError('unsupported cycle')
    t=np.linspace(0.,T,len(q))
    times=np.concatenate((t,[T+dwell],T+dwell+t[1:],[2*(T+dwell)]))
    def join(x,reverse=False):
        return np.concatenate((x,x[-1:],(-x[::-1] if reverse else x[::-1])[1:],x[:1]),axis=0)
    q=join(q);w=join(w,True);a=join(a);gross=join(gross)
    balance=np.asarray([balancer_support_torque(m,x,setting) for x in q])
    relative=w[:,1]-w[:,0]
    drag=np.where(np.abs(relative)>MOTION_EPS,D*np.sign(relative),0.)
    tau=gross-balance+np.column_stack((-drag,drag))
    torque,speed,current,copper,mechanical,axis,bus,bus_current=electrical_power_series(m,tau,w,a)
    dt=np.diff(times);duration=float(times[-1])
    def mean(v):return np.sum(dt[:,None]*(v[:-1]+v[1:])/2,axis=0)/duration
    pos,neg=split_linear_work(bus,dt)
    peak=np.max(np.abs(torque),axis=0);rms=np.sqrt(mean(torque**2))
    ip=np.max(np.abs(current),axis=0)
    guard=power_and_speed_limit(m,torque,speed,bus,m.limits.minimum_bus_voltage)
    return dict(sample_count=len(times),cycle_time_s=float(duration),
        motor_peak_abs_torque_Nm=peak.tolist(),motor_rms_torque_Nm=rms.tolist(),
        motor_peak_abs_speed_rad_s=np.max(np.abs(speed),axis=0).tolist(),
        motor_peak_abs_phase_current_A=ip.tolist(),mean_copper_loss_W=mean(copper).tolist(),
        bus_peak_source_W=float(max(0,np.max(bus))),bus_peak_regeneration_W=float(max(0,-np.min(bus))),
        bus_positive_energy_J=pos,bus_negative_energy_magnitude_J=neg,
        mean_positive_bus_power_W=pos/duration,mean_net_bus_power_W=(pos-neg)/duration,
        peak_source_current_at_min_bus_V_A=float(max(0,np.max(bus))/m.limits.minimum_bus_voltage),
        model_sampled_peak_guard_at_min_bus=guard,
        rated_torque_rms_reference_met=bool(np.all(rms<=m.motor.rated_torque)),
        peak_phase_current_reference_met=bool(np.all(ip<=m.motor.peak_current)),
        mean_positive_bus_power_reference_met=pos/duration<=m.power.continuous_power,
        actual_thermal_or_motor_capacity=None,actual_guard_approved=False)

def report(m,insert,low,handoff,axial,web,seed,distal):
    _compare(regenerate_insert(low,handoff,axial,web,seed,m),insert,'insert parent')
    # The verified same-run handoff identifies the existing upper-link stock.
    if handoff['distal_manifest']!=distal_manifest(distal):raise ValueError('distal manifest mismatch')
    upper={c['parent_case_id']:c['upper_mass_com_I'] for c in distal['cases']}
    if len(upper)!=len(distal['cases']):raise ValueError('duplicate upper parent')
    rows=[]
    for c in insert['cases']:
        k=c['design_key']
        if k['overlap_mm']!=FOCUS_LENGTH or k['bore_radius_mm'] not in FOCUS_RADII:continue
        u=upper[c['upstream_design_key']['parent_case_id']];f=c['fore_mass_com_I']
        alt=replace(m,arm=replace(m.arm,m1=u[0],c1=u[1],I1=u[2],m2=f[0],c2=f[1],I2=f[2]))
        cases=[]
        for b in c['benchmarks']:
            p,T=b['payload_kg'],b['T_s']
            dwell=m.duty.hd_dwell_time if p==m.duty.hd_payload else m.duty.medium_dwell_time
            for name,delta in MOVES.items():
                prepared=prepare(alt,p,T,delta)
                for setting in SETTINGS:
                    for D in DRAGS:
                        cases.append(dict(payload_kg=p,T_s=T,move=name,setting_kg=setting,relative_drag_Nm=D,
                            **cycle(alt,p,T,dwell,prepared,setting,D)))
        rows.append(dict(case_id=c['case_id'],design_key=k,bearing=c['bearing'],upper_mass_com_I=u,fore_mass_com_I=f,
            total_allocated_mass_kg=c['total_allocated_mass_kg'],cycles=cases))
    if len(rows)!=16 or any(len(x['cycles'])!=72 for x in rows):raise ValueError('focus population changed')
    flat=[b for c in rows for b in c['cycles']]
    groups={}
    for c in rows:
        for b in c['cycles']:
            k=(b['payload_kg'],b['setting_kg'],b['relative_drag_Nm'])
            g=groups.setdefault(k,[]);g.append((c['case_id'],b))
    summary=[]
    for k,g in sorted(groups.items()):
        def peak(field):
            return max((max(b[field]) if isinstance(b[field],list) else b[field],cid,b['move']) for cid,b in g)
        extrema={}
        for field in ('motor_peak_abs_torque_Nm','motor_rms_torque_Nm','motor_peak_abs_phase_current_A',
                      'bus_peak_source_W','bus_peak_regeneration_W','mean_positive_bus_power_W'):
            value,cid,move=peak(field)
            source=next(b for i,b in g if i==cid and b['move']==move)
            axes=[i+1 for i,v in enumerate(source[field]) if v==value] if isinstance(source[field],list) else []
            extrema[field]=dict(value=value,case_id=cid,move=move,motor_axes=axes)
        summary.append(dict(payload_kg=k[0],setting_kg=k[1],relative_drag_Nm=k[2],cycle_count=len(g),
            sampled_guard_pass_count=sum(b['model_sampled_peak_guard_at_min_bus'] for _,b in g),
            rated_rms_reference_pass_count=sum(b['rated_torque_rms_reference_met'] for _,b in g),
            peak_phase_current_reference_pass_count=sum(b['peak_phase_current_reference_met'] for _,b in g),
            mean_positive_bus_power_reference_pass_count=sum(b['mean_positive_bus_power_reference_met'] for _,b in g),
            extrema=extrema))
    return dict(study_version=VERSION,summary=summary,insert_report_sha256=digest(insert),distal_report_sha256=digest(distal),
        case_count=len(rows),cycle_count=len(flat),sampled_model_guard_pass_count=sum(b['model_sampled_peak_guard_at_min_bus'] for b in flat),
        cases=rows,actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['16 focus leads only, not Pareto qualification. Same-run parent artifacts; upper stock unchanged.',
            'Normal sampled outbound/return/dwells with hypothetical relative drag, existing lumped inertia and loss model. No stop motor capability.',
            'Bus energy uses piecewise-linear sampled power; RMS uses trapezoidal torque-squared. No thermal model, voltage-speed curve, actual sink or power supply validation.',
            'Guard is existing numerical sample predicate, not independent hardware protection. Separate rated/current/continuous references are not verified capacities.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results')
    p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    result=report(load_model(ROOT/'config/nominal.toml'),load('cad_fore_insert_trade.json'),load('cad_low_overhang_interfaces.json'),
        load('cad_domestic_stock_handoff.json'),load('cad_domestic_axial_trade.json'),load('cad_elbow_web_relocation.json'),load('cad_integrated_elbow.json'),
        load('cad_elbow_distal_loads.json'))
    a.report.write_text(json.dumps(result,separators=(',',':'),allow_nan=False)+'\n')
