"""Actual integrated report regression; no manufactured hardware qualification."""
import copy
import hashlib
import json
import math
import unittest
from assembly_geometry import ROOT
from assembly_ilm_bridge import annular_reference
from assembly_followup_studies import compare
from evidence_contract import digest


class FollowupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=json.loads((ROOT/'results/cad_assembly_packages.json').read_text(encoding='utf8'))
        cls.s=cls.r['followup_studies']
        cls.root=ROOT/'results/cad_assembly_packages/followup_studies'

    def test_common_contract(self):
        c=self.s['comparison']
        self.assertEqual((c['baseline_count'],c['new_design_count'],c['candidate_count'],c['observation_count']),(841,12,853,841))
        self.assertEqual(len(c['installed_ranking']['unresolved_ids']),853)
        self.assertEqual(c['installed_ranking']['proven_nondominated_ids'],[])
        self.assertEqual(set(c['studies']),{r['candidate_id'] for f in ('belt','cable','spur','ilm') for r in self.s[f]['layouts']})
        for f in ('belt','cable','spur','ilm'):
            for r in self.s[f]['layouts']:
                self.assertEqual(len(r['physical_tests']),14)
                self.assertTrue(all(g['status']=='OPEN' and g['candidate_id']==r['candidate_id'] for g in r['physical_tests']))
                self.assertIsNone(r['actual_complete_cost_JPY'])
                self.assertIsNone(r['actual_assembled_stiffness_Nm_rad'])
                self.assertFalse(r['procurement_authorized'])
                self.assertEqual(c['studies'][r['candidate_id']]['source_digest'],digest(r))
                self.assertEqual(len(c['studies'][r['candidate_id']]['observations']),2 if f=='ilm' else 0)
                self.assertTrue(r['parent_procurement_leads']['service_RFQs'])
                for q in r.get('RFQs',r.get('procurement_delta',[])):
                    self.assertEqual(set(q['lots']),{'1','10','100'})
                    self.assertFalse(q['sent'])

    def verify_geometry(self,r,folder):
        self.assertEqual(r['geometry']['candidate_id'],r['candidate_id'])
        self.assertEqual(r['pose_count'],9)
        self.assertEqual(set(r['mesh']),{p['id'] for p in r['geometry']['components']})
        for f in r['CAD'].values():
            self.assertEqual(hashlib.sha256((folder/f['path']).read_bytes()).hexdigest(),f['sha256'])
        self.assertTrue(all(p['actual_interference'] is None for p in r['new_pair_diagnostics']))

    def test_belt(self):
        rows=self.s['belt']['layouts']
        self.assertEqual([r['after_unclassified_positive'] for r in rows],[18,0])
        for r in rows:
            self.verify_geometry(r,self.root/'belt'/str(int(r['outboard_post_center_mm'])))
            self.assertEqual(r['common_comparison_detail']['matched_cycle_count'],24)
            self.assertEqual(r['common_comparison_detail']['stop_count'],192)
            self.assertAlmostEqual(sum(p['mass_kg'] for p in r['mass_ledger']),r['after_moving_stock_sensitivity_kg'])
            self.assertIn('UNRESOLVED_PASSIVE_LOCK',r['elbow_load_path'])

    def test_spur(self):
        rows=self.s['spur']['layouts']
        self.assertEqual(len(rows),4)
        for r in rows:
            self.verify_geometry(r,self.root/'spur'/r['folder'])
            self.assertLess(r['after_unclassified_positive'],r['before_unclassified_positive'])
            for c in r['cases']:
                self.assertLess(c['single_strut_bending_MPa'],c['previous_single_strut_bending_MPa'])
                self.assertEqual(c['common_comparison_detail']['stop_count'],192)
                self.assertEqual(c['common_comparison_detail']['matched_cycle_count'],24)
                self.assertAlmostEqual(sum(p['mass_kg'] for p in c['mass_ledger']),c['stock_only_common_metrics']['moving_allocation_kg'])
                self.assertIsNone(c['fastener_group_reference']['actual_fastener_capacity'])

    def test_ilm(self):
        for radius,r in zip((65,70),self.s['ilm']['layouts']):
            self.verify_geometry(r,self.root/'ilm'/str(radius))
            self.assertEqual(r['former_radial_gap_mm'],11.5)
            self.assertEqual(len(r['cases']),2)
            for c in r['cases']:
                self.assertEqual(c['common_comparison_detail']['stop_count'],192)
                self.assertEqual(c['common_comparison_detail']['matched_cycle_count'],24)
                self.assertEqual(len(c['electrical_sensitivity']['scenarios']),6)
                self.assertAlmostEqual(sum(p['mass_kg'] for p in c['mass_ledger']),c['after_common']['moving_allocation_kg'])
                for a in c['structural_sensitivity']:
                    self.assertGreater(a['ideal_series_annuli_stiffness_Nm_rad'],0)
                    self.assertIsNone(a['actual_assembled_stiffness_Nm_rad'])

    def test_invalid_annulus(self):
        for args in [(10,11,5,10,1,60e9,23e9,100),(10,0,5,10,1,60e9,23e9,100),(10,5,5,float('nan'),1,60e9,23e9,100)]:
            with self.assertRaises(ValueError): annular_reference(*args)


if __name__=='__main__': unittest.main()
