"""Actual #134 parent regression for diagnostic-only catalogue terminal overlay."""
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

from assembly_geometry import ROOT
from assembly_cable_catalogue_envelope import SOURCE, generate
from evidence_contract import digest


class CatalogueEnvelopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        evidence=Path(os.environ.get('ALBA_CABLE_EVIDENCE_DIR',str(ROOT/'results')))
        cls.report=json.loads((evidence/'cad_assembly_packages.json').read_text(encoding='utf8'))

    def test_actual_overlay(self):
        parent,=self.report['mechanism_studies']['cable']['layouts']
        original=digest(self.report)
        with tempfile.TemporaryDirectory() as tmp:
            out=generate(self.report,tmp)
            self.assertEqual(digest(self.report),original)
            self.assertEqual(out['candidate_count'],865)
            self.assertEqual(out['baseline_candidate_count'],865)
            self.assertFalse(out['release_authority'])
            row,=out['layouts']
            self.assertEqual(row['parent_digest'],digest(parent))
            self.assertEqual(row['source_digest'],digest(SOURCE))
            self.assertEqual(row['matched_free_route_pair_count'],72)
            self.assertEqual(row['before_socket_counts'],parent['matched_free_route_socket_counts'])
            self.assertEqual(sum(row['after_catalogue_envelope_counts'].values()),72)
            self.assertEqual(sum(row['before_terminal_stock_counts'].values()),row['matched_terminal_body_endpoint_pair_count'])
            self.assertEqual(sum(row['after_terminal_envelope_counts'].values()),row['matched_terminal_body_endpoint_pair_count'])
            self.assertEqual(row['finite_mechanical_observations'],[])
            self.assertEqual(row['actual_feasibility'],'unknown')
            self.assertIsNone(row['actual_capacity_N'])
            self.assertIsNone(row['actual_collision_free'])
            self.assertIsNone(row['source']['actual_6x19_WSC_compatible'])
            self.assertIsNone(row['actual_insertion_depth_mm'])
            self.assertIsNone(row['nominal_full_length_each_rope_m'])
            self.assertAlmostEqual(row['mass_ledger']['nominal_four_terminals_kg'],.060)
            self.assertFalse(row['mass_ledger']['common_dynamics_recomputed'])
            self.assertIsNone(row['mass_ledger']['actual_complete_mass_kg'])
            self.assertFalse(row['hardware_motion_authorized'])
            self.assertFalse(row['procurement_authorized'])
            self.assertEqual(len(row['physical_tests']),14)
            self.assertTrue(all(g['status']=='OPEN' for g in row['physical_tests']))
            self.assertTrue(all(not q['sent'] for q in row['procurement_delta']))
            self.assertEqual(len(row['scenarios']),9)
            for a,b in zip(parent['scenarios'],row['scenarios']):
                self.assertEqual(b['parent_scenario_digest'],digest(a))
                self.assertEqual(len(b['matched_free_route_endpoint_pairs']),8)
                self.assertEqual(len(b['terminal_geometry']),12)
                for p in b['terminal_geometry']:
                    self.assertFalse(p['actual_geometry_verified'])
                mesh=b['CAD']['mesh']
                self.assertTrue({'rope_1','rope_-1'}<=set(mesh))
                self.assertFalse(any(k.startswith('cable_span_') or k.endswith('_rope_tail') for k in mesh))
                for f in b['CAD']['files'].values():
                    path=Path(tmp)/row['relative_folder']/b['CAD_relative_folder']/f['path']
                    self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),f['sha256'])
                for end in ('base','output'):
                    for sign in (-1,1):
                        parts=[p for p in b['terminal_geometry'] if p['id'].startswith(f'route_{end}_{sign}_')]
                        self.assertEqual([p['dimensions_mm'][1] for p in parts],[25.,9.,31.])
                        self.assertAlmostEqual(sum(p['dimensions_mm'][1] for p in parts),65.)
                        self.assertEqual(parts[0]['dimensions_mm'][0],4.)
                        self.assertAlmostEqual(__import__('math').dist(parts[0]['center_mm'],parts[-1]['center_mm']),37.)


if __name__=='__main__':
    unittest.main()
