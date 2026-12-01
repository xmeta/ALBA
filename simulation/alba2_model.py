"""ALBA-2 reference model.

Scope:
- exact 2R rigid-body dynamics in absolute-link coordinates,
- payload-only passive gravity compensation,
- motor/drive reflected inertia,
- timing-belt geometry and force envelopes,
- first-order electrical/DC-bus power estimation,
- cyclic-duty metrics.

Not modeled as truth until measured:
- belt stiffness/damping and tooth capacity,
- iron/core losses, inverter fixed/switching losses,
- bearing/seal friction,
- adhesive peel/free-edge stress,
- structural flexible modes and thermal RC parameters.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import math
import tomllib
import numpy as np

G = 9.81

@dataclass(frozen=True)
class Arm:
    L1: float; L2: float; m1: float; m2: float
    c1: float; c2: float; I1: float; I2: float; tool_mass: float
    moving_arm_mass_target: float

@dataclass(frozen=True)
class Motor:
    rated_torque: float; peak_torque: float
    rated_speed_rpm: float; no_load_speed_rpm: float
    rotor_inertia: float; motor_constant: float; kt: float
    rated_current: float; peak_current: float

@dataclass(frozen=True)
class Drive:
    N1: float; N2: float; efficiency: float
    extra_inertia1: float; extra_inertia2: float

@dataclass(frozen=True)
class Belts:
    pitch: float; primary_small_teeth: int; j1_large_teeth: int; j2_large_teeth: int
    remote_teeth: int; j1_length: float; j2_length: float; remote_length: float
    remote_center: float; primary_width: float; remote_width: float
    slack_fraction_low: float; slack_fraction_high: float
    primary_proof_reaction: float; remote_proof_reaction: float
    minimum_teeth_in_mesh: float

@dataclass(frozen=True)
class Balancer:
    payload_compensation_fraction: float
    spring_rate1: float; spring_rate2: float
    moving_anchor_radius1: float; moving_anchor_radius2: float
    carriage_max: float; spring_pack_proof_force: float

@dataclass(frozen=True)
class Power:
    bus_nominal_voltage: float; bus_max_voltage: float; controller_max_voltage: float
    inverter_efficiency: float; continuous_power: float; pulse_power: float
    continuous_current: float; pulse_current: float; main_fuse_current: float
    regen_sink_power: float

@dataclass(frozen=True)
class Duty:
    hd_payload: float; hd_move_deg: float; hd_move_time: float; hd_dwell_time: float; hd_cycles_per_min: float
    medium_payload: float; medium_move_deg: float; medium_move_time: float; medium_dwell_time: float; medium_cycles_per_min: float
    thermal_min_duration_min: float; thermal_slope_limit_c_per_10min: float
    ambient_nominal_c: float; ambient_tolerance_c: float

@dataclass(frozen=True)
class Joint:
    q2_min_deg: float; q2_max_deg: float; cable_flex_life_cycles: int

@dataclass(frozen=True)
class Bond:
    provisional_average_shear_allowable_mpa: float
    coupon_min_rt_mpa: float; coupon_mean_rt_mpa: float
    conditioned_retention_fraction: float; bond_overlap_mm: float
    thermal_cycle_count: int; humidity_hours: float

@dataclass(frozen=True)
class Targets:
    equivalent_torsional_stiffness: float
    first_torsional_mode_hz: float
    backdrive_torque: float
    hd_payload_to_moving_mass: float
    medium_payload_to_moving_mass: float
    dynamic_tcp_rms_target_m: float
    dynamic_tcp_peak_target_m: float
    dynamic_settling_target_s: float

@dataclass(frozen=True)
class Geometry:
    primary_pitch_circle_clearance_min: float
    virtual_anchor_min_gap: float
    link_belt_separation_min: float
    upper_spar_center_offset: float
    upper_spar_radius: float
    remote_belt_radial_thickness: float

@dataclass(frozen=True)
class HoldingBrakes:
    phi1_static_rated_Nm: float
    phi2_static_rated_Nm: float

@dataclass(frozen=True)
class Limits:
    link_absolute_speed_rad_s: float
    minimum_bus_voltage: float
    peak_total_bus_power_W: float

@dataclass(frozen=True)
class Model:
    arm: Arm; motor: Motor; drive: Drive; belts: Belts; balancer: Balancer
    power: Power; duty: Duty; joint: Joint; bond: Bond; targets: Targets
    geometry: Geometry; holding_brakes: HoldingBrakes; limits: Limits


def load_model(path: str | Path) -> Model:
    with open(path, 'rb') as f:
        d = tomllib.load(f)
    return Model(
        Arm(**d['arm']), Motor(**d['motor']), Drive(**d['drive']), Belts(**d['belts']),
        Balancer(**d['balancer']), Power(**d['power']), Duty(**d['duty']),
        Joint(**d['joint']), Bond(**d['bond']), Targets(**d['targets']),
        Geometry(**d['geometry']), HoldingBrakes(**d['holding_brakes']), Limits(**d['limits'])
    )


def tip_mass(model: Model, payload: float) -> float:
    return model.arm.tool_mass + payload


def forward_kinematics(model: Model, phi: np.ndarray) -> np.ndarray:
    a = model.arm; p1, p2 = phi
    return np.array([a.L1*math.cos(p1)+a.L2*math.cos(p2),
                     a.L1*math.sin(p1)+a.L2*math.sin(p2)])


def jacobian(model: Model, phi: np.ndarray) -> np.ndarray:
    a=model.arm; p1,p2=phi
    return np.array([[-a.L1*math.sin(p1), -a.L2*math.sin(p2)],
                     [ a.L1*math.cos(p1),  a.L2*math.cos(p2)]])


def mass_matrix(model: Model, phi: np.ndarray, payload: float, include_motor=True) -> np.ndarray:
    a,m,d=model.arm,model.motor,model.drive; mt=tip_mass(model,payload)
    delta=float(phi[0]-phi[1])
    A=a.I1+a.m1*a.c1**2+(a.m2+mt)*a.L1**2+d.extra_inertia1
    B=a.I2+a.m2*a.c2**2+mt*a.L2**2+d.extra_inertia2
    H=a.m2*a.L1*a.c2+mt*a.L1*a.L2
    if include_motor:
        A += d.N1**2*m.rotor_inertia
        B += d.N2**2*m.rotor_inertia
    return np.array([[A,H*math.cos(delta)],[H*math.cos(delta),B]])


def coriolis_vector(model: Model, phi: np.ndarray, dphi: np.ndarray, payload: float) -> np.ndarray:
    a=model.arm; mt=tip_mass(model,payload)
    H=a.m2*a.L1*a.c2+mt*a.L1*a.L2
    s=math.sin(float(phi[0]-phi[1]))
    return np.array([H*s*dphi[1]**2, -H*s*dphi[0]**2])


def gravity_coefficients(model: Model, payload: float) -> np.ndarray:
    a=model.arm; mt=tip_mass(model,payload)
    return np.array([G*(a.m1*a.c1+(a.m2+mt)*a.L1),
                     G*(a.m2*a.c2+mt*a.L2)])


def payload_gravity_coefficients(model: Model, payload: float) -> np.ndarray:
    a=model.arm
    return np.array([G*payload*a.L1, G*payload*a.L2])


def gravity_vector(model: Model, phi: np.ndarray, payload: float) -> np.ndarray:
    return gravity_coefficients(model,payload)*np.cos(phi)


def balancer_support_torque(model: Model, phi: np.ndarray, payload_setting: float) -> np.ndarray:
    rho=model.balancer.payload_compensation_fraction
    return rho*payload_gravity_coefficients(model,payload_setting)*np.cos(phi)


def inverse_dynamics(model: Model, phi: np.ndarray, dphi: np.ndarray, ddphi: np.ndarray,
                     payload: float, payload_setting: float|None=None) -> np.ndarray:
    if payload_setting is None: payload_setting=payload
    return (mass_matrix(model,phi,payload)@ddphi + coriolis_vector(model,phi,dphi,payload)
            + gravity_vector(model,phi,payload) - balancer_support_torque(model,phi,payload_setting))


def motor_output_limits(model: Model):
    ratios=np.array([model.drive.N1,model.drive.N2]); e=model.drive.efficiency; m=model.motor
    return m.rated_torque*ratios*e, m.peak_torque*ratios*e


def output_to_motor_torque(model: Model, output_tau: np.ndarray) -> np.ndarray:
    return np.asarray(output_tau)/(np.array([model.drive.N1,model.drive.N2])*model.drive.efficiency)


def motor_speed(model: Model, dphi: np.ndarray) -> np.ndarray:
    """Convert absolute-link velocities, shape (...,2), to rotor velocities."""
    v = np.asarray(dphi, dtype=float)
    if v.ndim < 1 or v.shape[-1] != 2:
        raise ValueError("dphi must have shape (...,2)")
    return v * np.array([model.drive.N1, model.drive.N2])


def equivalent_copper_loss(model: Model, motor_tau_rms: np.ndarray) -> np.ndarray:
    return (np.asarray(motor_tau_rms)/model.motor.motor_constant)**2


def electrical_power_series(model: Model, output_tau: np.ndarray, dphi: np.ndarray,
                            ddphi: np.ndarray):
    """First-order electromechanical power with separate rotor inertia and losses.

    `output_tau` is the rigid-body generalized torque INCLUDING rotor inertia.
    Joint/load reaction is calculated by subtracting N^2 Jrot ddphi.  We then
    compute motor torque as: load_torque/N + N Jrot ddphi + loss_torque.
    Mechanical belt loss is non-negative when there is motion.  It acts against
    motion; η applies to transmitted load only, not to inertial energy exchange
    in the motor rotor. This is STILL a simplified dry-friction-like proxy.

    Return order retained for compatibility: motor torque, motor speed, phase
    current, copper loss, rotor mechanical power, inverter-axis bus power,
    total bus power, bus current.  It is not a verified datasheet voltage curve.
    """
    tau = np.asarray(output_tau, dtype=float)
    vel = np.asarray(dphi, dtype=float)
    if tau.ndim == 1: tau = tau.reshape(1,2)
    if vel.ndim == 1: vel = vel.reshape(1,2)
    if vel.shape != tau.shape: raise ValueError("dphi/output_tau shape mismatch")
    acc = np.asarray(ddphi,dtype=float)
    if acc.ndim == 1: acc = acc.reshape(1,2)
    if acc.shape != vel.shape: raise ValueError("ddphi/output_tau shape mismatch")
    N = np.array([model.drive.N1, model.drive.N2])
    rotor_joint = (N**2)*model.motor.rotor_inertia*acc
    transmitted = tau - rotor_joint
    eta = model.drive.efficiency
    active_motion = np.abs(vel) > 1e-8
    motion_sign = np.sign(vel)
    positive_power = (transmitted*vel) >= 0.0
    loss_coeff = np.where(positive_power,1.0/eta-1.0,1.0-eta)
    dissipative_torque = np.where(active_motion, loss_coeff*np.abs(transmitted)*motion_sign,0.0)
    torque_motor = (transmitted+dissipative_torque)/N + N*model.motor.rotor_inertia*acc
    speed_motor = vel*N
    phase_current = torque_motor/model.motor.kt
    copper = (torque_motor/model.motor.motor_constant)**2
    mechanical = torque_motor*speed_motor
    inv_eta=model.power.inverter_efficiency
    bus_axis=np.where(mechanical>=0,mechanical/inv_eta+copper,mechanical*inv_eta+copper)
    total=np.sum(bus_axis,axis=1)
    return torque_motor,speed_motor,phase_current,copper,mechanical,bus_axis,total,total/model.power.bus_nominal_voltage


def rated_bus_estimate(model: Model) -> dict[str,float]:
    omega=model.motor.rated_speed_rpm*2*math.pi/60
    mech=model.motor.rated_torque*omega
    copper=(model.motor.rated_torque/model.motor.motor_constant)**2
    per_axis=mech/model.power.inverter_efficiency+copper
    total=2*per_axis
    return {'per_axis_mechanical_W':mech,'per_axis_copper_W':copper,
            'total_bus_power_W':total,'total_bus_current_A':total/model.power.bus_nominal_voltage}


def minimum_jerk(t: np.ndarray,T: float,q0: float,q1: float):
    u=np.clip(t/T,0,1)
    s=10*u**3-15*u**4+6*u**5
    sd=(30*u**2-60*u**3+30*u**4)/T
    sdd=(60*u-180*u**2+120*u**3)/T**2
    dq=q1-q0
    return q0+dq*s,dq*sd,dq*sdd


def _corotation_tau(model: Model,payload: float,q,dq,ddq):
    tau=np.empty((len(np.atleast_1d(q)),2)); qa=np.atleast_1d(q); dqa=np.atleast_1d(dq); ddqa=np.atleast_1d(ddq)
    for i in range(len(qa)):
        phi=np.array([qa[i],qa[i]]); dphi=np.array([dqa[i],dqa[i]]); ddphi=np.array([ddqa[i],ddqa[i]])
        tau[i]=inverse_dynamics(model,phi,dphi,ddphi,payload)
    return tau


def simulate_corotation(model: Model,payload: float,move_deg: float,T: float,n: int=2001):
    t=np.linspace(0,T,n); q,dq,ddq=minimum_jerk(t,T,0,math.radians(move_deg))
    tau=_corotation_tau(model,payload,q,dq,ddq)
    return t,q,dq,ddq,tau


def simulate_corotation_cycle(model: Model,payload: float,move_deg: float,Tmove: float,dwell: float,dt: float=0.001):
    """One out-dwell-return-dwell cycle, endpoint samples not duplicated."""
    q1=math.radians(move_deg)
    def seg(q0,qf,T):
        n=max(2,int(round(T/dt))+1); t=np.linspace(0,T,n)
        return (t,*minimum_jerk(t,T,q0,qf))
    to,qo,dqo,ddqo=seg(0,q1,Tmove)
    tr,qr,dqr,ddqr=seg(q1,0,Tmove)
    nd=max(1,int(round(dwell/dt)))
    qd1=np.full(nd,q1); qd0=np.zeros(nd); zd=np.zeros(nd)
    q=np.concatenate([qo[:-1],qd1,qr[:-1],qd0])
    dq=np.concatenate([dqo[:-1],zd,dqr[:-1],zd])
    ddq=np.concatenate([ddqo[:-1],zd,ddqr[:-1],zd])
    t=np.arange(len(q))*dt
    tau=_corotation_tau(model,payload,q,dq,ddq)
    dphi=np.column_stack([dq,dq])
    return t,q,dq,ddq,tau,dphi


def cycle_metrics(model: Model,payload: float,move_deg: float,Tmove: float,dwell: float) -> dict[str,np.ndarray|float]:
    t,_,_,ddq,tau,dphi=simulate_corotation_cycle(model,payload,move_deg,Tmove,dwell)
    mtau,omega,iph,copper,mech,paxis,pbus,ibus=electrical_power_series(model,tau,dphi,np.column_stack([ddq,ddq]))
    return {
        'cycle_time_s':float(t[-1]+0.001),
        'cycles_per_min':60.0/float(t[-1]+0.001),
        'output_peak_Nm':np.max(np.abs(tau),axis=0),
        'motor_peak_Nm':np.max(np.abs(mtau),axis=0),
        'motor_rms_Nm':np.sqrt(np.mean(mtau**2,axis=0)),
        'phase_peak_A':np.max(np.abs(iph),axis=0),
        'copper_avg_W':np.mean(copper,axis=0),
        'bus_avg_W':float(np.mean(pbus)),
        'bus_peak_draw_W':float(np.max(pbus)),
        'bus_peak_regen_W':float(min(0.0,np.min(pbus))),
        'bus_peak_draw_A':float(np.max(ibus)),
        'bus_peak_regen_A':float(min(0.0,np.min(ibus))),
    }


def directional_effective_mass(model: Model,phi: np.ndarray,direction: np.ndarray,payload: float) -> float:
    n=np.asarray(direction,dtype=float); norm=np.linalg.norm(n)
    if norm==0: raise ValueError('direction must be nonzero')
    n/=norm; J=jacobian(model,phi); M=mass_matrix(model,phi,payload)
    denom=float(n@(J@np.linalg.inv(M)@J.T)@n)
    return math.inf if denom<=1e-12 else 1/denom


def pitch_radius(teeth:int,pitch:float)->float:
    return teeth*pitch/(2*math.pi)


def effective_tension(torque:float,teeth:int,pitch:float)->float:
    return abs(torque)/pitch_radius(teeth,pitch)


def shaft_reaction_from_slack_fraction(te:float,slack_fraction:float)->float:
    return (1+2*slack_fraction)*te


def belt_reaction_envelope(te:float,low:float,high:float)->tuple[float,float]:
    return shaft_reaction_from_slack_fraction(te,low), shaft_reaction_from_slack_fraction(te,high)


def open_belt_length(center:float,small_teeth:int,large_teeth:int,pitch:float)->float:
    d=small_teeth*pitch/math.pi; D=large_teeth*pitch/math.pi
    return 2*center+math.pi*(D+d)/2+(D-d)**2/(4*center)


def solve_center_distance(length:float,small_teeth:int,large_teeth:int,pitch:float)->float:
    lo,hi=.01,.5
    for _ in range(120):
        mid=(lo+hi)/2
        if open_belt_length(mid,small_teeth,large_teeth,pitch)<length: lo=mid
        else: hi=mid
    return (lo+hi)/2


def small_pulley_wrap_angle(center:float,small_teeth:int,large_teeth:int,pitch:float)->float:
    d=small_teeth*pitch/math.pi; D=large_teeth*pitch/math.pi
    arg=(D-d)/(2*center)
    if abs(arg)>=1: raise ValueError('invalid open-belt geometry')
    return math.pi-2*math.asin(arg)


def teeth_in_mesh(center:float,small_teeth:int,large_teeth:int,pitch:float)->float:
    return small_teeth*small_pulley_wrap_angle(center,small_teeth,large_teeth,pitch)/(2*math.pi)


def balancer_anchor_offsets(model:Model,payload:float)->np.ndarray:
    b=model.balancer; rho=b.payload_compensation_fraction
    Gp=payload_gravity_coefficients(model,payload)*rho
    return np.array([Gp[0]/(b.spring_rate1*b.moving_anchor_radius1),
                     Gp[1]/(b.spring_rate2*b.moving_anchor_radius2)])


def ideal_balancer_force_envelope(model:Model,payload:float)->np.ndarray:
    b=model.balancer; offs=balancer_anchor_offsets(model,payload)
    k=np.array([b.spring_rate1,b.spring_rate2]); a=np.array([b.moving_anchor_radius1,b.moving_anchor_radius2])
    return k*(a+offs)


def bond_nominal_area_mm2(tube_od_mm: float, overlap_mm: float) -> float:
    return math.pi*tube_od_mm*overlap_mm


def bond_nominal_capacity_N(tube_od_mm:float,overlap_mm:float,allowable_mpa:float)->float:
    return bond_nominal_area_mm2(tube_od_mm,overlap_mm)*allowable_mpa


def exact_open_belt_length(center: float, small_teeth: int, large_teeth: int, pitch: float) -> float:
    """External-tangent open belt around pitch circles (no tooth thickness)."""
    rs=pitch_radius(small_teeth,pitch); rl=pitch_radius(large_teeth,pitch)
    diff=rl-rs
    if center <= diff:
        raise ValueError("open-belt external tangent impossible")
    angle=math.asin(diff/center)
    return 2*math.sqrt(center**2-diff**2)+math.pi*(rs+rl)+2*diff*angle


def exact_center_distance(length: float, small_teeth: int, large_teeth: int, pitch: float) -> float:
    """Bisection on the physically valid, external tangent branch."""
    rs=pitch_radius(small_teeth,pitch); rl=pitch_radius(large_teeth,pitch)
    lo=(rl-rs)*(1+1e-9); hi=max(0.2, length)
    if exact_open_belt_length(lo,small_teeth,large_teeth,pitch)>length:
        raise ValueError("belt too short for tangent geometry")
    while exact_open_belt_length(hi,small_teeth,large_teeth,pitch)<length:
        hi*=1.5
    for _ in range(90):
        mid=(hi+lo)/2
        if exact_open_belt_length(mid,small_teeth,large_teeth,pitch)<length:lo=mid
        else:hi=mid
    return (hi+lo)/2


def pitch_circle_clearance(center: float, small_teeth: int, large_teeth: int, pitch: float) -> float:
    return center-pitch_radius(small_teeth,pitch)-pitch_radius(large_teeth,pitch)


def balancer_anchor_min_distance(a: float, b: float) -> float:
    """Conservative min over a full 360-degree range; assumes any alignment."""
    return abs(a-b)


def balancer_gap_over_payload_range(model: Model, maximum_payload: float, n:int=1001) -> np.ndarray:
    """Minimum distance over full continuum of payload settings, not merely endpoints.

    With b(payload) monotonic, minimum is 0 whenever bmax >= a.
    """
    bal=model.balancer
    max_b=balancer_anchor_offsets(model,maximum_payload)
    radii=np.array([bal.moving_anchor_radius1,bal.moving_anchor_radius2])
    return np.maximum(radii-max_b,0.0)


def full_unbalanced_gravity(model: Model, payload: float) -> np.ndarray:
    """Worst absolute-coordinate gravitational torque if balancer stops working."""
    return gravity_coefficients(model,payload)


def power_and_speed_limit(model: Model, motor_torque: np.ndarray, motor_velocity: np.ndarray,
                          bus_power: np.ndarray, bus_voltage: float | None = None) -> bool:
    """Preliminary command software envelope. Hardware independent protection required.

    Enforce mechanical torque/speed, voltage, positive source power CURRENT, and
    regenerative sink power. Voltage/current/source power are distinct constraints.
    """
    t=np.asarray(motor_torque,dtype=float); w=np.asarray(motor_velocity,dtype=float)
    p=np.asarray(bus_power,dtype=float)
    v = model.power.bus_nominal_voltage if bus_voltage is None else float(bus_voltage)
    N=np.array([model.drive.N1,model.drive.N2])
    if not model.limits.minimum_bus_voltage <= v <= model.power.bus_max_voltage:
        return False
    return bool(np.all(np.abs(t)<=model.motor.peak_torque) and
                np.all(np.abs(w)<=N*model.limits.link_absolute_speed_rad_s+1e-8) and
                np.all(p<=model.limits.peak_total_bus_power_W+1e-8) and
                np.all(p/v<=model.power.pulse_current+1e-8) and
                np.all(p >= -model.power.regen_sink_power-1e-8))


def validate_nominal_geometry(model: Model) -> dict:
    b=model.belts; geo=model.geometry
    out={}
    for name,large,L in [
        ('J1_primary',b.j1_large_teeth,b.j1_length),
        ('J2_primary',b.j2_large_teeth,b.j2_length),
    ]:
        C=exact_center_distance(L,b.primary_small_teeth,large,b.pitch)
        clr=pitch_circle_clearance(C,b.primary_small_teeth,large,b.pitch)
        mesh=teeth_in_mesh(C,b.primary_small_teeth,large,b.pitch)
        if clr<geo.primary_pitch_circle_clearance_min:
            raise ValueError(f"{name}: sprocket interference/insufficient margin: {clr:.5f}m")
        if mesh<b.minimum_teeth_in_mesh:
            raise ValueError(f"{name}: insufficient tooth mesh {mesh:.2f}")
        out[name]={'center_m':C,'pitch_circle_clearance_m':clr,'teeth_in_mesh':mesh}
    remote=exact_open_belt_length(b.remote_center,b.remote_teeth,b.remote_teeth,b.pitch)
    if abs(remote-b.remote_length)>1e-8:
        raise ValueError('J2 remote length mismatch')
    bmax=balancer_anchor_offsets(model,5.0)
    gap=balancer_gap_over_payload_range(model,5.0)
    if np.any(gap < geo.virtual_anchor_min_gap):
        raise ValueError(f'virtual spring anchor collision/clearance {gap}')
    if np.any(bmax>model.balancer.carriage_max):
        raise ValueError('balancer carriage travel exceeded')
    out['balancer']={'max_b_m':bmax.tolist(),'min_full_load_range_gap_m':gap.tolist()}
    radial_proxy=pitch_radius(b.remote_teeth,b.pitch)-geo.remote_belt_radial_thickness-(geo.upper_spar_center_offset+geo.upper_spar_radius)
    if radial_proxy<geo.link_belt_separation_min:
        raise ValueError(f'remote belt/spar projected interference: {radial_proxy:.5f}m')
    out['remote_spar']={'two_dimensional_clearance_proxy_m':radial_proxy}
    return out
