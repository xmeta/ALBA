import math
import unittest
from elbow_tension_sensitivity import ROOT,report,manifest,tension_state,scenario
from elbow_distal_loads import report as distal_report
from evidence_contract import digest

class TensionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.r=report(ROOT/'results')

    def test_boundary_and_sign(self):
        for torque in (10.,-10.):
            x=tension_state(torque,.05,100.)
            self.assertEqual(x['low_span_N'],0.)
            self.assertIsNone(x['conditional_belt_radial_reaction_N'])
            x=tension_state(torque,.05,100.001)
            self.assertAlmostEqual(x['low_span_N'],.001)
            self.assertAlmostEqual(x['conditional_belt_radial_reaction_N'],200.002)
            self.assertEqual(x['span_a_N']>x['span_b_N'],torque>0)
        self.assertIsNone(tension_state(10.,.05,99.)['conditional_belt_radial_reaction_N'])
        self.assertEqual(tension_state(0.,.05,100.)['conditional_belt_radial_reaction_N'],200.)
        for args in ((1,0,1),(1,.05,-1),(float('nan'),.05,1)):
            with self.assertRaises(ValueError):tension_state(*args)
        x=scenario(10.,.05,1100.,20.,2000.)
        self.assertAlmostEqual(x['reference_proof_minus_belt_only_reaction_N'],-200.)
        self.assertIsNone(x['actual_proof_sufficient'])

    def test_full_population(self):
        self.assertEqual(len(self.r['cases']),48)
        parent=distal_report(ROOT/'results')
        by={(c['parent_case_id'],b['payload_kg'],b['T_s']):b['ideal_distal_box_bound_Nm'] for c in parent['cases'] for b in c['benchmarks']}
        self.assertEqual({(c['parent_case_id'],c['payload_kg'],c['T_s']) for c in self.r['cases']},set(by))
        self.assertEqual(self.r['reference_proof_N'],2000.)
        self.assertAlmostEqual(self.r['pitch_radius_m'],.110/math.pi)
        for c in self.r['cases']:
            bound=by[c['parent_case_id'],c['payload_kg'],c['T_s']]
            self.assertEqual(len(c['scenarios']),18)
            self.assertEqual({(x['assumed_common_mode_N'],x['hypothetical_additive_abs_Nm']) for x in c['scenarios']},
                {(p,e) for p in (150.,250.,400.,600.,1000.,1100.) for e in (0.,10.,20.)})
            for x in c['scenarios']:
                p,e=x['assumed_common_mode_N'],x['hypothetical_additive_abs_Nm']
                d=(bound+e)*math.pi/.110;lo=p-d/2;hi=p+d/2
                self.assertAlmostEqual(x['tension_difference_bound_N'],d)
                self.assertAlmostEqual(x['common_mode_strict_lower_boundary_N'],d/2)
                self.assertAlmostEqual(x['low_span_margin_N'],lo)
                self.assertEqual(x['conditional_positive_tension_over_box'],lo>0)
                for side,a,b in (('positive_endpoint',hi,lo),('negative_endpoint',lo,hi)):
                    y=x[side]
                    self.assertAlmostEqual(y['span_a_N'],a)
                    self.assertAlmostEqual(y['span_b_N'],b)
                if lo>0:
                    self.assertAlmostEqual(x['conditional_belt_reaction_N'],2*p)
                    self.assertAlmostEqual(x['reference_proof_minus_belt_only_reaction_N'],2000-2*p)
                else:
                    self.assertIsNone(x['conditional_belt_reaction_N'])
                    self.assertIsNone(x['reference_proof_minus_belt_only_reaction_N'])
                self.assertIsNone(x['actual_proof_sufficient'])
                self.assertEqual(x['physical_gates'],'OPEN')
        self.assertIsNone(self.r['actual_installed_tension_N'])
        self.assertIsNone(self.r['actual_transmitted_torque_bound_Nm'])
        self.assertFalse(self.r['command_guard_approved'])
        self.assertEqual(manifest(self.r)['canonical_report_sha256'],digest(self.r))

if __name__=='__main__':unittest.main()
