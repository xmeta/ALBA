"""Conservative model-only initial-speed screen for equal-magnitude linear ramps."""
import argparse
import itertools
import json
import math
from pathlib import Path
from dataclasses import replace
from fore_motor_cycle import FOCUS_LENGTH,FOCUS_RADII
from focus_stop_trade import POSES,SIGNS
from envelope import ROOT,load_model
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from fore_remote_envelope import evaluate as remote_evaluate
from elbow_bearing_reactions import force_bound
from system_trade import distal_coefficients
from fore_insert_trade import demand

VERSION='alba-linear-stop-region-v1'
DURATIONS=(.1,.125,.15,.2,.25,.3,.4,.5)
SLACK=10.
REACTION_MARGIN=50.
ITERATIONS=48

def bounds(m,p,setting,D,v,T,pose,sign,normal_bound):
    """For the specified equal-magnitude signed ramp, all times incl. left endpoint limit.
    Absolute triangle bounds; no sampled extrema used to establish sufficiency."""
    arm=m.arm;drive=m.drive;motor=m.motor;power=m.power;mt=p+arm.tool_mass
    a=v/T;A=arm.I1+arm.m1*arm.c1**2+(arm.m2+mt)*arm.L1**2+drive.extra_inertia1
    B,H,G=distal_coefficients(m,p)
    G1=9.81*(arm.m1*arm.c1+(arm.m2+mt)*arm.L1)
    G2=G
    rho=m.balancer.payload_compensation_fraction
    residual=[abs(G1-9.81*rho*setting*arm.L1),abs(G2-9.81*rho*setting*arm.L2)]
    # Same velocity direction means relative speed zero, but constant initial
    # relative angle need not be zero. Using H*a is safe since |cos|<=1;
    # centrifugal coupling remains unless relative angle is zero.
    coupling=H*math.hypot(a,v*v)
    drag=0. if sign[0]==sign[1] else D
    load=[A*a+coupling+residual[0]+drag,(B+drive.extra_inertia2)*a+coupling+residual[1]+drag]
    N=(drive.N1,drive.N2)
    tau=[L/(n*drive.efficiency)+n*motor.rotor_inertia*a for L,n in zip(load,N)]
    speed=[n*v for n in N];phase=[x/motor.kt for x in tau]
    copper=sum((x/motor.motor_constant)**2 for x in tau)
    mech=sum(x*y for x,y in zip(tau,speed))
    source=mech/power.inverter_efficiency+copper;regen=mech*power.inverter_efficiency
    # All three extra-inertia allocations bounded by f=1; include all
    # relative drag terms even if a particular ramp has zero relative speed.
    remote=max(normal_bound,(B+drive.extra_inertia2)*a+coupling+G+D)
    radius=m.belts.remote_teeth*m.belts.pitch/(2*math.pi)
    lower=remote/(2*radius)+SLACK
    upper=(m.belts.remote_proof_reaction-REACTION_MARGIN)/2
    initial=pose[1]-pose[0];final=initial+math.degrees((sign[1]-sign[0])*v*T/2)
    amin,amax=sorted((initial,final))
    margins=dict(torque_Nm=motor.peak_torque-max(tau),phase_A=motor.peak_current-max(phase),
        source_W=min(m.limits.peak_total_bus_power_W,m.limits.minimum_bus_voltage*power.pulse_current)-source,
        regen_W=power.regen_sink_power-regen,speed_rad_s=m.limits.link_absolute_speed_rad_s-v,
        relative_lower_deg=amin-m.joint.q2_min_deg,relative_upper_deg=m.joint.q2_max_deg-amax,
        strict_tension_interval_N=upper-lower)
    feasible=all(x>=0 for k,x in margins.items() if k!='strict_tension_interval_N') and margins['strict_tension_interval_N']>0
    return dict(initial_speed_rad_s=v,duration_s=T,absolute_motor_torque_bound_Nm=tau,
        absolute_phase_current_bound_A=phase,source_power_upper_W=source,regen_power_upper_W=regen,
        source_energy_upper_J=source*T,regen_energy_upper_J=regen*T,
        negative_shaft_energy_upper_J=[x*y*T for x,y in zip(tau,speed)],
        relative_angle_interval_deg=[amin,amax],remote_bound_Nm=remote,
        strict_common_interval_N=[lower,upper],margins=margins,
        sufficient_model_inequalities_met=feasible,actual_stop_feasible=None)

def boundary(m,p,setting,D,T,pose,sign,normal_bound):
    calc=lambda v:bounds(m,p,setting,D,v,T,pose,sign,normal_bound)
    zero=calc(0.);cap=calc(m.limits.link_absolute_speed_rad_s)
    if not zero['sufficient_model_inequalities_met']:
        return dict(status='NO_SPEED_CERTIFIED_BY_SUFFICIENT_MODEL',passing_lower=None,failing_upper=zero)
    if cap['sufficient_model_inequalities_met']:
        return dict(status='CONFIGURED_CAP_MEETS_MODEL',passing_lower=cap,failing_upper=None)
    lo,hi=0.,m.limits.link_absolute_speed_rad_s
    for _ in range(ITERATIONS):
        mid=(lo+hi)/2
        if calc(mid)['sufficient_model_inequalities_met']:lo=mid
        else:hi=mid
    return dict(status='BRACKETED_SUFFICIENT_MODEL_BOUNDARY',passing_lower=calc(lo),failing_upper=calc(hi))

def unique(rows,key):
    out={x[key]:x for x in rows}
    if len(out)!=len(rows):raise ValueError('duplicate identity: '+key)
    return out

def report(m,motor,remote,insert,low,focus):
    if focus['motor_report_sha256']!=digest(motor) or focus['remote_report_sha256']!=digest(remote) or remote['insert_report_sha256']!=digest(insert) or motor['insert_report_sha256']!=digest(insert):
        raise ValueError('same-run parent digest mismatch')
    ins=unique(insert['cases'],'case_id');rr=unique(remote['cases'],'case_id');mm=unique(motor['cases'],'case_id');ff=unique(focus['cases'],'case_id')
    expected={x['case_id'] for x in ins.values() if x['design_key']['overlap_mm']==FOCUS_LENGTH and x['design_key']['bore_radius_mm'] in FOCUS_RADII}
    if len(expected)!=16 or set(mm)!=expected or set(ff)!=expected:raise ValueError('focus identity mismatch')
    cuts={x['case_id']:x['ideal_rim_to_bridge_path']['minimum_moment_sum_mm3'] for x in low['cases']}
    rows=[]
    for cid in sorted(expected):
        c=mm[cid];old=ins[cid];rem=rr[cid];K=cuts[old['design_key']['parent_case_id']]
        _compare(remote_evaluate(m,old,K),rem,'remote focus')
        if c['fore_mass_com_I']!=old['fore_mass_com_I'] or c['design_key']!=old['design_key']:raise ValueError('mass/design mismatch')
        u,f=c['upper_mass_com_I'],c['fore_mass_com_I']
        alt=replace(m,arm=replace(m.arm,m1=u[0],c1=u[1],I1=u[2],m2=f[0],c2=f[1],I2=f[2]))
        groups=[]
        for p,setting,D,pose,sign in itertools.product((3.,5.),(0.,3.,5.),(0.,.25,1.),POSES,SIGNS):
            normal=[x for x in rem['scenarios'] if x['payload_kg']==p and x['relative_drag_Nm']==D]
            Q=max(x['normal_bound_Nm'] for x in normal)
            cycles=[x for x in c['cycles'] if (x['payload_kg'],x['setting_kg'],x['relative_drag_Nm'])==(p,setting,D)]
            if len(cycles)!=4:raise ValueError('normal population')
            b=[]
            for T in DURATIONS:
                z=boundary(alt,p,setting,D,T,pose,sign,Q)
                passing=z['passing_lower']
                if passing is not None:
                    v=passing['initial_speed_rad_s'];F=force_bound(alt,p,v,v/T)
                    passing['conditional_full_body_stop_insert_demand']=demand(F,passing['remote_bound_Nm'],FOCUS_LENGTH,old['design_key']['bore_radius_mm'])
                    passing['conditional_full_remote_cut_demand_MPa']=1000*passing['remote_bound_Nm']/K
                b.append(dict(duration_s=T,**z))
            valid=[x['passing_lower'] for x in b if x['passing_lower'] is not None]
            # Nondominance only among explored durations: maximize speed,
            # minimize duration. No interpolation or continuous-time optimum.
            front=[x for x in valid if not any(y['initial_speed_rad_s']>=x['initial_speed_rad_s'] and y['duration_s']<=x['duration_s'] and (y['initial_speed_rad_s']>x['initial_speed_rad_s'] or y['duration_s']<x['duration_s']) for y in valid)]
            groups.append(dict(payload_kg=p,setting_kg=setting,relative_drag_Nm=D,initial_pose_deg=list(pose),velocity_signs=list(sign),
                normal_rms_reference_all=all(x['rated_torque_rms_reference_met'] for x in cycles),
                normal_sampled_guard_all=all(x['model_sampled_peak_guard_at_min_bus'] for x in cycles),
                durations=b,discrete_speed_duration_front=[dict(duration_s=x['duration_s'],initial_speed_rad_s=x['initial_speed_rad_s']) for x in front]))
        # Compare each old finite example against the analytic upper bounds,
        # not against a claimed actual admissible speed.
        checked=0
        seen=set()
        for z in ff[cid]['scenarios']:
            p,setting,D,T=(z[k] for k in ('payload_kg','setting_kg','relative_drag_Nm','stop_time_s'))
            rs=[x for x in rem['scenarios'] if (x['payload_kg'],x['relative_drag_Nm'],x['speed_scope'],x['stop_time_s'])==(p,D,z['speed_scope'],T)]
            v=rs[0]['initial_speed_bound_rad_s'];Q=max(x['normal_bound_Nm'] for x in rs)
            if len(z['stop_samples'])!=8:raise ValueError('stop sample population mismatch')
            for s in z['stop_samples']:
                key=(p,setting,D,T,z['speed_scope'],tuple(s['initial_pose_deg']),tuple(s['initial_velocity_signs']))
                if key in seen or tuple(s['initial_pose_deg']) not in POSES or tuple(s['initial_velocity_signs']) not in SIGNS:raise ValueError('stop sample identity mismatch')
                seen.add(key)
                u=bounds(alt,p,setting,D,v,T,s['initial_pose_deg'],s['initial_velocity_signs'],Q)
                if any(a>b+1e-8 for a,b in zip(s['motor_peak_abs_torque_Nm'],u['absolute_motor_torque_bound_Nm'])) or s['bus_peak_source_W']>u['source_power_upper_W']+1e-8 or s['bus_peak_regeneration_W']>u['regen_power_upper_W']+1e-8:
                    raise ValueError('sample exceeds analytical bound')
                if any(a>b+1e-8 for a,b in zip(s['motor_peak_abs_phase_current_A'],u['absolute_phase_current_bound_A'])) or any(a>b+1e-8 for a,b in zip(s['motor_negative_mechanical_energy_J'],u['negative_shaft_energy_upper_J'])) or s['source_energy_J']>u['source_energy_upper_J']+1e-8 or s['regen_energy_J']>u['regen_energy_upper_J']+1e-8:
                    raise ValueError('sample energy/current exceeds analytical bound')
                checked+=1
        if checked!=864:raise ValueError('prior trace population mismatch')
        rows.append(dict(case_id=cid,design_key=c['design_key'],bearing=c['bearing'],groups=groups,prior_trace_bound_checks=checked))
    return dict(study_version=VERSION,focus_report_sha256=digest(focus),case_count=len(rows),
        group_count=sum(len(x['groups']) for x in rows),duration_count=sum(len(g['durations']) for x in rows for g in x['groups']),
        prior_trace_bound_checks=sum(x['prior_trace_bound_checks'] for x in rows),cases=rows,
        actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Sufficient triangle inequalities only; failure means unproven, not actual infeasibility. Equal absolute initial speeds at four corners, two poses, eight durations only.',
          'No general velocity-vector region, absolute angle/collision/clearance, acceleration onset/jerk/holding transition, actual terminal voltage, motor/thermal/brake or material capacity.',
          'Monotone in v under fixed duration and direction; bracket is a numerical boundary of conservative inequalities, not actual maximal speed.',
          '10 N slack and 50 N proof-reference margins are illustrative. Normal cycle flags separate, not operating authorization. Same-run inputs only.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results')
    p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_fore_motor_cycle.json'),load('cad_fore_remote_envelope.json'),
        load('cad_fore_insert_trade.json'),load('cad_low_overhang_interfaces.json'),load('cad_focus_stop_trade.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
