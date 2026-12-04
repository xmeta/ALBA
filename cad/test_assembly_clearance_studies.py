"""Source-bound population and manifest regression for the next clearance study."""
import copy
import hashlib
import json
import os
from pathlib import Path
import unittest

from assembly_clearance_studies import compare
from assembly_clearance_evidence import validate_cad_identity
from evidence_contract import digest
from assembly_geometry import ROOT


class ClearancePopulationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root=Path(os.environ.get('ALBA_CLEARANCE_EVIDENCE_DIR',str(ROOT/'results')))
        cls.parent=json.loads((root/'cad_assembly_packages.json').read_text(encoding='utf8'))
        cls.intake=json.loads((root/'cad_integrated_design_intake.json').read_text(encoding='utf8'))
        if 'ALBA_CLEARANCE_STAGE_DIR' in os.environ:
            stage=Path(os.environ['ALBA_CLEARANCE_STAGE_DIR'])
            cls.study=json.loads((stage/'clearance_studies.json').read_text(encoding='utf8'))
            cls.cad=stage/'cad'
            cls.manifest=json.loads((stage/'manifest.json').read_text(encoding='utf8'))
        else:
            cls.study=cls.parent['clearance_studies']
            cls.cad=root/'cad_assembly_packages/clearance_studies'
            prefix='clearance_studies/'
            cls.manifest=[dict(m,path=m['path'][len(prefix):]) for m in cls.parent['cad_file_manifest'] if m['path'].startswith(prefix)]

    def test_population_and_manifest(self):
        c=self.study['comparison']; prior=self.parent['mechanism_studies']['comparison']
        self.assertEqual(c['baseline_count'],prior['candidate_count'])
        self.assertEqual(c['observation_count'],prior['observation_count'])
        families=[f for f in ('spur','ilm','belt') if f in self.study]
        self.assertEqual(len(self.study['spur']['layouts']),9)
        self.assertEqual(len(self.study['ilm']['layouts']),2)
        self.assertEqual(len(self.study['belt']['layouts']),1)
        self.assertEqual(c['new_design_count'],sum(len(self.study[f]['layouts']) for f in families))
        self.assertEqual(c['candidate_count'],c['baseline_count']+c['new_design_count'])
        self.assertEqual(len(c['installed_ranking']['unresolved_ids']),c['candidate_count'])
        self.assertFalse(c['release_authority'])
        for family in families:
            for row in self.study[family]['layouts']:
                r=c['studies'][row['candidate_id']]
                self.assertEqual(r['source_digest'],digest(row))
                self.assertEqual(r['observations'],[])
                self.assertTrue(all(v is None for v in r['actual_objective_intervals'].values()))
                self.assertEqual(len(r['stock_only_scenario_comparison']),1 if family=='belt' else 2)
        manifest=self.manifest
        paths={x.relative_to(self.cad).as_posix() for x in self.cad.rglob('*') if x.is_file()}
        self.assertEqual(len(manifest),len(paths))
        self.assertEqual({r['path'] for r in manifest},paths)
        self.assertEqual(len(paths),114)
        diagnostic=self.study['cable_catalogue_diagnostic']
        self.assertEqual(diagnostic['candidate_count'],c['baseline_count'])
        row,=diagnostic['layouts']
        self.assertNotIn(row['candidate_id'],c['studies'])
        self.assertEqual(row['finite_mechanical_observations'],[])
        self.assertEqual(row['actual_feasibility'],'unknown')
        self.assertEqual(len(self.study['cable_support_diagnostic']['layouts']),2)
        for row in self.study['cable_support_diagnostic']['layouts']:
            self.assertNotIn(row['candidate_id'],c['studies'])
            self.assertEqual(row['finite_mechanical_observations'],[])
            self.assertEqual(row['matched_free_route_pair_count'],72)
            self.assertEqual(row['after_full_mechanism_counts'].get('MODEL_CENTERLINE_INSIDE_STOCK',0),0)
            self.assertEqual(sum(s['changed_primitive_pairs']['pair_count'] for s in row['scenarios']),12258)
            self.assertEqual(sum(s['changed_primitive_pairs']['added_counts'].get('MODEL_POSITIVE_VOLUME',0) for s in row['scenarios']),36)
            self.assertEqual(sum(s['changed_primitive_pairs']['new_matched_positive_count'] for s in row['scenarios']),0)
            for s in row['scenarios']:
                a=s['changed_primitive_pairs']
                positive=[p for p in a['pairs'] if p['classification']=='added' and p['after']=='MODEL_POSITIVE_VOLUME']
                self.assertEqual(len(positive),4)
                for p in positive:
                    self.assertTrue(p['pair'][0].endswith('_anchor_bridge'))
                    self.assertEqual(p['pair'][1],p['pair'][0].removesuffix('_anchor_bridge')+'_reaction_plate')
                    self.assertIsNone(p['actual_interference'])
        self.assertFalse(self.study['belt_catalogue_diagnostic']['release_authority'])
        wide,=[r for r in self.study['spur']['layouts'] if r['candidate_id'].endswith(':lower24x6-outboard')]
        w=wide['matched_clearance'];self.assertEqual(w['common_unclassified_positive_after'],0)
        self.assertEqual(w['added_unclassified_positive'],0)
        self.assertEqual(len(wide['cases']),2)
        for case in wide['cases']:
            self.assertEqual(case['holding_frame_sensitivity']['lower_section_mm'],[24.,6.])
            self.assertLess(case['holding_frame_sensitivity']['lower_member_sensitivity_MPa'],45.)
            self.assertIsNone(case['holding_frame_sensitivity']['actual_joint_shear_capacity_N'])
        for row in manifest:
            b=(self.cad/row['path']).read_bytes()
            self.assertEqual(len(b),row['bytes'])
            self.assertEqual(hashlib.sha256(b).hexdigest(),row['sha256'])

    def test_evidence_contract(self):
        c=self.study['comparison']; records=self.study['evidence_contract']['records']
        diagnostics=self.study['cable_catalogue_diagnostic']['layouts']+self.study['cable_support_diagnostic']['layouts']
        self.assertEqual(set(records),set(c['studies'])|{r['candidate_id'] for r in diagnostics})
        self.assertEqual({m['path'] for r in records.values() for m in r['CAD']},{m['path'] for m in self.manifest})
        for cid,r in records.items():
            self.assertEqual(r['candidate_id'],cid)
            self.assertEqual(len(set(r['physical_gate_ids'])),14)
            self.assertFalse(r['procurement_authorized'])
            self.assertFalse(r['manufacturing_authorized'])
            self.assertFalse(r['hardware_motion_authorized'])
            self.assertIsNone(r['actual_static_capacity'])
            self.assertIsNone(r['physical_test_budget_JPY'])
            self.assertEqual(set(r['lot_totals']),{'1','10','100'})
            self.assertEqual(set(r['ancestor_procurement_reference']['ancestor_lots']),{'1','10','100'})
            self.assertTrue(all(q['sent'] is False for q in r['ancestor_procurement_reference']['ancestor_quote_requests']))
            self.assertTrue(all(x['actual_complete_cost_JPY'] is None for x in r['lot_totals'].values()))
            self.assertEqual({q['part'] for q in r['service_RFQs']},{'service:machining','service:assembly','service:inspection','service:logistics'})
            self.assertTrue(all(q['sent'] is False and q['candidate_id']==cid for q in r['service_RFQs']))
            self.assertEqual(len({x['component_id'] for x in r['component_inventory']}),len(r['component_inventory']))
            self.assertTrue(all(q['actual_mass_kg'] is None and set(q['lots'])=={'1','10','100'} for q in r['component_inventory']))
            self.assertTrue(all(s['scenario_id'].startswith(cid+'|') for s in r['scenario_refs']))
            for m in r['CAD']:
                validate_cad_identity(Path(m['path']),(self.cad/m['path']).read_bytes(),cid)
            if cid in c['studies']: self.assertEqual(r['source_digest'],c['studies'][cid]['source_digest'])
            audit=r['transition_audit']
            if audit is not None:
                self.assertTrue(audit['changed_pair_coverage_verified'])
                self.assertGreaterEqual(audit['evaluated_pair_count'],audit['required_affected_pair_count'])
                self.assertIsNone(audit['actual_collision_free'])

    def test_reject_wrong_cad_candidate(self):
        for path, data in ((Path('assembly.obj'),b'# ALBA research envelopes; mm; candidate parent\n'),
                           (Path('assembly.scad'),b'// ALBA research envelopes, mm; candidate parent\n')):
            validate_cad_identity(path,data,'parent')
            with self.assertRaises(ValueError):
                validate_cad_identity(path,data,'child')

    def test_reject_broken_lineage(self):
        studies={k:copy.deepcopy(self.study[k]) for k in ('spur','ilm')}
        studies['spur']['layouts'][0]['parent_candidate_id']='missing-parent'
        with self.assertRaises(ValueError):
            compare(self.parent,self.intake,studies)
        studies={k:copy.deepcopy(self.study[k]) for k in ('spur','ilm')}
        studies['spur']['layouts'][0]['cases'][0]['scenario_id']=studies['spur']['layouts'][0]['cases'][1]['scenario_id']
        with self.assertRaises(ValueError):
            compare(self.parent,self.intake,studies)
        studies={k:copy.deepcopy(self.study[k]) for k in ('spur','ilm')}
        studies['spur']['layouts'][0]['physical_tests'][0]['status']='PASS'
        with self.assertRaises(ValueError):
            compare(self.parent,self.intake,studies)


if __name__=='__main__':
    unittest.main()
