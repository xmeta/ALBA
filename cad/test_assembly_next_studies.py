"""Regression against the actual source-bound assembly report."""
import copy
import hashlib
import json
import math
import unittest

from assembly_geometry import ROOT
from assembly_next_studies import shifted_cable
from assembly_ilm_mount_dynamics import mount_rows, retention
from envelope import load_model
import tomllib


class NextStudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=json.loads((ROOT/'results/cad_assembly_packages.json').read_text(encoding='utf-8'))
        cls.study=cls.report['next_design_studies']
        cls.directory=ROOT/'results/cad_assembly_packages/next_studies'

    def check_files(self, folder, meta):
        for row in meta['files'].values():
            self.assertEqual(hashlib.sha256((folder/row['path']).read_bytes()).hexdigest(),row['sha256'])

    def test_routing(self):
        rows=self.study['cable']['layouts']
        self.assertEqual([x['axial_offset_mm'] for x in rows],[-60.,-45.,-30.,30.,45.,60.])
        self.assertTrue(all(len(x['removed_baseline_witness_parts'])==4 for x in rows))
        self.assertEqual([x['axial_offset_mm'] for x in rows if not x['remaining_centerline_intersection_parts']],[-30.,60.])
        for x in rows:
            self.assertEqual(x['collision_samples']['sample_count'],9)
            self.assertEqual(len(x['terminal_snapshots']),9)
            self.assertIsNone(x['actual_collision_free'])
            self.assertIsNone(x['actual_support_capacity'])
            self.assertFalse(x['included_in_common_comparison'])
            self.assertEqual(len(x['anchors']),12)
            folder=self.directory/'cable'/('offset_'+str(int(x['axial_offset_mm'])))
            self.check_files(folder/'assembly',x['assembly_CAD'])
            for q,m in x['wrapped_CAD'].items():
                for name,digest in m['files'].items():
                    self.assertEqual(hashlib.sha256((folder/('wrap_'+q)/name).read_bytes()).hexdigest(),digest)
            for row in x['terminal_snapshots']:
                self.assertEqual(len(row['rope_terminal_pairs']),16)
                self.assertTrue(all(p['actual_interference'] is None for p in row['rope_terminal_pairs']))
                if row['CAD']:
                    self.check_files(folder/('terminal_'+str(int(row['q2_deg']))),row['CAD'])
                    self.assertTrue(any(k.startswith('route_base_') for k in row['CAD']['mesh']))
            for load in x['route']['signed_load_references']:
                self.assertAlmostEqual(load['sum_N'],2*x['route']['fixed_mean_pretension_N'])
            for sample in x['route']['samples']:
                self.assertAlmostEqual(sample['lanes'][0]['length_mm'],sample['lanes'][1]['length_mm'])
        seed=next(p for p in self.report['packages'] if p['architecture']=='cable')
        src=next(v for v in self.report['drive_improvements']['cable_variants']
                 if v['id']==self.study['cable']['parent_candidate_id'])
        for bad in (True,float('nan'),float('inf'),101):
            with self.assertRaises(ValueError): shifted_cable(seed,src,bad)

    def test_ilm_replacement(self):
        study=self.study['ilm']; rows=study['cases']
        self.assertEqual(len(rows),2)
        self.assertTrue(all(not r['scenario_id'].endswith('0.15') for r in rows))
        for row in rows:
            self.assertAlmostEqual(sum(r['mass_kg'] for r in row['removed_allowances']),.02)
            self.assertAlmostEqual(sum(r['mass_kg'] for r in row['added_stock']),.3701794544074087)
            self.assertAlmostEqual(row['after_common']['moving_allocation_kg']-row['before_common']['moving_allocation_kg'],.3501794544074087)
            self.assertAlmostEqual(sum(r['mass_kg'] for r in row['mass_ledger']),row['after_common']['moving_allocation_kg'])
            self.assertEqual(len(row['electrical_sensitivity']['scenarios']),6)
            self.assertEqual(row['distal_support_force_reference']['stop_count'],192)
            with (ROOT/'config/nominal.toml').open('rb') as h: cfg=tomllib.load(h)
            self.assertEqual(row['retention_after'],retention(*row['modeled_link_mass_com_inertia'],row['modeled_metrics'],cfg))
            self.assertGreater(row['retention_after']['payload_cases'][-1]['static_relative_shoulder_hold_Nm'],
                               row['retention_before']['payload_cases'][-1]['static_relative_shoulder_hold_Nm'])
            self.assertIsNone(row['actual_retention_capacity'])
            self.assertEqual(row['actual_feasibility'],'unknown')
        mount=next(v['mount_study'] for v in self.report['improved_cad']['variants'] if 'mount_study' in v)
        case=self.report['drive_improvements']['direct_large_motor_sensitivity']['cases'][1]
        bad=copy.deepcopy(mount); bad['stock_mass_references'][0]['assumed_stock_mass_kg']+=1.
        model=load_model(ROOT/'config/nominal.toml')
        with self.assertRaises(ValueError): mount_rows(case,bad,model)
        bad=copy.deepcopy(case); bad['mass_ledger'].append(bad['mass_ledger'][-1])
        with self.assertRaises(ValueError): mount_rows(bad,mount,model)
        self.assertFalse(study['included_in_common_comparison'])
        self.assertIsNone(study['actual_complete_cost_JPY'])
        self.assertEqual(self.report['combined_installed_comparison']['candidate_count'],822)
        self.assertFalse(self.study['release_authority'])

    def test_augmented_comparison(self):
        c=self.study['comparison']
        self.assertEqual(c['baseline_count'],822)
        self.assertEqual(c['study_count'],19)
        self.assertEqual(c['candidate_count'],841)
        self.assertEqual(c['observation_count'],837)
        self.assertEqual(len(c['installed_ranking']['unresolved_ids']),841)
        self.assertEqual(c['installed_ranking']['proven_nondominated_ids'],[])
        self.assertTrue(all(s['actual_feasibility']=='unknown' for s in c['studies'].values()))

    def test_manifest(self):
        root=self.directory.parent
        manifest=self.report['cad_file_manifest']
        files={p.relative_to(root).as_posix():p for p in root.rglob('*') if p.is_file()}
        self.assertEqual(set(files),{r['path'] for r in manifest})
        self.assertEqual(len(files),len(manifest))
        for r in manifest:
            data=files[r['path']].read_bytes()
            self.assertEqual(len(data),r['bytes'])
            self.assertEqual(hashlib.sha256(data).hexdigest(),r['sha256'])


if __name__=='__main__': unittest.main()
