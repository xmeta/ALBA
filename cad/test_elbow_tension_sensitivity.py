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

    def test_finite_and_boundary(self):
        for args in ((True,.05,100.),(10.,True,100.),(10.,.05,True),(1e308,.05,1e308),(0.,.05,1e308)):
            with self.assertRaises(ValueError):tension_state(*args)
        with self.assertRaises(ValueError):scenario(1e308,.05,100.,1e308,2000.)
        with self.assertRaises(ValueError):scenario(10.,.05,100.,True,2000.)
        self.assertFalse(tension_state(10.,.05,math.nextafter(100.,0.))['low_span_N']>0)
        self.assertTrue(tension_state(10.,.05,math.nextafter(100.,math.inf))['low_span_N']>0)

    def test_summary_oracles(self):
        s=self.r['summary']
        self.assertEqual(s['counts'],dict(infeasible=288,below_reference=288,equal_reference=144,above_reference=144))
        self.assertEqual({(x['payload_kg'],x['additive_abs_Nm']) for x in s['groups']},{(p,e) for p in (3.,5.) for e in (0.,10.,20.)})
        for g in s['groups']:
            p,e=g['payload_kg'],g['additive_abs_Nm']
            B={3.:13.8474379605,5.:17.4706576548}[p]
            boundary=(B+e)*math.pi/.220
            self.assertAlmostEqual(g['worst_strict_lower_boundary_N'],boundary,places=6)
            self.assertEqual({x['common_mode_N'] for x in g['by_common_mode']},{150.,250.,400.,600.,1000.,1100.})
            for x in g['by_common_mode']:
                P=x['common_mode_N']
                self.assertAlmostEqual(x['min_hypothetical_low_span_N'],P-boundary,places=6)
                self.assertAlmostEqual(x['max_hypothetical_high_span_N'],P+boundary,places=6)
                k='infeasible' if P<boundary else 'below_reference' if P<1000 else 'equal_reference' if P==1000 else 'above_reference'
                self.assertEqual(x['counts'],{j:24 if j==k else 0 for j in s['counts']})
                margin=None if k=='infeasible' else 2000-2*P
                self.assertEqual(x['min_reference_margin_among_taut_N'],margin)
                self.assertEqual(x['max_reference_margin_among_taut_N'],margin)
        self.assertIsNone(self.r['manufacturer_minimum_working_slack_N'])
        self.assertIsNone(self.r['manufacturer_maximum_working_span_N'])

if __name__=='__main__':unittest.main()
