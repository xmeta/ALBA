import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from assembly_cable_joint_refinement import generate
from evidence_contract import digest


class JointTests(unittest.TestCase):
    def test_actual(self):
        report=json.loads((Path(__file__).resolve().parents[1]/'results'/'cad_assembly_packages.json').read_text(encoding='utf8'))
        before=digest(report)
        with tempfile.TemporaryDirectory() as tmp:
            result=generate(report,tmp)
            self.assertEqual(digest(report),before)
            self.assertEqual(result['candidate_count'],report['clearance_studies']['comparison']['candidate_count'])
            self.assertEqual(len(result['layouts']),2)
            for row in result['layouts']:
                self.assertEqual(row['targeted_positive_before'],36)
                self.assertEqual(row['targeted_positive_after'],0)
                self.assertEqual(row['matched_free_route_pair_count'],72)
                self.assertEqual(row['before_free_route_counts'],row['after_free_route_counts'])
                self.assertAlmostEqual(row['nominal_bracket_union_total_mm3'],4*343.)
                self.assertEqual(len(row['physical_tests']),14)
                self.assertTrue(all(g['status']=='OPEN' for g in row['physical_tests']))
                self.assertFalse(row['hardware_motion_authorized'])
                for s in row['scenarios']:
                    for j in s['joint_partitions']:
                        self.assertAlmostEqual(j['before_intersection_mm3'],91.)
                        self.assertAlmostEqual(j['after_intersection_mm3'],0.)
                        self.assertAlmostEqual(j['old_union_volume_mm3'],j['new_volume_mm3'])
                    mesh=s['CAD']['mesh']
                    self.assertTrue({'rope_1','rope_-1'}<=set(mesh))
                    self.assertEqual(sum(k.endswith('_rope_tail') for k in mesh),4)
                    for f in s['CAD']['files'].values():
                        path=Path(tmp)/row['relative_folder']/s['CAD_relative_folder']/f['path']
                        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),f['sha256'])
                print(row['support_offset_mm'],row['matched_exact_counts'],row['after_free_route_counts'],row['nominal_bracket_union_total_mm3'])
            seat=result['additional_seat_diagnostic']
            parent=next(p for p in report['clearance_studies']['cable_support_diagnostic']['layouts'] if p['support_offset_mm']==8.)
            self.assertEqual(seat['parent_digest'],digest(parent))
            self.assertEqual(seat['matched_free_route_pair_count'],72)
            self.assertEqual(seat['after_free_route_counts'].get('MODEL_CENTERLINE_INSIDE_STOCK',0),0)
            self.assertEqual(len(seat['physical_tests']),14)
            self.assertTrue(all(g['status']=='OPEN' for g in seat['physical_tests']))
            self.assertIsNone(seat['actual_capacity_N'])
            self.assertGreater(seat['added_pair_count'],0)
            self.assertGreater(seat['removed_pair_count'],0)
            for s in seat['scenarios']:
                self.assertEqual(len(s['joint_partitions']),4)
                self.assertTrue(all(j['aperture_mm']==[4.6,4.6] for j in s['joint_partitions']))
                mesh=s['CAD']['mesh']
                self.assertTrue({'rope_1','rope_-1'}<=set(mesh))
                self.assertEqual(sum(k.endswith('_rope_tail') for k in mesh),4)
                for f in s['CAD']['files'].values():
                    path=Path(tmp)/seat['relative_folder']/s['CAD_relative_folder']/f['path']
                    self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),f['sha256'])
            print('seat',seat['matched_exact_counts'],seat['added_counts'],seat['removed_counts'],seat['after_free_route_counts'],seat['nominal_bracket_union_total_mm3'])


if __name__=='__main__':
    unittest.main()
