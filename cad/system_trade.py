"""Whole-arm mass and distal transmission sensitivity, not an operating envelope.
SI units. Joint mass replacements are hypothetical; no candidate is released.
"""
from dataclasses import replace
import argparse
import itertools
import json
import math
from pathlib import Path
import numpy as np
from envelope import ROOT, load_model
from scope import validate_scope
from mass_budget import ledger
from alba2_model import minimum_jerk, inverse_dynamics, electrical_power_series, power_and_speed_limit

# The same three allocations removed in elbow_stack, including the upper tip.
REPLACED = {('upper','tip block/insert'),('fore','root block/insert'),
            ('fore','elbow pulley/hub/bearing rotating set')}
# Study axis: total moving arm mass, with all additional mass at elbow.
TARGETS_KG = (.55,.60,.65,.70,.75)
SPLITS = (0.,.5,1.) # fraction of replacement assigned to upper carrier
GYRATION_M = .035 # assumed component gyration radius about elbow axis


def substitute(m,total,upper_share):
    """Hypothetical elbow-local mass replacement, preserving the rest of ledger.

    Does not imply packaging, full CAD mass or actual ownership. Both link
    allocations share the elbow center; rotational inertia changes with share.
    """
    validate_scope(m)
    if not math.isfinite(total) or not 0<=upper_share<=1:
        raise ValueError('invalid mass or share')
    rows=ledger(m)
    kept=[r for r in rows if r['owner'] in ('upper','fore') and (r['owner'],r['name']) not in REPLACED]
    residual=total-sum(r['mass_kg'] for r in kept)
    if residual<=0: raise ValueError('mass below retained allocations')
    for owner,share,x in [('upper',upper_share,m.arm.L1),('fore',1-upper_share,0.)]:
        mass=residual*share
        kept.append(dict(owner=owner,mass_kg=mass,x_m=x,I_com_kgm2=mass*GYRATION_M**2))
    def combine(owner):
        rr=[r for r in kept if r['owner']==owner]
        mass=sum(r['mass_kg'] for r in rr)
        com=sum(r['mass_kg']*r['x_m'] for r in rr)/mass
        inertia=sum(r['I_com_kgm2']+r['mass_kg']*(r['x_m']-com)**2 for r in rr)
        return mass,com,inertia
    a,b=combine('upper'),combine('fore')
    # Retain nominal extras as-is, not an identified inertia allowance.
    return replace(m,arm=replace(m.arm,m1=a[0],c1=a[1],I1=a[2],m2=b[0],c2=b[1],I2=b[2])),residual


def distal_coefficients(m,payload):
    if not math.isfinite(payload) or payload<0: raise ValueError('invalid payload')
    a=m.arm; mt=a.tool_mass+payload
    return (a.I2+a.m2*a.c2**2+mt*a.L2**2,
            a.L1*(a.m2*a.c2+mt*a.L2),9.81*(a.m2*a.c2+mt*a.L2))


def distal_torque(m,payload,q,w,acc):
    """Distal rigid-body demand in absolute angles; upstream springs excluded."""
    q,w,acc=map(lambda a:np.asarray(a,dtype=float),(q,w,acc))
    if q.shape!=w.shape or q.shape!=acc.shape or q.ndim==0 or q.shape[-1]!=2 or not all(np.all(np.isfinite(a)) for a in (q,w,acc)):
        raise ValueError('invalid state')
    B,H,G=distal_coefficients(m,payload); d=q[...,0]-q[...,1]
    return B*acc[...,1]+H*(np.cos(d)*acc[...,0]-np.sin(d)*w[...,0]**2)+G*np.cos(q[...,1])


def distal_box_bound(m,payload,v1,a1,a2):
    """Analytic triangle/Cauchy bound for arbitrary angles in stated box only."""
    if not all(math.isfinite(x) and x>=0 for x in (payload,v1,a1,a2)):
        raise ValueError('invalid kinematic box')
    B,H,G=distal_coefficients(m,payload)
    return B*a2+H*math.hypot(a1,v1**2)+G


def trajectory(T,delta_deg,n=1001):
    t=np.linspace(0,T,n)
    tracks=[minimum_jerk(t,T,0.,math.radians(d)) for d in delta_deg]
    return tuple(np.column_stack([tracks[0][i],tracks[1][i]]) for i in range(3))


def sample(m,payload,setting,T,delta):
    q,w,a=trajectory(T,delta)
    tau=np.asarray([inverse_dynamics(m,x,y,z,payload,setting) for x,y,z in zip(q,w,a)])
    mt,vel,_,_,_,_,bus,_=electrical_power_series(m,tau,w,a)
    remote=distal_torque(m,payload,q,w,a)
    radius=m.belts.remote_teeth*m.belts.pitch/(2*math.pi)
    return dict(motor_peak_Nm=np.max(np.abs(mt),axis=0).tolist(),bus_peak_W=float(np.max(bus)),
                regen_peak_W=float(max(0.,-np.min(bus))),sampled_remote_peak_Nm=float(np.max(np.abs(remote))),
                sampled_effective_tension_N=float(np.max(np.abs(remote))/radius),
                passes_existing_peak_model=power_and_speed_limit(m,mt,vel,bus,m.limits.minimum_bus_voltage))


def guard_configuration(m):
    """Inputs and actual thresholds used by power_and_speed_limit, not ratings."""
    return dict(bus_voltage_V=m.limits.minimum_bus_voltage,
                allowed_bus_voltage_V=[m.limits.minimum_bus_voltage,m.power.bus_max_voltage],
                peak_motor_torque_Nm=m.motor.peak_torque,
                link_absolute_speed_rad_s=m.limits.link_absolute_speed_rad_s,
                motor_speed_rad_s=[m.drive.N1*m.limits.link_absolute_speed_rad_s,m.drive.N2*m.limits.link_absolute_speed_rad_s],
                positive_power_ceiling_W=m.limits.peak_total_bus_power_W,
                pulse_current_A=m.power.pulse_current,
                regen_sink_power_W=m.power.regen_sink_power,
                comparison_slack=1e-8)


def report(m):
    validate_scope(m)
    moves={'corotation':(60,60),'counterrotation':(60,-60),'shoulder_only':(60,0),'forearm_only':(0,60)}
    cases=[]
    for total,share in itertools.product(TARGETS_KG,SPLITS):
        alt,elbow=substitute(m,total,share)
        bench=[]
        for payload,T in [(m.duty.hd_payload,m.duty.hd_move_time),(m.duty.medium_payload,m.duty.medium_move_time)]:
            v=1.875*math.pi/3/T; a=10/math.sqrt(3)*math.pi/3/T**2
            bound=distal_box_bound(alt,payload,v,a,a)
            moves_out={name:sample(alt,payload,payload,T,delta) for name,delta in moves.items()}
            bench.append(dict(payload_kg=payload,T_s=T,payload_mass_ratio=payload/total,
                              distal_box_bound_Nm=bound,assumed_velocity_max_rad_s=v,assumed_acceleration_max_rad_s2=a,
                              moves=moves_out))
        cases.append(dict(moving_mass_kg=total,upper_share=share,elbow_allocation_kg=elbow,
                          upper=[alt.arm.m1,alt.arm.c1,alt.arm.I1],fore=[alt.arm.m2,alt.arm.c2,alt.arm.I2],benchmarks=bench))
    # Isolate incorrect compensation with nominal model, not combined with mass trade.
    mismatch=[]
    for p,s in itertools.product((0.,3.,5.),(0.,3.,5.)):
        mismatch.append(dict(payload_kg=p,setting_kg=s,**sample(m,p,s,.65,(60,-60))))
    return dict(status='SYSTEM_SENSITIVITY_ONLY_OPEN',case_count=len(cases),cases=cases,nominal_balance_mismatch=mismatch,
                guard_configuration=guard_configuration(m),
                guard_summary={'matched_passes':sum(x['passes_existing_peak_model'] for c in cases for b in c['benchmarks'] for x in b['moves'].values()),
                               'matched_count':sum(len(b['moves']) for c in cases for b in c['benchmarks']),
                               'mismatch_passes':sum(x['passes_existing_peak_model'] for x in mismatch),'mismatch_count':len(mismatch)},
                scope='Hypothetical elbow-local allocations with 35 mm gyration radius; base extras unchanged. Sampled planar minimum-jerk movements, not an operating rating. Analytic distal torque bound applies only to ideal rigid-body terms in the stated speed/acceleration box; excludes transmission inertia/friction, external disturbances and faults. No capacity/guard threshold, geometry or hardware acceptance. Axial loads, actual mass distribution, cost, thermal and voltage map remain OPEN.')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--report',type=Path,default=ROOT/'results/cad_system_trade.json');args=ap.parse_args()
    args.report.write_text(json.dumps(report(load_model(ROOT/'config/nominal.toml')),separators=(',',':'))+'\n')
