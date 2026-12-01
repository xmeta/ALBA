import math
import unittest
from envelope import ROOT, load_model
from elbow_stack import report as base_report
from lightweight_elbow import BEARINGS, BASE_BEARING, evaluate, report

class TradeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.m=load_model(ROOT/'config/nominal.toml');cls.base=base_report(cls.m)
    def test_catalogue_identity(self):
        self.assertEqual((BASE_BEARING.C_N,BASE_BEARING.catalog_mass_kg),(5530,.0364))
        self.assertEqual([b.C0_N for b in BEARINGS],[2320,2550,1270])
        self.assertTrue(all(b.allocated_mass_kg>=b.catalog_mass_kg for b in BEARINGS))
    def test_independent_section_and_reaction(self):
        r=evaluate(self.m,BEARINGS[0],24,14)
        f=max(x['sampled_distal_resultant_N'] for x in self.base['loads'])
        self.assertAlmostEqual(r['radial_reactions_N'][1],1000+f*42/24)
        M=(2000*abs(r['root_z_mm'])+f*(30-r['root_z_mm']))/1000
        self.assertAlmostEqual(r['unnotched_stress_MPa'],32*M*.020/(math.pi*(.020**4-.014**4))/1e6)
    def test_hollowing_tradeoff(self):
        a=evaluate(self.m,BEARINGS[0],24,12);b=evaluate(self.m,BEARINGS[0],24,16)
        self.assertLess(b['subtotal_kg'],a['subtotal_kg']);self.assertGreater(b['unnotched_stress_MPa'],a['unnotched_stress_MPa']);self.assertLess(b['shaft_EI_Nm2'],a['shaft_EI_Nm2'])
    def test_reject_thin_wall(self):
        with self.assertRaises(ValueError):evaluate(self.m,BEARINGS[1],24,16)
    def test_no_external_stale_base(self):
        with self.assertRaises(TypeError): evaluate(self.m,BEARINGS[0],24,14,self.base)
    def test_sweep_and_budget(self):
        r=report(self.m);self.assertEqual(r['case_count'],21);self.assertEqual(r['passing_count'],0)
        self.assertAlmostEqual(r['baseline_catalogue_mass_delta_two_kg'],.0072)
        self.assertTrue(any(x['exploratory_filters']['mass_with_reserve'] for x in r['cases']))
        for x in r['cases']:
            self.assertAlmostEqual(x['subtotal_kg'],sum(x['components_kg'].values()))
            self.assertAlmostEqual(x['budget_remaining_after_reserve_kg']+x['subtotal_kg']+r['assumed_reserve_kg'],r['budget_kg'])

if __name__=='__main__':unittest.main()
