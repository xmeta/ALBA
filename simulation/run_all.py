from pathlib import Path
import csv
import math
import numpy as np
from alba2_model import *

ROOT=Path(__file__).resolve().parents[1]
M=load_model(ROOT/'config'/'nominal.toml')
R=ROOT/'results'; R.mkdir(exist_ok=True)

def bench(payload,T):
    _,_,dq,ddq,tau=simulate_corotation(M,payload,60.0,T)
    dphi=np.column_stack((dq,dq))
    peak=np.max(np.abs(tau),axis=0)
    rms=np.sqrt(np.mean(tau**2,axis=0))
    mtau,omega,iph,copper,mech,paxis,pbus,ibus=electrical_power_series(M,tau,dphi,np.column_stack((ddq,ddq)))
    return {
        'out_peak':peak,'out_rms':rms,
        'motor_peak':np.max(np.abs(mtau),axis=0),
        'motor_rms':np.sqrt(np.mean(mtau**2,axis=0)),
        'phase_peak':np.max(np.abs(iph),axis=0),
        'cu_avg':np.mean(copper,axis=0),
        'bus_peak_W':float(np.max(pbus)), 'bus_regen_W':float(min(0.0,np.min(pbus))),
        'bus_peak_A':float(np.max(ibus)), 'bus_regen_A':float(min(0.0,np.min(ibus)))
    }

cont,peaklim=motor_output_limits(M)
b3=bench(3.0,.50); b5=bench(5.0,.65)
b=M.belts
c1=exact_center_distance(b.j1_length,b.primary_small_teeth,b.j1_large_teeth,b.pitch)
c2=exact_center_distance(b.j2_length,b.primary_small_teeth,b.j2_large_teeth,b.pitch)
mesh1=teeth_in_mesh(c1,b.primary_small_teeth,b.j1_large_teeth,b.pitch)
mesh2=teeth_in_mesh(c2,b.primary_small_teeth,b.j2_large_teeth,b.pitch)
te_primary=effective_tension(M.motor.peak_torque,b.primary_small_teeth,b.pitch)
te_remote=effective_tension(peaklim[1],b.remote_teeth,b.pitch)
re_primary=belt_reaction_envelope(te_primary,b.slack_fraction_low,b.slack_fraction_high)
re_remote=belt_reaction_envelope(te_remote,b.slack_fraction_low,b.slack_fraction_high)
boff5=balancer_anchor_offsets(M,5.0); bf5=ideal_balancer_force_envelope(M,5.0)
rated=rated_bus_estimate(M)
geom=validate_nominal_geometry(M)
hd=cycle_metrics(M,M.duty.hd_payload,M.duty.hd_move_deg,M.duty.hd_move_time,M.duty.hd_dwell_time)
md=cycle_metrics(M,M.duty.medium_payload,M.duty.medium_move_deg,M.duty.medium_move_time,M.duty.medium_dwell_time)
bond_cap=bond_nominal_capacity_N(20.0,M.bond.bond_overlap_mm,M.bond.provisional_average_shear_allowable_mpa)

summary=f"""ALBA-2 nominal numerical summary
================================
Optimization axis
  high-dynamic payload / moving-arm-mass target: {M.targets.hd_payload_to_moving_mass:.2f}
  medium payload / moving-arm-mass target:        {M.targets.medium_payload_to_moving_mass:.2f}

Motor output rated torque [Nm]: J1={cont[0]:.3f}, J2={cont[1]:.3f}
Motor output peak torque  [Nm]: J1={peaklim[0]:.3f}, J2={peaklim[1]:.3f}

3 kg + {M.arm.tool_mass:.2f} kg tool, 60 deg / 0.50 s
  output peak [Nm]: {b3['out_peak'][0]:.3f}, {b3['out_peak'][1]:.3f}
  motor peak  [Nm]: {b3['motor_peak'][0]:.3f}, {b3['motor_peak'][1]:.3f}
  motor RMS   [Nm]: {b3['motor_rms'][0]:.3f}, {b3['motor_rms'][1]:.3f}
  phase-current peak [A]: {b3['phase_peak'][0]:.2f}, {b3['phase_peak'][1]:.2f}
  estimated DC-bus peak draw: {b3['bus_peak_W']:.1f} W / {b3['bus_peak_A']:.2f} A @ {M.power.bus_nominal_voltage:.0f} V
  estimated DC-bus peak regen: {b3['bus_regen_W']:.1f} W / {b3['bus_regen_A']:.2f} A

5 kg + {M.arm.tool_mass:.2f} kg tool, 60 deg / 0.65 s
  output peak [Nm]: {b5['out_peak'][0]:.3f}, {b5['out_peak'][1]:.3f}
  motor peak  [Nm]: {b5['motor_peak'][0]:.3f}, {b5['motor_peak'][1]:.3f}
  motor RMS   [Nm]: {b5['motor_rms'][0]:.3f}, {b5['motor_rms'][1]:.3f}
  phase-current peak [A]: {b5['phase_peak'][0]:.2f}, {b5['phase_peak'][1]:.2f}
  estimated DC-bus peak draw: {b5['bus_peak_W']:.1f} W / {b5['bus_peak_A']:.2f} A

Power-system envelope
  two motors at simultaneous rated torque & rated speed, first-order estimate:
    bus power: {rated['total_bus_power_W']:.1f} W
    bus current @ {M.power.bus_nominal_voltage:.0f} V: {rated['total_bus_current_A']:.1f} A
  required bus continuous: >= {M.power.continuous_power:.0f} W / {M.power.continuous_current:.0f} A
  required short pulse:    >= {M.power.pulse_power:.0f} W / {M.power.pulse_current:.0f} A
  NOTE: motor phase current is not DC-bus current. Total power cap is enforced in the commanded torque-speed envelope.

Primary belt geometry / peak load envelope
  small sprocket: {b.primary_small_teeth}T
  J1: {b.primary_small_teeth}T:{b.j1_large_teeth}T, belt 5MGT-{b.j1_length*1000:.0f}-{b.primary_width*1000:.0f}
    center distance [mm]: {c1*1000:.2f}
    small-sprocket teeth in mesh: {mesh1:.2f}
    pitch-circle clearance [mm]: {1000*geom['J1_primary']['pitch_circle_clearance_m']:.2f}
  J2 primary: {b.primary_small_teeth}T:{b.j2_large_teeth}T, belt 5MGT-{b.j2_length*1000:.0f}-{b.primary_width*1000:.0f}
    center distance [mm]: {c2*1000:.2f}
    small-sprocket teeth in mesh: {mesh2:.2f}
    pitch-circle clearance [mm]: {1000*geom['J2_primary']['pitch_circle_clearance_m']:.2f}
  primary Te at 12 Nm motor [N]: {te_primary:.1f}
  primary shaft-reaction sensitivity [N]: {re_primary[0]:.1f}-{re_primary[1]:.1f}
  exact tooth/root capacity release status: OPEN -- manufacturer sizing required.

J2 remote belt
  44T:44T, 700-5MGT-25, C={b.remote_center*1000:.0f} mm
  Te at {peaklim[1]:.1f} Nm [N]: {te_remote:.1f}
  shaft-reaction sensitivity [N]: {re_remote[0]:.1f}-{re_remote[1]:.1f}
  NOTE: force envelopes are not installation-tension prescriptions.

Balancer at 5 kg payload
  virtual anchor b [mm]: J1={boff5[0]*1000:.2f}, J2={boff5[1]*1000:.2f}
  ideal maximum spring force [N]: J1={bf5[0]:.1f}, J2={bf5[1]:.1f}
  conservative full-payload-range anchor minimum gap [mm]: J1={1000*geom['balancer']['min_full_load_range_gap_m'][0]:.2f}, J2={1000*geom['balancer']['min_full_load_range_gap_m'][1]:.2f}
  base load-side brakes [Nm]: J1={M.holding_brakes.phi1_static_rated_Nm:.1f}, J2={M.holding_brakes.phi2_static_rated_Nm:.1f}; unbalanced gravity [Nm]: {full_unbalanced_gravity(M,5.0).round(3)}

Cyclic thermal qualification targets (model only; bench thermal saturation is authority)
  HD: {hd['cycles_per_min']:.1f} cycles/min; motor RMS {hd['motor_rms_Nm'][0]:.3f}/{hd['motor_rms_Nm'][1]:.3f} Nm; avg Cu {hd['copper_avg_W'][0]:.2f}/{hd['copper_avg_W'][1]:.2f} W
  Medium: {md['cycles_per_min']:.1f} cycles/min; motor RMS {md['motor_rms_Nm'][0]:.3f}/{md['motor_rms_Nm'][1]:.3f} Nm; avg Cu {md['copper_avg_W'][0]:.2f}/{md['copper_avg_W'][1]:.2f} W

CFRP/Al bond initial-sizing reference
  20 mm OD x {M.bond.bond_overlap_mm:.0f} mm overlap, provisional {M.bond.provisional_average_shear_allowable_mpa:.1f} MPa average shear:
  nominal average-shear capacity per tube = {bond_cap/1000:.1f} kN
  NOTE: coupon qualification and peel/free-edge FEA govern; this is not an adhesive guarantee.
"""
(R/'summary.txt').write_text(summary,encoding='utf-8'); print(summary)

with open(R/'belt_load_envelope.csv','w',newline='',encoding='utf-8') as f:
    w=csv.writer(f); w.writerow(['drive','effective_tension_N','reaction_low_N','reaction_high_N','proof_case_N','teeth_in_mesh','capacity_release'])
    w.writerow(['J1_primary',te_primary,*re_primary,b.primary_proof_reaction,mesh1,'OPEN_manufacturer_sizing'])
    w.writerow(['J2_primary',te_primary,*re_primary,b.primary_proof_reaction,mesh2,'OPEN_manufacturer_sizing'])
    w.writerow(['J2_remote',te_remote,*re_remote,b.remote_proof_reaction,'n/a','OPEN_manufacturer_sizing'])

with open(R/'balancer_geometry.csv','w',newline='',encoding='utf-8') as f:
    w=csv.writer(f); w.writerow(['payload_kg','b1_mm','b2_mm','max_force1_N','max_force2_N'])
    for p in np.linspace(0,5,11):
        bo=balancer_anchor_offsets(M,float(p)); fo=ideal_balancer_force_envelope(M,float(p))
        w.writerow([p,bo[0]*1000,bo[1]*1000,fo[0],fo[1]])

with open(R/'effective_mass_samples.csv','w',newline='',encoding='utf-8') as f:
    w=csv.writer(f); w.writerow(['phi1_deg','phi2_deg','direction','effective_mass_kg'])
    for p1 in (-60,-30,0,30,60):
        for p2 in (-60,-30,30,60):
            phi=np.radians([p1,p2])
            for label,d in [('x',[1,0]),('z',[0,1])]:
                w.writerow([p1,p2,label,directional_effective_mass(M,phi,np.array(d),3.0)])

with open(R/'duty_cycle_metrics.csv','w',newline='',encoding='utf-8') as f:
    w=csv.writer(f); w.writerow(['duty','payload_kg','cycles_per_min','cycle_time_s','motor1_rms_Nm','motor2_rms_Nm','phase1_peak_A','phase2_peak_A','cu1_avg_W','cu2_avg_W','bus_avg_W','bus_peak_draw_W','bus_peak_draw_A','bus_peak_regen_W'])
    for name,p,m in [('HD',M.duty.hd_payload,hd),('MEDIUM',M.duty.medium_payload,md)]:
        w.writerow([name,p,m['cycles_per_min'],m['cycle_time_s'],*m['motor_rms_Nm'],*m['phase_peak_A'],*m['copper_avg_W'],m['bus_avg_W'],m['bus_peak_draw_W'],m['bus_peak_draw_A'],m['bus_peak_regen_W']])

with open(R/'power_budget.csv','w',newline='',encoding='utf-8') as f:
    w=csv.writer(f); w.writerow(['case','bus_power_W','bus_current_A','note'])
    w.writerow(['3kg_0.50s_peak_draw',b3['bus_peak_W'],b3['bus_peak_A'],'first-order dynamic estimate'])
    w.writerow(['5kg_0.65s_peak_draw',b5['bus_peak_W'],b5['bus_peak_A'],'first-order dynamic estimate'])
    w.writerow(['two_axis_simultaneous_rated',rated['total_bus_power_W'],rated['total_bus_current_A'],'rated torque and rated speed both axes'])
    w.writerow(['required_continuous',M.power.continuous_power,M.power.continuous_current,'power-system requirement'])
    w.writerow(['required_short_pulse',M.power.pulse_power,M.power.pulse_current,'power-system requirement'])

release="""ALBA-2 hardware release gates\n=============================\n\nOPEN  Primary 5MGT tooth/root capacity: documented Gates sizing or Gates engineering approval required at actual rpm/torque/duty/service factor.\nOPEN  J2 remote 5MGT capacity and installed tension: manufacturer sizing + sonic tension record + proof test required.\nOPEN  CFRP-7075 bonded joint: production-process coupons and conditioned coupons must pass acceptance values.\nOPEN  Motor cartridge: rotor/stator concentricity, radial proof load, bearing temperature and thermal saturation test.\nOPEN  Flexible transmission: measured K_theta >= 5 kNm/rad and first torsional mode > 120 Hz in assembled arm.\nOPEN  Cable harness: full-stroke 1,000,000-cycle flex test, no jacket damage/data errors/insulation failure.\nOPEN  Commutation startup: safe-init fault injection and encoder mismatch tests must prove no uncontrolled torque.\nOPEN  Balancer carriage: loss-of-power while clamp released must result in passive clamp engagement and no hazardous carriage travel.\nOPEN  3D collision analysis: end-block, shoulder 90T / 75T, remote pulleys, CFRP spars and cabling must pass envelope sweep.
OPEN  ZFL mechanical routing: 20 mm geometric anchor separation is verified but finite-radius guide, cable terminations and cable contact remain CAD/bench tests.
OPEN  Joint safety: load-side base brake tests (power-off with intact belts); remote-belt break/arm-drop hazard requires guarding/secondary retention.
OPEN  Dynamic TCP precision: tracking error/settling time must be measured under load, not inferred from stiffness.
OPEN  Electrical torque-speed map and regeneration: peak-bus-power constraint and voltage/current derating to be measured.
OPEN  Cyclic thermal duty: HD 20 cpm and Medium 10 cpm must reach quasi-steady state without thermal derating.\n\nNo OPEN gate may be waived by simulation alone.\n"""
(R/'release_gate_status.txt').write_text(release,encoding='utf-8')
