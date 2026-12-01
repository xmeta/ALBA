import math
import unittest
from lightweight_subset import pocket_properties
from envelope import ROOT
from transmission_evidence_ledger import read_json

class LightTests(unittest.TestCase):
    def test_pocket(self):
        p=dict(local_xy_mm=[200,224,5,17],corner_radius_mm=2.,through_thickness_mm=6.)
        a=pocket_properties(p)
        self.assertAlmostEqual(a['mass_kg'],(288-16+4*math.pi)*6*2810e-9)
        self.assertEqual(a['x_m'],.212);self.assertEqual(a['y_m'],.011)
        self.assertGreater(a['I_com_kgm2'],0)
    def test_report(self):
        r=read_json(ROOT/'results/cad_lightweight_subset.json')
        e=read_json(ROOT/'results/cad_focus_equal_task.json')
        self.assertEqual((r['case_count'],r['normal_cycle_count'],r['stop_condition_count']),(32,2304,6144))
        self.assertEqual(r['actual_qualified_ids'],[])
        groups={}
        for x in r['cases']:groups.setdefault(x['parent_case_id'],{})[x['variant']]=x
        self.assertEqual(set(groups),set(e['partial_model_front_ids']))
        for cid,g in groups.items():
            self.assertEqual(set(g),{'control','pockets','annuli','combined'})
            c=g['control'];a=g['annuli'];b=g['pockets'];d=g['combined']
            self.assertAlmostEqual(c['total_allocated_mass_kg']-b['total_allocated_mass_kg'],.014258487025674288)
            self.assertAlmostEqual(d['geometry']['removed_mass_kg'],a['geometry']['removed_mass_kg']+b['geometry']['removed_mass_kg'])
            self.assertEqual(a['geometry']['shaft_bore_radius_mm'],7.);self.assertEqual(a['geometry']['web_thickness_mm'],1.5)
            self.assertLess(a['geometry']['shaft_bending_I_ratio'],1.);self.assertLessEqual(a['geometry']['cut_ratio'],1.+1e-10)
            for x in g.values():
                self.assertAlmostEqual(c['total_allocated_mass_kg']-x['total_allocated_mass_kg'],x['geometry']['removed_mass_kg'])
                self.assertEqual(len(x['cycles']),72);self.assertEqual(len(x['conditions']),192)
                self.assertFalse(x['actual_qualified']);self.assertIsNone(x['actual_cost_JPY'])
            for s in d['geometry']['bridge_section_screens']:
                if s['pockets']:self.assertEqual(s['area_mm2'],120.)

if __name__=='__main__':unittest.main()
