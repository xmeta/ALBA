from pathlib import Path
import math
import numpy as np
from alba2_model import *

ROOT=Path(__file__).resolve().parents[1]
M=load_model(ROOT/'config'/'nominal.toml')

def test_mass_matrix_positive_definite():
    for p1 in np.linspace(-2,2,9):
        for p2 in np.linspace(-2,2,9):
            ev=np.linalg.eigvalsh(mass_matrix(M,np.array([p1,p2]),5.0))
            assert np.all(ev>0), (p1,p2,ev)

def test_remote_belt_geometry_exact_nominal():
    L=open_belt_length(M.belts.remote_center,M.belts.remote_teeth,M.belts.remote_teeth,M.belts.pitch)
    assert abs(L-M.belts.remote_length)<1e-9, (L,M.belts.remote_length)

def test_balancer_zero_payload_zero_offset():
    assert np.allclose(balancer_anchor_offsets(M,0.0),0.0)

def test_balancer_five_kg_within_carriage():
    assert np.max(balancer_anchor_offsets(M,5.0)) <= M.balancer.carriage_max

def test_benchmark_peak_below_motor_rated():
    for payload,T in [(3.0,.50),(5.0,.65)]:
        _,_,_,_,tau=simulate_corotation(M,payload,60,T)
        mt=output_to_motor_torque(M,tau)
        assert np.max(np.abs(mt)) < M.motor.rated_torque

def test_primary_mesh_target():
    b=M.belts
    c1=solve_center_distance(b.j1_length,b.primary_small_teeth,b.j1_large_teeth,b.pitch)
    c2=solve_center_distance(b.j2_length,b.primary_small_teeth,b.j2_large_teeth,b.pitch)
    assert teeth_in_mesh(c1,b.primary_small_teeth,b.j1_large_teeth,b.pitch) >= b.minimum_teeth_in_mesh
    assert teeth_in_mesh(c2,b.primary_small_teeth,b.j2_large_teeth,b.pitch) >= b.minimum_teeth_in_mesh

def test_rated_bus_within_continuous_requirement():
    r=rated_bus_estimate(M)
    assert r['total_bus_power_W'] <= M.power.continuous_power
    assert r['total_bus_current_A'] <= M.power.continuous_current

def test_duty_cycle_cadence():
    hd=cycle_metrics(M,M.duty.hd_payload,M.duty.hd_move_deg,M.duty.hd_move_time,M.duty.hd_dwell_time)
    md=cycle_metrics(M,M.duty.medium_payload,M.duty.medium_move_deg,M.duty.medium_move_time,M.duty.medium_dwell_time)
    assert abs(hd['cycles_per_min']-M.duty.hd_cycles_per_min)<0.05
    assert abs(md['cycles_per_min']-M.duty.medium_cycles_per_min)<0.05

def test_belt_lengths_are_integer_pitch():
    b=M.belts
    for L in (b.j1_length,b.j2_length,b.remote_length):
        teeth=L/b.pitch
        assert abs(teeth-round(teeth)) < 1e-9

def test_bus_current_not_phase_current():
    _,_,dq,ddq,tau=simulate_corotation(M,3.0,60,.5)
    dphi=np.column_stack((dq,dq))
    _,_,iph,_,_,_,_,ibus=electrical_power_series(M,tau,dphi,np.column_stack((ddq,ddq)))
    # Intended regression: DC-bus current must be computed from power, never sum phase currents.
    assert np.max(np.abs(ibus)) < np.max(np.sum(np.abs(iph),axis=1))

if __name__ == '__main__':
    tests=[v for k,v in globals().items() if k.startswith('test_') and callable(v)]
    for fn in tests:
        fn(); print('PASS',fn.__name__)
    print(f'{len(tests)} tests passed')

# Additional geometric and energy-regression tests are assembled into a separate
# unittest module for deterministic test discovery (run using unittest discover).
