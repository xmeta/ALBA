"""Regression on the actual source-bound ILM parent layouts."""
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

from assembly_geometry import ROOT
from assembly_packages import load_sources
from assembly_ilm_clearance_refinement import generate, refinement, source_witnesses, replace_rows
from evidence_contract import digest


class ClearanceRefinementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence=Path(os.environ.get('ALBA_ILM_EVIDENCE_DIR',str(ROOT/'results')))
        cls.report=json.loads((cls.evidence/'cad_assembly_packages.json').read_text(encoding='utf8'))
        cls.parents=cls.report['mechanism_studies']['ilm']['layouts']

    def test_parent_witness_and_geometry(self):
        for base in self.parents:
            self.assertEqual(sum(p['count'] for p in source_witnesses(base)),186)
            self.assertEqual(len(source_witnesses(base)),6)
            parts,contacts=refinement(base)
            by={p['id']:p for p in parts}
            self.assertEqual(len(by),12)
            for s in (-1,1):
                p=by['hold_ilm_standoff_'+str(s)]
                self.assertGreater(abs(p['reference_center_mm'][1])-p['dimensions_mm'][0],61.5)
                self.assertAlmostEqual(p['reference_center_mm'][2]+p['dimensions_mm'][1]/2,53.)
                self.assertAlmostEqual(p['reference_center_mm'][2]-p['dimensions_mm'][1]/2,-26.2)
                q=by['ilm_pad_seat_'+str(s)]
                self.assertLess(q['reference_center_mm'][2]+q['dimensions_mm'][1]/2,-31.3)
            self.assertEqual(by['hold_ilm_output_ring']['dimensions_mm'][2],29.)
            self.assertEqual(by['hold_ilm_output_collar']['reference_center_mm'][2],39.)
            self.assertIn(['hold_ilm_output_collar','hold_ilm_output_ring'],contacts)
        with self.assertRaises(ValueError):
            replace_rows([], [{'name':'missing'}])

    def test_actual_generation(self):
        intake=json.loads((self.evidence/'cad_integrated_design_intake.json').read_text(encoding='utf8'))
        sources=load_sources(intake,self.evidence)
        with tempfile.TemporaryDirectory(dir=ROOT/'results') as d:
            result=generate(self.report,sources,d)
            self.assertFalse(result['release_authority'])
            self.assertEqual(len(result['layouts']),2)
            for parent,row in zip(self.parents,result['layouts']):
                self.assertEqual(row['parent_digest'],digest(parent))
                self.assertEqual(row['original_geometry_digest'],digest(parent['geometry']))
                self.assertEqual(row['geometry']['parent_geometry_digest'],digest(parent['geometry']))
                c=row['matched_clearance']
                self.assertGreaterEqual(c['pose_count'],25)
                self.assertEqual(c['added_pair_count']+c['removed_pair_count'],0)
                self.assertEqual(c['common_unclassified_positive_before'],6*c['pose_count'])
                self.assertEqual(c['common_unclassified_positive_after'],0)
                pairs={tuple(sorted(p['pair'])):p for p in c['pairs']}
                for witness in row['source_positive_witnesses']:
                    p=pairs[tuple(sorted(witness['pair']))]
                    self.assertFalse(p['before']['intended_interface'])
                    self.assertFalse(p['after']['intended_interface'])
                    self.assertEqual(p['after']['counts'],{'MODEL_SEPARATED':c['pose_count']})
                for pair in c['pairs']:
                    for side in ('before','after'):
                        self.assertEqual(sum(pair[side]['counts'].values()),c['pose_count'])
                self.assertEqual(sorted(x['rotor_fraction_assumption'] for x in row['cases']),[.2,.25])
                for x in row['cases']:
                    self.assertEqual(x['common_comparison_detail']['matched_cycle_count'],24)
                    self.assertEqual(x['common_comparison_detail']['stop_count'],192)
                    self.assertAlmostEqual(sum(p['mass_kg'] for p in x['mass_ledger']),x['after_common']['moving_allocation_kg'])
                    self.assertIsNone(x['contact_sensitivity']['actual_fastener_capacity'])
                self.assertEqual(len(row['physical_tests']),14)
                self.assertTrue(all(g['status']=='OPEN' for g in row['physical_tests']))
                self.assertEqual(row['actual_feasibility'],'unknown')
                self.assertFalse(row['hardware_motion_authorized'])
                self.assertFalse(row['procurement_authorized'])
                self.assertTrue(all(not q['sent'] for q in row['RFQs']))
                self.assertIsNone(row['actual_collision_free'])
                folder=Path(d)/('R'+str(int(row['flange_radius_mm'])))
                for f in row['CAD'].values():
                    self.assertEqual(hashlib.sha256((folder/f['path']).read_bytes()).hexdigest(),f['sha256'])
                self.assertGreaterEqual(len(row['pose_CAD']),9)
                for pose in row['pose_CAD']:
                    for f in pose['files'].values():
                        self.assertEqual(hashlib.sha256((folder/f['path']).read_bytes()).hexdigest(),f['sha256'])


if __name__=='__main__':
    unittest.main()
