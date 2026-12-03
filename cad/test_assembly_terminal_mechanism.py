import json
import hashlib
import unittest
from assembly_geometry import ROOT


class TerminalMechanismTests(unittest.TestCase):
    def test_actual(self):
        p=ROOT/'results/cad_assembly_packages.json'
        r=json.loads(p.read_text(encoding='utf-8'))
        row=r['mechanism_studies']['cable']['layouts'][0]
        d=ROOT/'results/cad_assembly_packages/mechanism_studies/cable'/row['relative_folder']
        self.assertTrue(row['parent_candidate_id'].endswith(':6:1:0.25'))
        self.assertEqual(len(row['scenarios']),9)
        self.assertAlmostEqual(row['nominal_full_length_each_rope_m']-row['nominal_free_length_m'],.012)
        self.assertIsNone(row['actual_capacity_N'])
        self.assertEqual(len(row['adjustment']['elastic_extension_sensitivity']),3)
        self.assertEqual(row['matched_free_route_socket_counts'],row['baseline_witness_counts'])
        self.assertGreater(sum(row['tail_body_counts'].values()),0)
        for s in row['scenarios']:
            mesh=s['CAD']['mesh']; self.assertIn('rope_1',mesh); self.assertIn('rope_-1',mesh)
            self.assertFalse(any(k.startswith('cable_span_') for k in mesh))
            self.assertEqual(len([k for k in mesh if k.endswith('_rope_tail')]),4)
            self.assertEqual(len(s['terminal_geometry']),24)
            for f in s['CAD']['files'].values():
                self.assertEqual(hashlib.sha256((d/s['CAD_relative_folder']/f['path']).read_bytes()).hexdigest(),f['sha256'])


if __name__=='__main__': unittest.main()
