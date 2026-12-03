import copy
import json
import os
from pathlib import Path
import unittest
from assembly_detail_evidence import detail_evidence

ROOT=Path(__file__).resolve().parents[1]
EVIDENCE=Path(os.environ.get('ALBA_DETAIL_EVIDENCE_DIR',str(ROOT/'results')))


class DetailTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=json.loads((EVIDENCE/'cad_assembly_packages.json').read_text(encoding='utf-8'))
        cls.result=detail_evidence(cls.report,EVIDENCE/'cad_assembly_packages')

    def test_real_candidates(self):
        self.assertEqual(self.result['candidate_count'],35)
        self.assertEqual(self.result['scenario_count'],41)
        for cid,r in self.result['ledger'].items():
            self.assertEqual(r['candidate_id'],cid)
            self.assertTrue(all(f['bytes_verified'] for f in r['cad_files']))
            self.assertTrue(all(not q['sent'] for q in r['quote_requests']))
            self.assertEqual(len(r['physical_tests']),14)
            self.assertTrue(all(x['status']=='OPEN' for x in r['physical_tests']))
            for s in r['scenarios']:
                for h in s['retention_requirements']:
                    self.assertAlmostEqual(h['elbow_tangential_force_N']*h['assumed_elbow_effective_radius_m'],h['elbow_local_hold_Nm'])
                self.assertTrue(all(not x['actual_ownership_verified'] for x in s['ownership']))
            for lot in r['lots'].values():
                self.assertIsNone(lot['complete_cost_JPY'])
                self.assertIsNone(lot['combined_subtotal_JPY'])
                self.assertEqual(len(lot['common_stock_listing_references']),5)
            self.assertFalse(r['retention_layout']['actual_load_path_verified'])
        json.dumps(self.result,allow_nan=False)

    def test_service_fixture_and_bare_cad(self):
        bare=self.report['drive_improvements']['spur_selected_id']
        row=self.result['ledger'][bare]
        self.assertTrue(row['cad_available'])
        self.assertTrue(all(f['path'].startswith('spur_study/') for f in row['cad_files']))
        for r in self.result['ledger'].values():
            self.assertEqual({q['part'] for q in r['service_RFQs']},
                             {'service:machining','service:assembly','service:inspection','service:logistics'})
            ids=[cid for step in r['assembly_order'] for cid in step['component_refs']]
            self.assertCountEqual(ids,[c['component_id'] for c in r['component_BOM']])
            for q in r['service_RFQs']:
                self.assertFalse(q['sent'])
                self.assertTrue(all(x['actual_work_units'] is None and x['actual_quote_JPY'] is None for x in q['lots'].values()))
            for s in r['fixture_plan']:
                self.assertIn('Issue #4',s['acceptance_source'])
                self.assertTrue(s['equipment'])
                self.assertIsNone(s['approved_numeric_thresholds'])
                self.assertFalse(s['authorized'])

    def test_negative_lineage(self):
        r=copy.deepcopy(self.report)
        r['improved_comparison']['candidate_count']=0
        with self.assertRaises(ValueError):
            detail_evidence(r)

    def test_negative_cad(self):
        r=copy.deepcopy(self.report)
        r['improved_cad']['variants'][0]['cad_files']['obj']['sha256']='0'*64
        with self.assertRaises(ValueError):
            detail_evidence(r,EVIDENCE/'cad_assembly_packages')

if __name__=='__main__':
    unittest.main()
