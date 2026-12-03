import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from assembly_packages import generate, select, compare_robust, bind_sources, ROOT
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
        sources = bind_sources(intake, load('cad_four_architecture_front.json'),
                               load('cad_harmonized_mechanical_front.json'),
                               dict(integrated=load('cad_integrated_link_allocations.json'),
                                    belt=load('cad_evidence_mass_tip.json'),
                                    cable=load('cad_tendon_drive_concept.json'),
                                    direct=load('cad_direct_drive_reference.json'),
                                    catalogue=load('cad_motor_catalogue_reference.json'),
                                    spur=load('cad_webbed_spur_reference.json')),
                               read_json(ROOT/'bom/motor_catalogue_observations.json'))
        with tempfile.TemporaryDirectory() as d:
            r = generate(intake,self.market,d,sources)
            self.assertEqual(json.loads(json.dumps(r)),expected)
        self.assertEqual({p['candidate_id'] for p in expected['packages']},{c['id'] for c,_ in select(intake)})
        self.assertEqual(expected['candidate_count'],792)
        for p in expected['packages']:
            self.assertTrue(all(p['geometry']['source_geometry_matches'].values()))
            for file in p['cad_files'].values():
                data=(ROOT/'results/cad_assembly_packages'/file['path']).read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(),file['sha256'])


if __name__=='__main__':
    unittest.main()
