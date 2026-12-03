import json
import hashlib
import unittest
from pathlib import Path
from assembly_geometry import ROOT
from assembly_route_refinement import sockets


class RouteRefinementTests(unittest.TestCase):
    def test_actual(self):
        p=ROOT/'results/cad_assembly_packages.json'
        report=json.loads(p.read_text(encoding='utf-8'))
        d=ROOT/'results/cad_assembly_packages/followup_studies/cable'
        result=report['followup_studies']['cable']
        self.assertEqual(len(result['layouts']),4)
        self.assertEqual(len({r['candidate_id'] for r in result['layouts']}),4)
        for row in result['layouts']:
            self.assertEqual(len(row['scenarios']),9)
            self.assertTrue(row['parent_candidate_id'].endswith('-30.0'))
            self.assertGreater(row['baseline_witness_counts'].get('MODEL_CENTERLINE_INSIDE_STOCK',0),0)
            self.assertLess(row['refined_witness_counts'].get('MODEL_CENTERLINE_INSIDE_STOCK',0),row['baseline_witness_counts']['MODEL_CENTERLINE_INSIDE_STOCK'])
            self.assertIsNone(row['actual_collision_free'])
            self.assertEqual(row['baseline_pair_count'],144)
            self.assertEqual(row['refined_pair_count'],72)
            self.assertEqual(row['baseline_intrusion_fraction'],.25)
            self.assertEqual(row['refined_intrusion_fraction'],0.)
            self.assertEqual(len(row['parent_source_digest']),64)
            self.assertEqual(len({s['scenario_id'] for s in row['scenarios']}),9)
            for s in row['scenarios']:
                self.assertEqual(len([k for k in s['CAD']['mesh'] if k.endswith('_socket')]),4)
                for f in s['CAD']['files'].values():
                    path=Path(d)/row['relative_folder']/s['CAD_relative_folder']/f['path']
                    self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),f['sha256'])

    def test_bad_dimensions(self):
        for bad in (0.,-1.,float('nan'),float('inf'),True):
            with self.assertRaises(ValueError): sockets({}, {},0.,0.,bad,1.,.25)


if __name__=='__main__': unittest.main()
