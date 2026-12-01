import math
import unittest
from dataclasses import replace
import numpy as np
from envelope import ROOT, load_model
from elbow_stack import Stack, validate_stack, annular_mass, remote_torque_corotation, report
from refine_layout import CANDIDATES, elbow_load_screen
from alba2_model import gravity_coefficients, inverse_dynamics

class StackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.m=load_model(ROOT/'config/nominal.toml')
    def test_stack_dimensions(self):
        g=validate_stack(self.m,Stack())
        self.assertEqual(g['bearing_outer_axial_limits_mm'],[-19.5,19.5])
        self.assertEqual(g['hub_wall_mm'],3)
        self.assertEqual(g['hub_to_root_face_gap_mm'],7)
        self.assertAlmostEqual(g['insert_radial_bondline_mm'],.2)
    def test_invalid_stack(self):
        for s in [replace(Stack(),shaft_id_mm=20),replace(Stack(),bearing_spacing_mm=40),replace(Stack(),hub_radius_mm=20),replace(Stack(),shaft_root_z_mm=-20),replace(Stack(),insert_overlap_mm=39),replace(Stack(),bearing_C0_N=5000)]:
            with self.assertRaises(ValueError): validate_stack(self.m,s)
    def test_full_remote_torque_not_residual(self):
        m=self.m
        for p in (0.,3.,5.):
            full=remote_torque_corotation(m,p,0.,0.)
            self.assertAlmostEqual(full,gravity_coefficients(m,p)[1])
            active=inverse_dynamics(m,np.zeros(2),np.zeros(2),np.zeros(2),p)[1]
            self.assertAlmostEqual(full-active,.95*p*9.81*.20)
        self.assertAlmostEqual(remote_torque_corotation(m,5,0,0),10.33974)
        # At vertical zero gravity, distal angular acceleration contributes
        # own inertia + transport term; independently specified nominal numbers.
        self.assertAlmostEqual(remote_torque_corotation(m,5,math.pi/2,2),2*(.00008+.24*.1**2+5.15*.2**2+.24*.24*.1+5.15*.24*.2))
    def test_load_reaction_and_shaft_oracle(self):
        r=report(self.m); rows=elbow_load_screen(self.m,CANDIDATES['reduced_chord_and_offset'])
        for v,ref in zip(r['loads'],[rows[1],rows[4]]):
            f=v['sampled_distal_resultant_N']; M=2000*.028+f*.058
            self.assertAlmostEqual(v['root_bending_moment_screen_Nm'],M)
            self.assertAlmostEqual(v['unnotched_root_bending_stress_screen_MPa'],32*M*.020/(math.pi*(.020**4-.012**4))/1e6)
            np.testing.assert_allclose(v['independent_belt_proof_plus_sampled_radial_reactions_N'],ref['independent_proof_plus_sampled_bound_N'])
    def test_mass_units_and_budget(self):
        self.assertAlmostEqual(annular_mass(10,0,100,1000),math.pi*.01**2*.1*1000)
        r=report(self.m)['mass'];self.assertAlmostEqual(r['subtotal_kg'],sum(r['component_proxy_kg'].values()))
        self.assertAlmostEqual(r['previous_combined_elbow_allocation_kg'],.165)
        self.assertGreater(r['subtotal_kg'],r['available_combined_elbow_budget_kg'])
        self.assertAlmostEqual(r['substitution_sensitivity_kg']+r['remaining_mass_budget_kg'],self.m.arm.moving_arm_mass_target)

if __name__=='__main__': unittest.main()
