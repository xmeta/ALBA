import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from assembly_packages import generate, select, compare_robust, load_sources, ROOT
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
