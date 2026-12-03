"""Regression checks on the actual generated drive study, not hardware tests."""
import hashlib
import copy
import math
import unittest
from pathlib import Path
from assembly_packages import ROOT
from transmission_evidence_ledger import read_json
from assembly_drive_improvements import TARGET, validate_cable_observations


class DriveStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=read_json(ROOT/'results/cad_assembly_packages.json')
        cls.d=cls.report['drive_improvements']

    def test_cable(self):
        d=self.d; rows=d['cable_variants']
        self.assertEqual(len(rows),25)
        self.assertEqual(len({v['id'] for v in rows}),25)
        self.assertEqual(len(d['cable_installed_comparison']['unresolved_ids']),25)
        eligible=[]
        for v in rows:
            self.assertEqual(v['load_conditions'],194)
            self.assertEqual(len(v['stiffness_scenarios']),6)
            self.assertAlmostEqual(v['modeled_cable_mass_kg'],v['total_cable_length_m']*v['stock']['mass_kg_per_m'])
            self.assertAlmostEqual(v['modeled_moving_mass_kg'],sum(r['mass_kg'] for r in v['mass_ledger']))
            self.assertAlmostEqual(v['high_span_tension_N']-v['assumed_min_span_tension_N'],v['max_modeled_torque_Nm']/(v['pitch_radius_mm']/1000))
            self.assertAlmostEqual(v['fixed_mean_pretension_reference_N']*2,v['modeled_drum_radial_tension_sum_N'])
            self.assertEqual(v['common_comparison_detail']['matched_cycle_count'],24)
            self.assertEqual(v['common_comparison_detail']['stop_count'],192)
            for s in v['stiffness_scenarios']:
                self.assertAlmostEqual(s['combined_K_Nm_rad'],1/(1/s['rope_only_K_Nm_rad']+1/s['other_series_K_Nm_rad_assumption']))
                self.assertEqual(s['reference_met'],s['combined_K_Nm_rad']>=TARGET)
            self.assertIsNone(v['actual_EA'])
            self.assertIsNone(v['full_cost_JPY'])
            self.assertEqual(v['actual_feasibility'],'unknown')
            if v['diameter_guidance_met'] and v['modeled_lane_geometry_screen'] and v['all_scenario_stiffness_reference_met']:
                eligible.append(v)
        self.assertTrue(eligible)
        self.assertEqual(d['cable_selected_id'],min(eligible,key=lambda v:(v['modeled_moving_mass_kg'],v['id']))['id'])

    def test_cable_observation_contract(self):
        src=read_json(ROOT/'bom/cable_catalogue_leads.json')
        validate_cable_observations(src)
        for key,value in [('sku','wrong'),('diameter_mm',3),('mass_kg_per_m',float('nan')),('minimum_breaking_force_N',100)]:
            bad=copy.deepcopy(src)
            bad['observations'][0][key]=value
            with self.assertRaises(ValueError):
                validate_cable_observations(bad)
        bad=copy.deepcopy(src)
        bad['actual_EA']=1
        with self.assertRaises(ValueError):
            validate_cable_observations(bad)

    def test_spur(self):
        d=self.d; rows=d['spur_alternatives']
        selected=min((x for x in rows if x['scalar_reference_met']),key=lambda v:(v['modeled_moving_mass_kg'],v['id']))
        self.assertEqual(selected['id'],d['spur_selected_id'])
        support=d['spur_supported_reselection']
        self.assertEqual(support['parent_candidate_id'],selected['id'])
        self.assertEqual(len(support['layouts']),4)
        for l in support['layouts']:
            self.assertEqual(len(l['scenarios']),2)
            self.assertEqual(l['physical_feasibility'],'unknown')
            for s in l['scenarios']:
                self.assertAlmostEqual(s['modeled_metrics']['moving_allocation_kg'],sum(r['mass_kg'] for r in s['mass_ledger']))
                self.assertIsNone(s['bearing_references']['near']['actual_capacity'])
        self.assertIsNone(support['actual_installed_capacity'])

    def test_direct(self):
        d=self.d['direct_large_motor_sensitivity']
        self.assertEqual(len(d['cases']),3)
        for v in d['cases']:
            self.assertAlmostEqual(v['copper_loss_20C_reference_W'],.75*d['terminal_resistance_ohm_20C']*v['matched_cycle_current_amplitude_rms_reference_A']**2)
            self.assertIsNone(v['actual_winding_temperature_C'])
            self.assertFalse(v['scalar_reference']['actual_drive_qualified'])
            self.assertAlmostEqual(v['modeled_moving_mass_kg'],sum(x['mass_kg'] for x in v['mass_ledger']))
            self.assertEqual(v['common_comparison_detail']['matched_cycle_count'],24)
            self.assertEqual(v['common_comparison_detail']['stop_count'],192)
        self.assertIsNone(d['actual_thermal_path'])

    def test_artifacts_and_safety(self):
        d=self.d
        for k,folder in [('cable_preview','cable_study'),('spur_preview','spur_study')]:
            p=d[k]
            self.assertEqual(set(p['mesh_validation']),{x['id'] for x in p['geometry']['components']})
            for f in p['cad_files'].values():
                self.assertEqual(hashlib.sha256((ROOT/'results/cad_assembly_packages'/folder/f['path']).read_bytes()).hexdigest(),f['sha256'])
        self.assertEqual(d['physical_gates'],'OPEN')
        self.assertFalse(d['hardware_motion_authorized'])
        self.assertEqual(d['actual_qualified_ids'],[])
        self.assertIsNone(d['actual_complete_cost_JPY'])
        self.assertEqual(len(self.report['robust_comparison']['ranking']['unresolved_ids']),792)
        for v in d['proposed_motor_lots'].values():
            for n,s in v['lots'].items():
                self.assertEqual(s['required_kits'],int(n)*v['quantity_per_robot'])
                self.assertIsNone(s['actual_quote_JPY'])


if __name__=='__main__':
    unittest.main()
