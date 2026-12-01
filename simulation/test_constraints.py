"""Constraint tests: failure cases must be rejected, not just nominal pass."""
from __future__ import annotations
import math
import unittest
from dataclasses import replace
from pathlib import Path
import numpy as np
from alba2_model import (
 load_model, validate_nominal_geometry, pitch_radius, exact_center_distance,
 pitch_circle_clearance, teeth_in_mesh, balancer_gap_over_payload_range,
 balancer_anchor_offsets, motor_speed, electrical_power_series,
 motor_output_limits, inverse_dynamics, mass_matrix, gravity_coefficients,
 power_and_speed_limit, full_unbalanced_gravity,
)

MODEL=load_model(Path(__file__).resolve().parents[1]/'config'/'nominal.toml')

class ConstraintTests(unittest.TestCase):
    def test_nominal_geometry_passes(self):
        self.assertIn('balancer',validate_nominal_geometry(MODEL))

    def test_intersecting_primary_sprockets_fail(self):
        wrong=replace(MODEL,belts=replace(MODEL.belts,j2_length=.425))
        with self.assertRaises(ValueError):validate_nominal_geometry(wrong)

    def test_infeasible_weak_spring_full_payload_range_fails(self):
        weak=replace(MODEL,balancer=replace(MODEL.balancer,spring_rate1=3000.,spring_rate2=3000.))
        self.assertTrue(any(balancer_gap_over_payload_range(weak,5)<.020))
        with self.assertRaises(ValueError):validate_nominal_geometry(weak)

    def test_geometry_margin_not_merely_no_pitch_overlap(self):
        gg=validate_nominal_geometry(MODEL)
        for name in ['J1_primary','J2_primary']:
            self.assertGreater(gg[name]['pitch_circle_clearance_m'],MODEL.geometry.primary_pitch_circle_clearance_min)

    def test_remote_belt_spar_projection_rejects_clearance(self):
        tight=replace(MODEL,geometry=replace(MODEL.geometry,upper_spar_center_offset=.024))
        with self.assertRaises(ValueError):validate_nominal_geometry(tight)

    def test_spring_proof_margin(self):
        from alba2_model import ideal_balancer_force_envelope
        f=ideal_balancer_force_envelope(MODEL,5)
        self.assertTrue(np.all(f*1.5<=MODEL.balancer.spring_pack_proof_force))

    def test_motor_speed_shapes(self):
        np.testing.assert_allclose(motor_speed(MODEL,np.array([1.,2.])),np.array([3.,5.]))
        np.testing.assert_allclose(motor_speed(MODEL,np.array([[1.,2.],[-1.,.5]])),np.array([[3.,5.],[-3.,1.25]]))
        with self.assertRaises(ValueError):motor_speed(MODEL,np.array([1.,2.,3.]))

    def test_transmission_energy_dissipation_nonnegative(self):
        N=np.array([MODEL.drive.N1,MODEL.drive.N2]);J=MODEL.motor.rotor_inertia
        rng=np.random.default_rng(1234)
        torq=rng.uniform(-8,8,(128,2));v=rng.uniform(-3,3,(128,2));a=rng.uniform(-12,12,(128,2))
        tm,om,*_=electrical_power_series(MODEL,torq,v,a)
        mechanical_motor=np.sum(tm*om,axis=1)
        ideal_power=np.sum(torq*v,axis=1)
        self.assertTrue(np.all(mechanical_motor-ideal_power>=-1e-9))

    def test_rotor_acceleration_power_model_separated(self):
        N=np.array([MODEL.drive.N1,MODEL.drive.N2]); J=MODEL.motor.rotor_inertia
        a=np.array([[4.0,3.0]])
        total_tau=(N**2)*J*a
        # With zero link load, motor provides rotor inertia only, not divided by efficiency
        mt,*_=electrical_power_series(MODEL,total_tau,np.array([[0.,0.]]),a)
        np.testing.assert_allclose(mt,N*J*a,rtol=1e-10)

    def test_total_bus_power_cap_blocks_high_power_command(self):
        # Theoretical high torque/high speed request, even if motor voltage could limit it
        torq=np.array([12.,12.]); speed=np.array([15.,15.]); p=np.array([3200.])
        self.assertFalse(power_and_speed_limit(MODEL,torq,speed,p))

    def test_power_limit_derates_on_low_bus_voltage(self):
        torque=np.array([4.,4.]);speed=np.array([3.,3.]);p=np.array([2500.])
        self.assertTrue(power_and_speed_limit(MODEL,torque,speed,p,bus_voltage=48.0))
        self.assertFalse(power_and_speed_limit(MODEL,torque,speed,p,bus_voltage=40.0))

    def test_regen_sink_limit(self):
        self.assertFalse(power_and_speed_limit(MODEL,np.array([4.,4.]),np.array([3.,3.]),np.array([-1800.])))

    def test_speed_limit_blocks_unbounded_command(self):
        omega=(MODEL.limits.link_absolute_speed_rad_s+2)*np.array([MODEL.drive.N1,MODEL.drive.N2])
        self.assertFalse(power_and_speed_limit(MODEL,np.array([2.,2.]),omega,np.array([200.])))

    def test_brakes_cover_full_unbalanced_static_gravity(self):
        g=full_unbalanced_gravity(MODEL,5.0)
        br=np.array([MODEL.holding_brakes.phi1_static_rated_Nm,MODEL.holding_brakes.phi2_static_rated_Nm])
        self.assertTrue(np.all(br>1.5*g))

    def test_torque_velocity_power_identification(self):
        self.assertGreater(MODEL.power.pulse_power,0)
        self.assertLess(MODEL.power.bus_max_voltage,MODEL.power.controller_max_voltage)

if __name__=='__main__':unittest.main()
