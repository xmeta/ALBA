import json
import tempfile
import unittest
from pathlib import Path

from assembly_geometry import ROOT, validate_mesh
from assembly_improved_geometry import generate


class ImprovedGeometryTests(unittest.TestCase):
    def test_real_improvements(self):
        path=ROOT/'results/cad_assembly_packages.json'
        if not path.is_file():
            path=ROOT/'results/.integration-repro/results/cad_assembly_packages.json'
        r=json.loads(path.read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as d:
            result=generate(r['packages'],r['drive_improvements'],d,9)
            self.assertEqual(result['variant_count'],6)
            self.assertEqual(len({v['candidate_id'] for v in result['variants']}),6)
            for v in result['variants']:
                g=v['geometry']; parts={c['id']:c for c in g['components']}
                self.assertEqual(len(parts),len(g['components']))
                self.assertIsNone(g['modeled_link_mass_com_inertia'])
                self.assertFalse(g['geometry_mass_match_verified'])
                self.assertEqual(set(v['mesh_validation']),set(parts))
                self.assertEqual(v['narrow_phase']['candidate_id'],g['candidate_id'])
                self.assertEqual(v['narrow_phase']['pose_count'],9)
                self.assertIsNone(v['narrow_phase']['actual_collision_free'])
                self.assertEqual(v['physical_gates'],'OPEN')
                dim=g['variant_dimensions']
                if 'motor_gap_mm' in dim:
                    name='spur_gap'+format(dim['motor_gap_mm'],'g')+'_od'+format(dim['cartridge_outer_diameter_mm'],'g')
                    self.assertEqual(g['candidate_id'],g['parent_candidate_id']+'|supported-spur-v1:'+json.dumps([dim['motor_gap_mm'],dim['cartridge_outer_diameter_mm']],separators=(',',':')))
                    self.assertEqual(parts['spur_wheel_hub']['center_mm'][2],48.)
                    self.assertEqual(parts['cartridge_outer_sleeve']['dimensions_mm'][0],dim['cartridge_outer_diameter_mm']/2)
                    self.assertEqual(len(g['source_sensitivity_cases']),2)
                elif 'motor_id' in dim:
                    name='ilm115x50'
                    self.assertEqual(g['candidate_id'],g['parent_candidate_id']+'|ilm115x50-v1:[]')
                    self.assertEqual(parts['direct_motor_kit']['dimensions_mm'],[57.5,62.6,37.])
                    self.assertEqual(len(g['source_sensitivity_cases']),3)
                    self.assertNotIn('direct_rotor',parts)
                else:
                    name='cable'
                    self.assertEqual(g['candidate_id'],r['drive_improvements']['cable_selected_id'])
                    self.assertGreater(g['cable_preview_audit']['omitted_wrap_length_m'],0)
                    self.assertTrue(g['cable_preview_audit']['mirrored_base_drum_is_hypothesis'])
                    self.assertEqual(parts['cable_span_1']['center_mm'][1],dim['pitch_radius_mm'])
                    self.assertEqual(parts['shoulder_cable_drum_shell']['geometry_status'],'PROVISIONAL_ENVELOPE')
                self.assertEqual(v['relative_folder'],name)
                for pose,files in v['pose_cad_files'].items():
                    self.assertEqual(set(validate_mesh((Path(d)/name/files['obj']['path']).read_text(encoding='utf-8'))),set(parts))


if __name__=='__main__': unittest.main()
