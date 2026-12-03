"""Actual-report regressions for support and retention stock studies."""
import hashlib
import json
import math
import unittest
from assembly_geometry import ROOT
from assembly_attachment_study import mass_rows, part


class AttachmentStudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=json.loads((ROOT/'results/cad_assembly_packages.json').read_text(encoding='utf8'))
        cls.s=cls.r['next_design_studies']['attachment']
        cls.root=ROOT/'results/cad_assembly_packages/next_studies/attachments'

    def verify(self,r,folder):
        self.assertEqual(r['geometry']['candidate_id'],r['candidate_id'])
        self.assertEqual(r['pose_count'],9)
        self.assertTrue(r['new_pair_diagnostics'])
        self.assertTrue(all(p['actual_interference'] is None for p in r['new_pair_diagnostics']))
        self.assertIsNone(r['actual_fit'])
        self.assertIsNone(r['actual_collision_free'])
        self.assertFalse(r['hardware_motion_authorized'])
        self.assertEqual(r['physical_gates'],'OPEN')
        self.assertIsNone(r['actual_complete_cost_JPY'])
        self.assertTrue(all(not q['sent'] and set(q['lots'])=={'1','10','100'} for q in r['RFQs']))
        for f in r['CAD'].values():
            self.assertEqual(hashlib.sha256((folder/f['path']).read_bytes()).hexdigest(),f['sha256'])
        self.assertEqual(set(r['mesh']),{c['id'] for c in r['geometry']['components']})

    def test_support(self):
        self.assertEqual(len(self.s['support']),4)
        for r in self.s['support']:
            self.verify(r,self.root/'support'/r['folder'])
            m=sum(s['mass_kg'] for s in r['stock_mass_ledger'])
            self.assertGreater(m,0.)
            self.assertEqual(len(r['cases']),2)
            h=r['holding_overlay']
            self.verify(h,self.root/'support'/r['folder']/'holding_overlay')
            self.assertEqual(h['parent_candidate_id'],r['candidate_id'])
            self.assertEqual(len(h['cases']),2)
            self.assertFalse(h['mass_included_in_common_dynamics'])
            self.assertEqual(len(h['physical_tests']),14)
            for c in r['cases']:
                self.assertAlmostEqual(c['after_common']['moving_allocation_kg']-c['before_common']['moving_allocation_kg'],m)
                self.assertEqual(c['common_comparison_detail']['matched_cycle_count'],24)
                self.assertEqual(c['common_comparison_detail']['stop_count'],192)
                self.assertIsNone(c['actual_mount_capacity'])

    def test_retention(self):
        self.assertEqual({r['architecture'] for r in self.s['retention']},{'belt','cable','direct','spur'})
        for r in self.s['retention']:
            self.verify(r,self.root/'retention'/r['architecture'])
            self.assertIn('UNRESOLVED_PASSIVE_LOCK',r['shoulder_load_path'])
            self.assertIn('UNRESOLVED_PASSIVE_LOCK',r['elbow_load_path'])
            self.assertEqual(len(r['physical_tests']),14)
            self.assertFalse(r['mass_included_in_common_dynamics'])
            self.assertEqual(r['retention_after_stock_sensitivity']['issue4_status'],'OPEN')
            self.assertIsNone(r['actual_stop_capacity'])

    def test_stock(self):
        c=part('sample','fore','ring',[240,0,0],[20,10,10],'unknown')
        row,=mass_rows([c])
        self.assertAlmostEqual(row['mass_kg'],math.pi*300*10*2700e-9)
        self.assertAlmostEqual(row['x_m'],0.)
        with self.assertRaises(ValueError): part('sample','upper','box',[0,0,0],[1,float('nan'),2],'unknown')


if __name__=='__main__': unittest.main()
