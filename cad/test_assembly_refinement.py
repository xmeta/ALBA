"""Real-report regression for the local corrections and finite comparison."""
import copy
import hashlib
import json
import unittest
from assembly_geometry import ROOT
from assembly_refinement import ilm_partition, ilm_electrical, SEPARATED, POSITIVE


class RefinementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=json.loads((ROOT/'results/cad_assembly_packages.json').read_text(encoding='utf-8'))

    def test_ilm_partition_and_electrical(self):
        d=self.r['drive_improvements']['direct_large_motor_sensitivity']
        self.assertEqual([c['rotor_partition_check']['necessary_condition_met'] for c in d['cases']],[False,True,True])
        for c in d['cases']:
            check=ilm_partition(d['motor'],c['rotor_fraction_assumption'])
            self.assertEqual(check,c['rotor_partition_check'])
            e=ilm_electrical(c['modeled_metrics'],check)
            self.assertEqual(e,c['electrical_sensitivity'])
            self.assertEqual(len(e['scenarios']),6)
            self.assertIsNone(e['actual_thermal_capacity'])
            self.assertGreater(e['scenarios'][-1]['matched_copper_loss_W'],e['scenarios'][1]['matched_copper_loss_W'])
        m=copy.deepcopy(d['motor']);m['sku']='delta'
        with self.assertRaises(ValueError): ilm_partition(m,.2)

    def test_local_corrections(self):
        variants=self.r['improved_cad']['variants']
        count=0
        for v in variants:
            g=v['geometry'];changes=g['placement_corrections']
            for c in changes:
                for p in c['neutral_pose_pair_checks']:
                    self.assertEqual(p['before'],POSITIVE)
                    self.assertEqual(p['after'],SEPARATED)
                    records=[r for r in v['narrow_phase']['observed_pairs'] if set(r['pair'])==set(p['pair'])]
                    self.assertTrue(all(not r['counts'].get(POSITIVE,0) for r in records))
                    count+=1
                self.assertIsNone(c['actual_mount'])
            if 'motor_gap_mm' in g['variant_dimensions']:
                self.assertEqual(v['nominal_interfaces']['check_count'],29)
                self.assertTrue(all(not r['actual_fit_verified'] for r in v['nominal_interfaces']['checks']))
                for reaction in g['support_load_path']['reaction_cases']:
                    self.assertAlmostEqual(reaction['force_balance_residual_N'],0.)
                    self.assertAlmostEqual(reaction['moment_balance_residual_Nmm'],0.)
                self.assertFalse(g['support_load_path']['actual_load_path_verified'])
            if 'mount_reference' in g:
                mount=v['mount_study']
                self.assertFalse(mount['included_in_common_dynamics'])
                self.assertFalse(mount['actual_mass_match_verified'])
                self.assertGreater(mount['stock_mass_total_kg'],max(mount['existing_interface_allowances_kg']))
                self.assertIsNone(mount['actual_fit'])
                self.assertGreater(mount['sleeve_to_existing_output_radial_gap_mm'],0)
                for f in mount['cad_files'].values():
                    path=ROOT/'results/cad_assembly_packages/improved'/v['relative_folder']/'mount_study'/f['path']
                    self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),f['sha256'])
            self.assertIsNone(v['narrow_phase']['actual_collision_free'])
        self.assertEqual(count,17)

    def test_integrated_evidence(self):
        r=self.r; m=r['combined_finite_mechanical_comparison']
        self.assertEqual(m['candidate_count'],822)
        self.assertEqual(m['scenario_count'],827)
        self.assertEqual([x['scenario_id'] for x in m['rejected_model_scenarios']],['rotor_fraction=0.15'])
        self.assertEqual(m['installed_front_ids'],[])
        self.assertEqual(len(r['combined_installed_comparison']['ranking']['unresolved_ids']),822)
        self.assertEqual(r['detail_evidence']['candidate_count'],35)
        self.assertEqual(r['cable_routing']['variant_count'],25)
        for q,e in r['cable_routing']['selected_export'].items():
            for name,h in e['files'].items():
                path=ROOT/'results/cad_assembly_packages/routing'/('q2_'+q)/name
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),h)
        self.assertEqual(r['physical_gates'],'OPEN')
        self.assertFalse(r['hardware_motion_authorized'])


if __name__=='__main__': unittest.main()
