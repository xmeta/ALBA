"""Uncertain two-axis smooth-stop hypotheses. Not a runtime safety guard."""
import argparse
from dataclasses import replace
import itertools
import json
import math
from pathlib import Path
from linear_stop_region import unique
from envelope import ROOT,load_model
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from fore_remote_envelope import evaluate as remote_evaluate
from system_trade import distal_coefficients
from domestic_axial_trade import project
from fore_insert_trade import demand
from focus_stop_trade import POSES

VERSION='alba-uncertain-smooth-stop-v1'
DIRECTIONS=tuple((x,y) for x,y in itertools.product((-1.,-.5,0.,.5,1.),repeat=2) if max(abs(x),abs(y))==1.)
TIMES=(.125,.2,.3,.5)
# Illustrative independent error/latency/reserve hypotheses, not measured.
DELAY=.020
VELOCITY_ERROR=.05
ANGLE_ERROR_DEG=1.
TORQUE_RESERVE=.5
PHASE_RESERVE=2.
POWER_RESERVE=50.
SPEED_RESERVE=.1
JOINT_RESERVE_DEG=2.
SPAN_RESERVE=10.
REACTION_RESERVE=50.
NUMERICAL_RESERVE=1e-6

def cosine_max(lo,hi):
    if math.ceil(lo/math.pi)<=math.floor(hi/math.pi):return 1.
    return max(abs(math.cos(lo)),abs(math.cos(hi)))

def interval(q,w,T):
    # Coast with constant actual velocity during delay, then speed multiplier
    # 1-3u²+2u³. Integral over ramp is T/2. Hull expands monotonically
    # with ray magnitude, plus independent angle and speed errors.
    d=w*(DELAY+T/2)
    error=math.radians(ANGLE_ERROR_DEG)+VELOCITY_ERROR*(DELAY+T/2)
    return q+min(0.,d)-error,q+max(0.,d)+error

def bound(m,p,setting,D,pose,velocity,T,Qnormal,Fnormal):
    if len(pose)!=2 or len(velocity)!=2 or T<=0 or min(p,setting,D,Qnormal,Fnormal)<0 or not all(math.isfinite(x) for x in (*pose,*velocity,T,p,setting,D,Qnormal,Fnormal)):
        raise ValueError('invalid hypothesis')
    a=m.arm;d=m.drive;mot=m.motor;power=m.power;mt=p+a.tool_mass
    V=[abs(x)+VELOCITY_ERROR for x in velocity]
    acc=[1.5*v/T for v in V];jerk=[6*v/T**2 for v in V]
    q=[interval(math.radians(x),w,T) for x,w in zip(pose,velocity)]
    # Relative displacement uses the correlated common multiplier, not
    # the difference of separate time-independent angle hulls.
    rel=math.radians(pose[1]-pose[0]);dr=(velocity[1]-velocity[0])*(DELAY+T/2)
    e=2*(math.radians(ANGLE_ERROR_DEG)+VELOCITY_ERROR*(DELAY+T/2))
    amin,amax=map(math.degrees,(rel+min(0.,dr)-e,rel+max(0.,dr)+e))
    A=a.I1+a.m1*a.c1**2+(a.m2+mt)*a.L1**2+d.extra_inertia1
    B,H,G=distal_coefficients(m,p)
    g1=9.81*(a.m1*a.c1+(a.m2+mt)*a.L1);rho=m.balancer.payload_compensation_fraction
    grav=[abs(g1-9.81*rho*setting*a.L1)*cosine_max(*q[0]),abs(G-9.81*rho*setting*a.L2)*cosine_max(*q[1])]
    h=[H*math.hypot(acc[1],V[1]**2),H*math.hypot(acc[0],V[0]**2)]
    L=[A*acc[0]+h[0]+grav[0]+D,(B+d.extra_inertia2)*acc[1]+h[1]+grav[1]+D]
    N=[d.N1,d.N2];tau=[l/(n*d.efficiency)+n*mot.rotor_inertia*b for l,n,b in zip(L,N,acc)]
    speed=[n*v for n,v in zip(N,V)];phase=[x/mot.kt for x in tau]
    mech=sum(x*y for x,y in zip(tau,speed))
    source=mech/power.inverter_efficiency+sum((x/mot.motor_constant)**2 for x in tau);regen=mech*power.inverter_efficiency
    stop=(B+d.extra_inertia2)*acc[1]+h[1]+G*cosine_max(*q[1])+D
    peak=max(Qnormal,stop);r=m.belts.remote_teeth*m.belts.pitch/(2*math.pi)
    lo=peak/(2*r)+SPAN_RESERVE;hi=(m.belts.remote_proof_reaction-REACTION_RESERVE)/2
    F=(a.m2+mt)*9.81+(a.m2+mt)*a.L1*math.hypot(acc[0],V[0]**2)+(a.m2*a.c2+mt*a.L2)*math.hypot(acc[1],V[1]**2)
    margins=dict(torque_Nm=mot.peak_torque-TORQUE_RESERVE-max(tau),phase_A=mot.peak_current-PHASE_RESERVE-max(phase),
        source_W=min(m.limits.peak_total_bus_power_W,m.limits.minimum_bus_voltage*power.pulse_current)-POWER_RESERVE-source,
        regen_W=power.regen_sink_power-POWER_RESERVE-regen,
        speed_rad_s=m.limits.link_absolute_speed_rad_s-SPEED_RESERVE-max(V),
        relative_lower_deg=amin-m.joint.q2_min_deg-JOINT_RESERVE_DEG,
        relative_upper_deg=m.joint.q2_max_deg-amax-JOINT_RESERVE_DEG,
        strict_tension_interval_N=hi-lo)
    ok=all(x>NUMERICAL_RESERVE for x in margins.values())
    return dict(nominal_velocity_rad_s=list(velocity),absolute_speed_box_rad_s=V,absolute_acceleration_box_rad_s2=acc,
        absolute_jerk_box_rad_s3=jerk,absolute_angle_hulls_deg=[[math.degrees(x) for x in v] for v in q],
        relative_angle_hull_deg=[amin,amax],motor_torque_bound_Nm=tau,phase_bound_A=phase,
        source_upper_W=source,regen_upper_W=regen,source_energy_upper_J=source*(T+DELAY),
        regen_energy_upper_J=regen*(T+DELAY),stop_remote_bound_Nm=stop,combined_remote_bound_Nm=peak,
        common_interval_N=[lo,hi],combined_force_bound_N=max(Fnormal,F),margins=margins,
        sufficient_model_inequalities_met=ok,actual_stop_feasible=None)

def bracket(m,p,setting,D,pose,ray,T,Q,F):
    if len(ray)!=2 or max(abs(x) for x in ray)!=1:raise ValueError('invalid normalized ray')
    def calc(v):return bound(m,p,setting,D,pose,[v*x for x in ray],T,Q,F)
    lo=0.;hi=m.limits.link_absolute_speed_rad_s
    zero=calc(lo);cap=calc(hi)
    if not zero['sufficient_model_inequalities_met']:return dict(status='UNPROVEN_AT_ZERO',passing=None,failing=zero)
    if cap['sufficient_model_inequalities_met']:return dict(status='CAP_MEETS_MODEL',passing=cap,failing=None)
    for _ in range(40):
        mid=(lo+hi)/2
        if calc(mid)['sufficient_model_inequalities_met']:lo=mid
        else:hi=mid
    return dict(status='BRACKETED',passing=calc(lo),failing=calc(hi))

def report(m,motor,remote,insert,low,region,focus):
    if region['focus_report_sha256']!=digest(focus) or focus['motor_report_sha256']!=digest(motor) or focus['remote_report_sha256']!=digest(remote) or motor['insert_report_sha256']!=digest(insert) or remote['insert_report_sha256']!=digest(insert):
        raise ValueError('same-run parent mismatch')
    ms=unique(motor['cases'],'case_id');rs=unique(remote['cases'],'case_id');ins=unique(insert['cases'],'case_id');ls=unique(low['cases'],'case_id')
    if len(ms)!=16 or set(ms)!=set(unique(region['cases'],'case_id')):raise ValueError('focus identity mismatch')
    out=[]
    for cid,c in sorted(ms.items()):
        old=ins[cid];rr=rs[cid];K=ls[old['design_key']['parent_case_id']]['ideal_rim_to_bridge_path']['minimum_moment_sum_mm3']
        _compare(remote_evaluate(m,old,K),rr,'remote focus')
        if c['fore_mass_com_I']!=old['fore_mass_com_I'] or c['design_key']!=old['design_key']:raise ValueError('mass identity mismatch')
        u,f=c['upper_mass_com_I'],c['fore_mass_com_I'];alt=replace(m,arm=replace(m.arm,m1=u[0],c1=u[1],I1=u[2],m2=f[0],c2=f[1],I2=f[2]))
        s,root,ro=(10.,-22.,8.5) if c['bearing']=='61903-2RS1' else (12.,-24.,10.)
        support=dict(support_z_mm=[-s,s],root_z_mm=root,shaft_radii_mm=[ro,6.])
        rows=[]
        for p,setting,pose,ray,T in itertools.product((3.,5.),(0.,3.,5.),POSES,DIRECTIONS,TIMES):
            scenarios=[x for x in rr['scenarios'] if x['payload_kg']==p]
            Q=max(x['normal_bound_Nm'] for x in scenarios);F=max(x['normal_force_bound_N'] for x in scenarios)
            z=bracket(alt,p,setting,1.,pose,ray,T,Q,F);b=z['passing']
            if b is not None:
                P=sum(b['common_interval_N'])/2
                b['illustrative_common_midpoint_N']=P
                b['conditional_support_loads']=project(support,b['combined_force_bound_N'],2*P,31.)
                b['conditional_insert_demand']=demand(b['combined_force_bound_N'],b['combined_remote_bound_Nm'],30.,old['design_key']['bore_radius_mm'])
                b['conditional_cut_demand_MPa']=1000*b['combined_remote_bound_Nm']/K
            normal=[x for x in c['cycles'] if x['payload_kg']==p and x['setting_kg']==setting]
            if len(normal)!=12:raise ValueError('normal cycle population mismatch')
            rows.append(dict(normal_rms_reference_all=all(x['rated_torque_rms_reference_met'] for x in normal),
                normal_sampled_guard_all=all(x['model_sampled_peak_guard_at_min_bus'] for x in normal),
                payload_kg=p,setting_kg=setting,initial_pose_deg=list(pose),normalized_velocity_ray=list(ray),duration_s=T,**z))
        out.append(dict(case_id=cid,design_key=c['design_key'],bearing=c['bearing'],rows=rows))
    # Compare common ray speed minima on this finite exploration, not an
    # admissible region for unenumerated poses or estimated model errors.
    summary=[]
    for p,T in itertools.product((3.,5.),TIMES):
        for matched in (False,True):
            g=[(c['case_id'],z) for c in out for z in c['rows'] if z['payload_kg']==p and z['duration_s']==T and (not matched or z['setting_kg']==p)]
            valid=[(max(abs(x) for x in z['passing']['nominal_velocity_rad_s']),cid,z) for cid,z in g if z['passing'] is not None]
            v=min((x[0] for x in valid),default=None) if len(valid)==len(g) else None
            summary.append(dict(payload_kg=p,duration_s=T,matched_setting_only=matched,condition_count=len(g),passing_count=len(valid),
                common_sampled_ray_speed_boundary_rad_s=v,limiting_cases=[dict(case_id=cid,setting_kg=z['setting_kg'],pose=z['initial_pose_deg'],ray=z['normalized_velocity_ray']) for x,cid,z in valid if v is not None and x==v]))
    return dict(study_version=VERSION,linear_region_sha256=digest(region),motor_report_sha256=digest(motor),
        assumptions=dict(delay_s=DELAY,velocity_error_rad_s=VELOCITY_ERROR,angle_error_deg=ANGLE_ERROR_DEG,torque_reserve_Nm=TORQUE_RESERVE,
            phase_reserve_A=PHASE_RESERVE,power_reserve_W=POWER_RESERVE,speed_reserve_rad_s=SPEED_RESERVE,joint_reserve_deg=JOINT_RESERVE_DEG,
            low_span_reserve_N=SPAN_RESERVE,reaction_reference_reserve_N=REACTION_RESERVE,numerical_reserve=NUMERICAL_RESERVE,worst_relative_drag_Nm=1.),
        case_count=len(out),condition_count=sum(len(x['rows']) for x in out),summary=summary,cases=out,
        actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Constant velocity delay then cubic velocity ramp to rest, with exact tracking assumed. Acceleration continuous at joins; jerk bounded during ramp, no real jerk capability.',
            'Independent fixed angle/velocity errors are hypotheses, not calibrated uncertainty. No disturbance during delay, actuator tracking or holding/brake/fault transition proof.',
            'Analytic box bound for each arbitrary initial vector input; reported rays/poses finite. Monotone hulls per fixed ray, not full state-space coverage.',
            'Positive numerical reserve is illustrative, not interval arithmetic or formal floating point error proof.',
            'Only relative angle range, not collision clearance. Support/insert/cut values are demands, not structural constraints. No capacity, terminal voltage, thermal, cost or approval. Same-run parent digests not independent trust anchors.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    result=report(load_model(ROOT/'config/nominal.toml'),load('cad_fore_motor_cycle.json'),load('cad_fore_remote_envelope.json'),load('cad_fore_insert_trade.json'),load('cad_low_overhang_interfaces.json'),load('cad_linear_stop_region.json'),load('cad_focus_stop_trade.json'))
    a.report.write_text(json.dumps(result,separators=(',',':'),allow_nan=False)+'\n')
