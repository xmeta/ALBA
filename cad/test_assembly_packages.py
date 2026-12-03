import copy
import hashlib
import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from assembly_packages import generate, select, compare_robust, load_sources, publish, ROOT
from integrated_design_intake import report
from test_integrated_design_intake import fixture
from transmission_evidence_ledger import read_json


class AssemblyPackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        f, p = fixture()
        cls.intake = report(f, p, (ROOT/'config/nominal.toml').read_bytes())
        cls.market = read_json(ROOT/'cad/assembly_market_observations.json')

    def test_population_selection_and_robust_unknown(self):
        seeds = select(self.intake)
        self.assertEqual({c['architecture'] for c, _ in seeds}, {'belt','cable','direct','spur'})
        self.assertTrue(all(c['id']==min(ties) and c['architecture_front'] for c,ties in seeds))
        r = compare_robust(self.intake)['ranking']
        self.assertEqual(len(r['unresolved_ids']),792)
        self.assertEqual(len(r['unknown_feasibility_ids']),792)
        self.assertEqual(r['certainly_dominated_ids'],[])
        self.assertEqual(r['proven_nondominated_ids'],[])
        self.assertFalse(r['release_authority'])
        broken = copy.deepcopy(self.intake)
        broken['profiles']['belt']['axis_extreme_ids']['moving_allocation_kg'] = ['missing']
        with self.assertRaises(ValueError):
            select(broken)

    def test_publication_ownership_and_rollback(self):
        import os
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); cad=root/'cad'; report_path=root/'report.json'
            cad.mkdir(); sentinel=cad/'keep.txt'; sentinel.write_text('unrelated')
            with self.assertRaises(ValueError):
                publish(None,None,cad,report_path,None,None)
            self.assertEqual(sentinel.read_text(),'unrelated')
            with self.assertRaises(ValueError):
                publish(None,None,ROOT,report_path,None,None)
            with self.assertRaises(ValueError):
                publish(None,None,cad,cad/'report.json',None,None)
            with self.assertRaises(ValueError):
                publish(None,None,cad,root,None,None)
            # Establish a manifest-bound previous tree, then inject a
            # report publication error after the new CAD rename.
            sentinel.unlink()
            old=cad/'assembly.obj'; old.write_bytes(b'old')
            prior=dict(study_version='alba-assembly-packages-v1',packages=[],
                cad_file_manifest=[dict(path='assembly.obj',bytes=3,sha256=hashlib.sha256(b'old').hexdigest())])
            report_path.write_text(json.dumps(prior),encoding='utf-8')
            before=report_path.read_bytes()
            def fake_generate(i,m,d,s,o):
                d.mkdir(); (d/'assembly.obj').write_bytes(b'new')
                return dict(prior,cad_file_manifest=[dict(path='assembly.obj',bytes=3,sha256=hashlib.sha256(b'new').hexdigest())])
            real_replace=os.replace
            def fail_report(src,dst):
                if Path(dst)==report_path: raise OSError('injected report publication failure')
                return real_replace(src,dst)
            with patch('assembly_packages.generate',side_effect=fake_generate):
                with patch('assembly_packages.os.replace',side_effect=fail_report):
                    with self.assertRaises(OSError):
                        publish(None,None,cad,report_path,None,None)
                self.assertEqual(old.read_bytes(),b'old')
                self.assertEqual(report_path.read_bytes(),before)
                publish(None,None,cad,report_path,None,None)
                self.assertEqual(old.read_bytes(),b'new')
            self.assertEqual(list(root.glob('.alba-cad-stage-*')),[])

    def test_four_assembly_exports(self):
        intake = copy.deepcopy(self.intake)
        by = {c['id']:c for c in intake['candidates']}
        tails = {'belt':['G_tip_compact'], 'cable':[2.,2.],
                 'direct':[.25,.5,45.], 'catalogue-ro':['ro80-lite','upper'],
                 'webbed-spur':['ro80-lite',3,6.,2.]}
        # Synthetic schema fixture, not an ALBA candidate result.
        for c,_ in select(intake):
            by[c['id']]['source_identity'] = ['fixture-case','balanced',*tails[c['kind']]]
        with tempfile.TemporaryDirectory() as d:
            r = generate(intake,self.market,d)
            self.assertEqual(len(r['packages']),4)
            self.assertEqual(r['completed_manufacturing_CAD_count'],0)
            self.assertEqual(r['complete_BOM_count'],0)
            self.assertEqual(r['full_cost_front_ids'],[])
            for p in r['packages']:
                self.assertEqual(p['assessment']['candidate_id'],p['candidate_id'])
                self.assertEqual(set(p['mesh_validation']),{c['id'] for c in p['geometry']['components']})
                for kind, file in p['cad_files'].items():
                    self.assertEqual(hashlib.sha256((Path(d)/file['path']).read_bytes()).hexdigest(),file['sha256'])
                self.assertTrue(all(g['status']=='OPEN' for g in p['assessment']['physical_tests']))
                self.assertIsNone(p['assessment']['actual_complete_cost_JPY'])
            self.assertEqual(r,generate(intake,self.market,d))

    def test_real_generated_package(self):
        load = lambda n: read_json(ROOT/'results'/n)
        intake = load('cad_integrated_design_intake.json')
        expected = load('cad_assembly_packages.json')
        sources = load_sources(intake,ROOT/'results')
        observations=read_json(ROOT/'bom/integrated_procurement_observations.json')
        with tempfile.TemporaryDirectory() as d:
            r = generate(intake,self.market,d,sources,observations)
            self.assertEqual(json.loads(json.dumps(r)),expected)
        self.assertEqual({p['candidate_id'] for p in expected['packages']},{c['id'] for c,_ in select(intake)})
        self.assertEqual(expected['candidate_count'],792)
        improvements=expected['improved_cad']
        ledger=expected['improved_comparison']['ledger']
        self.assertEqual(improvements['variant_count'],6)
        self.assertEqual(len(ledger),35)
        self.assertEqual(expected['improved_comparison']['scenario_count'],41)
        self.assertEqual(set(expected['improved_comparison']['ranking']['unresolved_ids']),set(ledger))
        combined=expected['combined_installed_comparison']
        original={c['id'] for c in intake['candidates']}
        self.assertEqual(combined['original_candidate_count'],792)
        self.assertEqual(combined['candidate_count'],822)
        self.assertEqual(set(combined['added_candidate_ids']),set(ledger)-original)
        self.assertEqual(set(combined['ranking']['unresolved_ids']),original|set(ledger))
        self.assertEqual(combined['ranking']['proven_nondominated_ids'],[])
        self.assertFalse(combined['ranking']['release_authority'])
        for v in improvements['variants']:
            row=ledger[v['candidate_id']]
            self.assertEqual(row['source_digest'],v['geometry']['variant_source_sha256'])
            self.assertEqual(v['narrow_phase']['pose_count'],49)
            self.assertIsNone(v['narrow_phase']['actual_collision_free'])
            self.assertEqual(len(row['physical_tests']),14)
            self.assertTrue(all(x['status']=='OPEN' for x in row['physical_tests']))
            for file in [*v['cad_files'].values(),*(f for files in v['pose_cad_files'].values() for f in files.values())]:
                data=(ROOT/'results/cad_assembly_packages/improved'/v['relative_folder']/file['path']).read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(),file['sha256'])
        comparison=expected['assumption_comparison']
        self.assertEqual(comparison['all_candidate_count'],792)
        self.assertEqual(comparison['scenario_count'],12)
        self.assertTrue(all(x['candidate_count']==792 and x['front_ids']
                            for x in comparison['all_candidate_scenarios']))
        self.assertEqual(comparison['actual_installed_front_ids'],[])
        self.assertEqual(comparison['physical_feasibility'],'unknown')
        self.assertFalse(comparison['release_authority'])
        self.assertEqual(len(comparison['seed_comparison_rows']),4)
        self.assertEqual(set(comparison['seed_finite_interval_ranking']['feasible_ids']),
                         {p['candidate_id'] for p in expected['packages']})
        self.assertEqual(len(expected['robust_comparison']['ranking']['unresolved_ids']),792)
        for p in expected['packages']:
            self.assertEqual(p['narrow_phase']['pose_count'],49)
            self.assertIsNone(p['narrow_phase']['actual_collision_free'])
            self.assertTrue(all(p['geometry']['source_geometry_matches'].values()))
            clearance=p['sampled_clearance']
            self.assertEqual(clearance['pose_count'],99)
            self.assertIsNone(clearance['actual_collision_free'])
            self.assertEqual(clearance['pair_count'],len(clearance['pairs']))
            self.assertTrue(all(sum(x[k] for k in ('separated_samples','contact_possible_samples','overlap_possible_samples'))==99 for x in clearance['pairs']))
            ready=p['manufacturing_readiness']
            interfaces=p['nominal_interfaces']
            self.assertEqual(interfaces['check_count'],22)
            self.assertTrue(all(x['nominal_contact_only'] and x['worst_case_fit_interval_mm'] is None
                                and not x['actual_fit_verified'] for x in interfaces['checks']))
            self.assertTrue(ready['source_ledger_coverage_verified'])
            self.assertTrue(all(v['complete_cost_JPY'] is None for v in ready['lot_requirements'].values()))
            self.assertEqual(len(ready['physical_tests']),14)
            self.assertTrue(all(g['status']=='OPEN' for g in ready['physical_tests']))
            self.assertEqual(set(p['folded_mesh_validation']),set(p['mesh_validation']))
            for file in [*p['cad_files'].values(),*p['folded_cad_files'].values()]:
                data=(ROOT/'results/cad_assembly_packages'/file['path']).read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(),file['sha256'])


if __name__=='__main__':
    unittest.main()
