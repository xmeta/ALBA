import unittest
import copy
import math
from focus_equal_task import price_inputs
from itertools import product
from envelope import ROOT
from transmission_evidence_ledger import read_json

class EqualTaskTests(unittest.TestCase):
    def test_prices(self):
        prices=read_json(ROOT/'bom/price_observations.json');proc=read_json(ROOT/'bom/focus_procurement_observations.json')
        price_inputs(prices,proc)
        for field,value in [('package_qty',0),('package_qty',True),('package_price_JPY',-1)]:
            bad=copy.deepcopy(prices);bad['observations'][0][field]=value
            with self.assertRaises(ValueError):price_inputs(bad,proc)
        bad=copy.deepcopy(prices);bad['observations'].append(bad['observations'][0])
        with self.assertRaises(ValueError):price_inputs(bad,proc)
        bad=copy.deepcopy(proc);bad['tube']['id_mm']=15
        with self.assertRaises(ValueError):price_inputs(prices,bad)

    def test_report(self):
        r=read_json(ROOT/'results/cad_focus_equal_task.json')
        self.assertEqual((r['case_count'],r['condition_count']),(16,3072))
        self.assertEqual(r['actual_qualified_ids'],[])
        self.assertEqual(len(r['partial_model_front_ids']),8)
        metrics=('allocated_arm_mass_kg','partial_purchase_JPY','max_unnotched_root_MPa','max_plug_normal_MPa','max_average_bond_shear_MPa')
        eligible=[x for x in r['cases'] if not x['model_gate_exclusion_reasons']]
        for c in eligible:
            ids={x['case_id'] for x in eligible if all(x[k]<=c[k] for k in metrics) and any(x[k]<c[k] for k in metrics)}
            self.assertEqual(set(c['partial_dominators']),ids)
        self.assertEqual(set(r['partial_model_front_ids']),{x['case_id'] for x in eligible if not x['partial_dominators']})
        self.assertEqual(len({c['case_id'] for c in r['cases']}),16)
        for c in r['cases']:
            rays={(a,b) for a,b in product((-1.,-.5,0.,.5,1.),repeat=2) if max(abs(a),abs(b))==1}
            self.assertEqual({(x['payload_kg'],x['duration_s'],x['setting_kg'],tuple(x['pose_deg']),tuple(x['ray'])) for x in c['cases']},set((p,T,s,q,r) for (p,T),s,q,r in product(((3.,.2),(5.,.3)),(0.,3.,5.),((0.,0.),(30.,-30.)),rays)))
            self.assertTrue(c['all_stop_model_inequalities_met']);self.assertTrue(c['matched_normal_rms_reference_met']);self.assertTrue(c['all_normal_peak_reference_met']);self.assertEqual(c['model_gate_exclusion_reasons'],[])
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
            self.assertEqual(c['max_unnotched_root_MPa'],max(x['conditional_support']['unnotched_root_bending_triangle_bound_MPa'] for x in c['cases']))
            self.assertEqual(c['max_average_bond_shear_MPa'],max(x['conditional_insert']['conditional_uniform_axial_bond_shear_MPa'] for x in c['cases']))
            self.assertEqual(c['max_plug_normal_MPa'],max(x['conditional_insert']['conditional_plug_axial_normal_stress_MPa'] for x in c['cases']))
            self.assertEqual(c['case_id'] in r['partial_model_front_ids'],not c['partial_dominators'])

if __name__=='__main__':unittest.main()
