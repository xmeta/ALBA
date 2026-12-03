import copy
import json
import math
import tempfile
import unittest

from assembly_geometry import ROOT
from assembly_cable_routing import analyze, centerlines, generate, export_wrap


class CableRoutingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p=ROOT/'results/cad_assembly_packages.json'
        if not p.is_file(): p=ROOT/'results/.integration-repro/results/cad_assembly_packages.json'
        cls.report=json.loads(p.read_text(encoding='utf-8'))
        cls.drive=cls.report['drive_improvements']
        cls.selected=next(v for v in cls.drive['cable_variants'] if v['id']==cls.drive['cable_selected_id'])

    def test_all_variants(self):
        self.assertEqual(len(self.drive['cable_variants']),25)
        for v in self.drive['cable_variants']:
            r=analyze(v)
            self.assertIsNone(r['actual_routing_feasible'])
            if r['blockers']: continue
            neutral=centerlines(v,0)
            for p in r['samples']:
                for i,lane in enumerate(p['lanes']):
                    self.assertEqual(lane['anchor_azimuth_drum_frame_deg'],neutral[i]['anchor_azimuth_drum_frame_deg'])
                    self.assertAlmostEqual(lane['length_mm']/1000,v['single_cable_length_m'])
                    self.assertAlmostEqual(sum(a['wrap_deg'] for a in lane['arcs']),330.)
                    self.assertAlmostEqual(math.dist(*lane['tangent_points_mm']),240.)
            for load in r['signed_load_references']:
                self.assertAlmostEqual(sum(load['tensions_N']),2*r['fixed_mean_pretension_N'])
                self.assertAlmostEqual((load['tensions_N'][1]-load['tensions_N'][0])*v['pitch_radius_mm']/1000,load['signed_torque_Nm'])

    def test_fail_closed(self):
        v=copy.deepcopy(self.selected); v['lane_centers_mm']=[-1.,1.]
        self.assertTrue(analyze(v)['blockers'])
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError): export_wrap(v,d)

    def test_invalid_inputs(self):
        for key,value in [('pitch_radius_mm',0),('max_modeled_torque_Nm',-1),('assumed_min_span_tension_N',float('nan')),('distal_force_triangle_N',float('inf'))]:
            v=copy.deepcopy(self.selected); v[key]=value
            with self.assertRaises(ValueError): analyze(v)
        for qs in ([0,0],[float('nan')],[],[151]):
            with self.assertRaises(ValueError): analyze(self.selected,q2_values=qs)

    def test_actual_export(self):
        with tempfile.TemporaryDirectory() as d:
            r=generate(self.report['packages'],self.drive,d)
            self.assertEqual(r['variant_count'],25)
            admissible=[v for v in r['variants'] if not v['blockers']]
            self.assertEqual(len(admissible),20)
            for v in r['variants']:
                self.assertIsNone(v['evidence']['fatigue_life_cycles'])
                self.assertIsNone(v['evidence']['actual_support_capacity_N'])
                if v['blockers']:
                    self.assertIsNone(v['collision_samples'])
                else:
                    self.assertEqual(v['collision_samples']['sample_count'],9 if v['candidate_id']==r['selected_id'] else 3)
                    for p in v['collision_samples']['pairs']:
                        if p['counts'].get('MODEL_CENTERLINE_INSIDE_STOCK'):
                            self.assertIn('intersection_witness_mm',p)
                            self.assertIn('required_fix',p)
            self.assertEqual(set(r['selected_export']),{'-150','0','150'})
            for v in r['selected_export'].values(): self.assertEqual(len(v['mesh_validation']),2)
            self.assertEqual(r['selected_collision_samples']['sample_count'],9)
            self.assertEqual(r['selected_assembly_routing_status'],'BLOCKED_BY_MODEL_INTERSECTION')
            self.assertIsNone(r['selected_collision_samples']['actual_collision_free'])


if __name__=='__main__': unittest.main()
