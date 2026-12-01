import math
import unittest
from envelope import ROOT
from transmission_evidence_ledger import read_json
from fore_insert_trade import pads,inserts,demand

class InsertTests(unittest.TestCase):
    def test_pad_partition(self):
        full,added=pads([-18,48,-20,20,31,37])
        volume=2*(6*18*18-6*14*6)
        self.assertAlmostEqual(sum(x['mass_kg'] for x in added),volume*2810e-9)
        self.assertEqual(len(full),2);self.assertEqual(len(added),6)
        self.assertAlmostEqual(sum(x['mass_kg']*x['y_m'] for x in added),0)
    def test_insert_and_demand(self):
        for L in (20.,30.,40.):
            self.assertAlmostEqual(sum(x['mass_kg'] for x in inserts(L)),
                2*math.pi*L*(7.8**2*2810+(8**2-7.8**2)*1200)*1e-9)
            v=demand(100.,20.,L)
            self.assertAlmostEqual(v['section_moment_triangle_bound_Nm'],24.8)
            self.assertAlmostEqual(v['conditional_plug_axial_force_bound_N'],50+24800/30)
            self.assertAlmostEqual(v['conditional_uniform_axial_bond_shear_MPa'],(50+24800/30)/(2*math.pi*7.8*L))
    def test_report(self):
        r=read_json(ROOT/'results/cad_fore_insert_trade.json')
        self.assertEqual(len(r['cases']),24)
        self.assertEqual(len({x['case_id'] for x in r['cases']}),24)
        self.assertEqual(r['actual_qualified_ids'],[])
        groups={}
        for x in r['cases']:
            groups.setdefault(x['design_key']['parent_case_id'],[]).append(x)
            self.assertFalse(x['actual_qualified'])
            self.assertEqual(len(x['benchmarks']),2)
            self.assertIsNone(x['actual_material_allowables'])
            self.assertEqual(len({tuple(y['pair']) for y in x['pad_external_checks']}),len(x['pad_external_checks']))
        self.assertEqual(len(groups),8)
        for group in groups.values():
            a,b,c=sorted(group,key=lambda x:x['design_key']['overlap_mm'])
            self.assertLess(a['added_stock_kg'],b['added_stock_kg']);self.assertLess(b['added_stock_kg'],c['added_stock_kg'])

if __name__=='__main__':unittest.main()
