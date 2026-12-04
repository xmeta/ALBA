"""Actual parent support overlay regression."""
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

from assembly_geometry import ROOT
from assembly_cable_terminal_support import generate, changed_pair_audit
from evidence_contract import digest


class SupportTests(unittest.TestCase):
    def test_actual_parent(self):
        source=Path(os.environ.get('ALBA_CABLE_EVIDENCE_DIR',str(ROOT/'results')))
        if not (source/'cad_assembly_packages.json').is_file(): source=source/'.integration-repro/results'
        report=json.loads((source/'cad_assembly_packages.json').read_text(encoding='utf8'))
        original=digest(report)
        parent,=report['mechanism_studies']['cable']['layouts']
        with tempfile.TemporaryDirectory() as tmp:
            out=generate(report,tmp)
            self.assertEqual(digest(report),original)
            self.assertEqual(out['candidate_count'],865)
            self.assertFalse(out['release_authority'])
            self.assertEqual(len(out['layouts']),2)
            for row in out['layouts']:
                self.assertEqual(row['parent_digest'],digest(parent))
                self.assertEqual(row['matched_free_route_pair_count'],72)
                self.assertEqual(row['before_socket_counts'],parent['matched_free_route_socket_counts'])
                self.assertEqual(sum(row['after_full_mechanism_counts'].values()),72)
                self.assertEqual(row['after_full_mechanism_counts'].get('MODEL_CENTERLINE_INSIDE_STOCK',0),0)
                self.assertEqual(sum(row['after_terminal_stock_counts'].values()),row['matched_terminal_body_endpoint_pair_count'])
                self.assertEqual(row['signed_load_references'],parent['signed_load_references'])
                self.assertEqual(row['nominal_full_length_each_rope_m'],parent['nominal_full_length_each_rope_m'])
                self.assertEqual(row['fixed_mean_pretension_N'],parent['fixed_mean_pretension_N'])
                self.assertEqual(len(row['physical_tests']),14)
                self.assertTrue(all(g['status']=='OPEN' for g in row['physical_tests']))
                self.assertIsNone(row['actual_capacity_N'])
                self.assertFalse(row['hardware_motion_authorized'])
                self.assertEqual(row['finite_mechanical_observations'],[])
                self.assertEqual(len(row['scenarios']),9)
                for s in row['scenarios']:
                    self.assertEqual(len(s['matched_free_route_endpoint_pairs']),8)
                    self.assertEqual(len({(r['lane_sign'],r['endpoint_id']) for r in s['matched_free_route_endpoint_pairs']}),8)
                    self.assertEqual(len([p for p in s['terminal_geometry'] if p['id'].endswith('_reaction_plate')]),4)
                    a=s['changed_primitive_pairs']
                    self.assertEqual(a['pose_deg'],[s['q1_deg'],s['q2_deg']])
                    self.assertEqual(len(a['changed_component_ids']),12)
                    self.assertEqual(a['pair_count'],len({tuple(p['pair']) for p in a['pairs']}))
                    self.assertEqual(a['pair_count'],a['matched_pair_count']+a['added_pair_count']+a['removed_pair_count'])
                    self.assertEqual(sum(a['matched_before_counts'].values()),a['matched_pair_count'])
                    self.assertEqual(sum(a['matched_after_counts'].values()),a['matched_pair_count'])
                    self.assertTrue(all(p['actual_interference'] is None and p['contact_classification']=='UNRESOLVED_INTERFACE' for p in a['pairs']))
                    self.assertTrue(any(p['pair']==['route_base_1_anchor_bridge','route_base_1_reaction_plate'] and p['before'] is None for p in a['pairs']))
                    mesh=s['CAD']['mesh']
                    self.assertTrue({'rope_1','rope_-1'}<=set(mesh))
                    self.assertEqual(sum(k.endswith('_rope_tail') for k in mesh),4)
                    for f in s['CAD']['files'].values():
                        path=Path(tmp)/row['relative_folder']/s['CAD_relative_folder']/f['path']
                        data=path.read_bytes()
                        self.assertEqual(hashlib.sha256(data).hexdigest(),f['sha256'])
                        self.assertTrue(data.splitlines()[0].endswith(('candidate '+row['candidate_id']).encode('utf8')))
                print(row['support_offset_mm'],row['before_full_mechanism_counts'],row['after_full_mechanism_counts'],row['before_terminal_stock_counts'],row['after_terminal_stock_counts'])

    def test_duplicate_primitive_rejected(self):
        p={'id':'duplicate'}
        with self.assertRaises(ValueError):
            changed_pair_audit([], [p,p], [p],0.,0.)


if __name__=='__main__':
    unittest.main()
