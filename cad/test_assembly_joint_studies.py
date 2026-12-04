"""Canonical report tests for the next-stage joint hypotheses."""
import copy
import hashlib
import json
import math
import unittest
from pathlib import Path
from assembly_packages import ROOT
from assembly_joint_studies import compare, parents_and_population
from assembly_joint_frame_refinement import box_joint
from assembly_clearance_evidence import validate_cad_identity
from evidence_contract import digest
from assembly_narrow_phase import POSITIVE


class JointStudiesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d=ROOT/'results'; cls.root=d/'cad_assembly_packages'/'joint_studies'
        cls.report=json.loads((d/'cad_assembly_packages.json').read_text(encoding='utf8'))
        cls.intake=json.loads((d/'cad_integrated_design_intake.json').read_text(encoding='utf8'))
        cls.study=cls.report['joint_studies']; cls.parents,cls.population=parents_and_population(cls.report,cls.intake)

    def test_population_and_scenarios(self):
        s=self.study; c=s['comparison']; self.assertEqual(c['baseline_count'],877)
        self.assertEqual(c['candidate_count'],881); self.assertEqual(c['new_design_count'],4)
        self.assertEqual(c['observation_count'],841)
        self.assertEqual(len(c['ranking']['certainly_dominated_ids']),827)
        self.assertEqual(len(c['ranking']['unresolved_ids']),54)
        self.assertEqual(c['ranking']['proven_nondominated_ids'],[])
        self.assertEqual(len(c['installed_ranking']['unresolved_ids']),881)
        self.assertEqual(sum(len(x['stock_only_scenario_comparison']) for x in c['studies'].values()),7)
        self.assertTrue(all(x['observations']==[] and all(v is None for v in x['actual_objective_intervals'].values()) for x in c['studies'].values()))
        for family in ('spur','ilm','belt'):
            for row in s[family]['layouts']:
                self.assertEqual(row['parent_source_digest'],digest(self.parents[row['parent_candidate_id']]))
                for case in row.get('cases',[row]):
                    self.assertEqual(case['common_comparison_detail']['matched_cycle_count'],24)
                    self.assertEqual(case['common_comparison_detail']['stop_count'],192)
                    after=case.get('stock_only_common_metrics',case.get('after_common'))
                    self.assertTrue(math.isclose(sum(x['mass_kg'] for x in case['mass_ledger']),after['moving_allocation_kg'],abs_tol=1e-10))

    def test_changed_geometry(self):
        s=self.study
        def positive(m,side):return sum((p[side] or {}).get('counts',{}).get(POSITIVE,0) for p in m['pairs'])
        row,=s['spur']['layouts']; m=row['matched_clearance']
        self.assertEqual(m['pose_count'],31)
        self.assertEqual((positive(m,'before'),positive(m,'after')),(372,0))
        self.assertEqual(len(row['joint_geometry']),8)
        self.assertTrue(all(x['before']['intersection_volume_mm3']>0 and x['after']['intersection_volume_mm3']==0 and x['after']['nominal_face_area_mm2']>0 and x['after']['actual_contact_area_mm2'] is None for x in row['joint_geometry']))
        self.assertAlmostEqual(row['cases'][0]['stock_only_common_metrics']['moving_allocation_kg'],2.296699058421231)
        for row in s['ilm']['layouts']:
            self.assertEqual(row['excluded_rotor_fraction'],.15)
            self.assertEqual({c['rotor_fraction_assumption'] for c in row['cases']},{.2,.25})
            self.assertEqual(row['support_geometry']['standoff_outer_diameter_mm'],9.)
            for c in row['cases']:
                a,b=[x for x in c['standoff_sensitivity'] if x['assumed_E_MPa']==70000.]
                self.assertLess(b['cantilever_deflection_mm'],a['cantilever_deflection_mm'])
                self.assertIsNone(b['actual_strength'])
        row,=s['belt']['layouts']; m=row['matched_clearance']
        self.assertEqual((positive(m,'before'),positive(m,'after')),(75,0))
        self.assertEqual(len(row['spring_sensitivity']),54)
        self.assertEqual(row['nominal_release_geometry']['spring_space_mm'],10.)
        self.assertTrue(all(x['actual_spring_solid_height_mm'] is None and x['actual_release_force_N'] is None for x in row['spring_sensitivity']))
        for family in ('spur','ilm','belt'):
            for row in s[family]['layouts']:
                m=row['matched_clearance']; self.assertEqual(m['common_unclassified_positive_after'],0)
                self.assertEqual(m['added_unclassified_positive'],0)
                self.assertTrue(set(map(tuple,self.parents[row['parent_candidate_id']]['matched_clearance']['poses_deg']))<=set(map(tuple,m['poses_deg'])))
                self.assertEqual(len(row['pose_CAD']),2)

    def test_contract_and_manifest(self):
        s=self.study; records=s['evidence_contract']['records']; diag=s['cable_joint_diagnostic']['layouts']
        self.assertEqual(set(records),set(s['comparison']['studies'])|{x['candidate_id'] for x in diag})
        actual={p.relative_to(self.root).as_posix() for p in self.root.rglob('*') if p.is_file()}
        bound={m['path'] for r in records.values() for m in r['CAD']}
        self.assertEqual(actual,bound)
        manifest={m['path'].removeprefix('joint_studies/'):m for m in self.report['cad_file_manifest'] if m['path'].startswith('joint_studies/')}
        self.assertEqual(set(manifest),actual)
        for cid,r in records.items():
            self.assertEqual(len(set(r['physical_gate_ids'])),14)
            self.assertFalse(r['procurement_authorized']); self.assertFalse(r['manufacturing_authorized']); self.assertFalse(r['hardware_motion_authorized'])
            self.assertIsNone(r['actual_static_capacity']); self.assertIsNone(r['physical_test_budget_JPY'])
            self.assertTrue(all(x['actual_complete_cost_JPY'] is None for x in r['lot_totals'].values()))
            self.assertTrue(all(q['sent'] is False for q in r['component_RFQs']+r['service_RFQs']))
            for m in r['CAD']:
                b=(self.root/m['path']).read_bytes(); self.assertEqual(hashlib.sha256(b).hexdigest(),m['sha256']);self.assertEqual(len(b),manifest[m['path']]['bytes']);self.assertEqual(m['sha256'],manifest[m['path']]['sha256']);validate_cad_identity(Path(m['path']),b,cid)
        for row in diag:
            self.assertEqual(row['finite_mechanical_observations'],[])
            self.assertEqual(row['matched_free_route_pair_count'],72)
            self.assertEqual(row['after_free_route_counts'].get('MODEL_CENTERLINE_INSIDE_STOCK',0),0)
            self.assertIsNone(row['actual_capacity_N'])
            self.assertEqual(len(records[row['candidate_id']]['nominal_bracket_blank_groups']),4)
            self.assertEqual(records[row['candidate_id']]['nominal_bracket_lots']['100']['assumed_blank_count'],400)
            self.assertEqual(row['before_free_route_counts'],row['after_free_route_counts'])
            if row['diagnostic_kind']=='union_partition':
                self.assertEqual(row['targeted_positive_before'],36)
                self.assertEqual(row['targeted_positive_after'],0)
                self.assertEqual(row['matched_exact_counts']['before'][POSITIVE],36)
                self.assertEqual(row['matched_exact_counts']['after'].get(POSITIVE,0),0)
                self.assertEqual(row['added_pair_count']+row['removed_pair_count'],0)
            else:
                self.assertEqual(row['diagnostic_kind'],'square_aperture_seat')
                self.assertEqual(row['diagnostic_disposition'],'REJECTED_UNQUALIFIED_SEAT')
                self.assertIsNone(row['targeted_positive_after'])
                self.assertEqual(row['removed_counts'][POSITIVE],36)
                self.assertEqual(row['added_counts'].get(POSITIVE,0),0)

    def test_fail_closed(self):
        s={k:copy.deepcopy(self.study[k]) for k in ('spur','ilm','belt')}
        s['spur']['layouts'][0]['parent_source_digest']='bad'
        with self.assertRaises(ValueError):compare(self.report,self.intake,s)
        s={k:copy.deepcopy(self.study[k]) for k in ('spur','ilm','belt')}
        s['ilm']['layouts'][0]['cases'][0]['source_case_digest']='bad'
        with self.assertRaises(ValueError):compare(self.report,self.intake,s)
        s={k:copy.deepcopy(self.study[k]) for k in ('spur','ilm','belt')}
        s['belt']['layouts'][0]['physical_tests'][0]['status']='PASS'
        with self.assertRaises(ValueError):compare(self.report,self.intake,s)
        a=dict(shape='box',attachment_group='upper',rotation_z_deg=0.,dimensions_mm=[10.,10.,10.],reference_center_mm=[0.,0.,0.])
        b=dict(a,dimensions_mm=[2.,2.,2.]); self.assertEqual(box_joint(a,b)['intersection_volume_mm3'],8.)
        b['attachment_group']='fore'
        with self.assertRaises(ValueError):box_joint(a,b)


if __name__=='__main__':unittest.main()
