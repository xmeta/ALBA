"""Regression for the rear holding reaction study with actual integration data."""
import json
import hashlib
from pathlib import Path
import tempfile
import unittest
from assembly_spur_hold_bypass import bypass_parts, generate
from assembly_packages import load_sources
from evidence_contract import digest


class RearBypassTest(unittest.TestCase):
    def test_real_layouts(self):
        p=Path('results')
        if not (p/'cad_assembly_packages.json').is_file():
            p=p/'.integration-repro'/'results'
        report=json.loads((p/'cad_assembly_packages.json').read_text(encoding='utf-8'))
        intake=json.loads((p/'cad_integrated_design_intake.json').read_text(encoding='utf-8'))
        parents={r['candidate_id']:r for r in report['mechanism_studies']['spur']['layouts']}
        with self.assertRaises(ValueError):
            bypass_parts(next(iter(parents.values())),float('nan'),80.)
        sources=load_sources(intake,p)
        with tempfile.TemporaryDirectory() as directory:
            for stiffened in (False,True):
                self.check_layouts(report,sources,parents,Path(directory)/str(stiffened),stiffened)

    def check_layouts(self,report,sources,parents,directory,stiffened):
            result=generate(report,sources,directory,stiffened=stiffened)
            self.assertIs(result['release_authority'],False)
            self.assertEqual(len(result['layouts']),4)
            for row in result['layouts']:
                parent=parents[row['parent_candidate_id']]
                self.assertEqual(parent['post_x_mm'],105.)
                self.assertEqual(row['parent_source_digest'],digest(parent))
                self.assertEqual(row['geometry']['parent_geometry_digest'],digest(parent['geometry']))
                self.assertEqual(row['actual_feasibility'],'unknown')
                self.assertEqual(row['physical_gates'],'OPEN')
                self.assertIs(row['hardware_motion_authorized'],False)
                self.assertIsNone(row['actual_collision_free'])
                self.assertEqual(len(row['physical_tests']),14)
                self.assertTrue(all(g['status']=='OPEN' and g['candidate_id']==row['candidate_id'] for g in row['physical_tests']))
                self.assertIsNone(row['actual_complete_BOM'])
                for entry in row['CAD'].values():
                    f=directory/row['folder']/entry['path']
                    self.assertEqual(hashlib.sha256(f.read_bytes()).hexdigest(),entry['sha256'])
                comparison=row['matched_clearance']
                self.assertGreaterEqual(comparison['pose_count'],25)
                self.assertGreaterEqual(comparison['common_unclassified_positive_before'],30)
                self.assertEqual(comparison['common_unclassified_positive_after'],0)
                self.assertEqual(comparison['added_unclassified_positive'],0)
                self.assertTrue(all(v['actual_interference'] is None for v in comparison['pairs']))
                self.assertEqual(len(row['cases']),2)
                self.assertEqual(len({c['scenario_id'] for c in row['cases']}),2)
                for case in row['cases']:
                    self.assertIsNone(case['holding_frame_sensitivity']['actual_strength'])
                    self.assertEqual(case['common_comparison_detail']['matched_cycle_count'],24)
                    self.assertEqual(case['common_comparison_detail']['stop_count'],192)
                    self.assertEqual(case['holding_frame_sensitivity']['section'],'20x20x2 hollow' if stiffened else '12x6 solid')
                    self.assertLess(case['holding_frame_sensitivity']['in_plane_bending_MPa'],33. if stiffened else 178.)
                    self.assertGreater(case['stock_only_common_metrics']['moving_allocation_kg'],case['before_common']['moving_allocation_kg'])
                    self.assertEqual(len({(v['owner'],v['name']) for v in case['mass_ledger']}),len(case['mass_ledger']))
                self.assertTrue(all(v['sent'] is False for v in row['RFQs']))
                print(stiffened,row['folder'],comparison['pose_count'],comparison['common_unclassified_positive_before'],comparison['common_unclassified_positive_after'],comparison['added_unclassified_positive'],row['cases'][0]['stock_only_common_metrics'],row['cases'][0]['holding_frame_sensitivity'],flush=True)


if __name__=='__main__':
    unittest.main()
