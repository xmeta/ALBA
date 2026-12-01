import unittest
from itertools import product
from envelope import ROOT
from transmission_evidence_ledger import read_json

class EqualTaskTests(unittest.TestCase):
    def test_report(self):
        r=read_json(ROOT/'results/cad_focus_equal_task.json')
        self.assertEqual((r['case_count'],r['condition_count']),(16,3072))
        self.assertEqual(r['actual_qualified_ids'],[])
        for c in r['cases']:
            self.assertEqual(len(c['cases']),192)
            self.assertEqual(c['partial_purchase_JPY'],6106 if c['bearing']=='61804-2RS1' else 6256)
            self.assertIsNone(c['full_machine_cost_JPY'])
            lo=max(x['bounds']['common_interval_N'][0] for x in c['cases']);hi=min(x['bounds']['common_interval_N'][1] for x in c['cases'])
            self.assertEqual(c['fixed_common_interval_N'],[lo,hi])
            P=c['illustrative_shared_midpoint_N']
            if P is not None:
                self.assertTrue(lo<P<hi)
                s,root,ro=(10.,22.,8.5) if c['bearing']=='61903-2RS1' else (12.,24.,10.)
                for x in c['cases']:
                    F=x['bounds']['combined_force_bound_N']
                    self.assertAlmostEqual(x['conditional_support']['right_radial_triangle_bound_N'],P+(31+s)*F/(2*s))
                    self.assertAlmostEqual(x['conditional_support']['root_bending_triangle_bound_Nm'],(2*P*root+(31+root)*F)/1000)
            self.assertEqual(c['all_stop_model_inequalities_met'],all(x['bounds']['sufficient_model_inequalities_met'] for x in c['cases']))
            self.assertFalse(c['all_normal_rms_reference_met'])
            self.assertFalse(c['actual_qualified'])

if __name__=='__main__':unittest.main()
