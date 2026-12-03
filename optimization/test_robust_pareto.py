import copy
import unittest

from robust_pareto import ISSUE_GROUPS, coverage, objective_relation, rank, scenario_fronts


class RobustTests(unittest.TestCase):
    def setUp(self):
        self.p = dict(id='fixture', evidence_level='model-v1', objectives={'mass': 'min', 'margin': 'max'})

    def c(self, cid, mass, margin, state='feasible', level='model-v1'):
        return dict(id=cid, profile='fixture', evidence_level=level, feasibility=state,
                    intervals=dict(mass=mass, margin=margin),
                    physical_issue_groups={k: 'OPEN' for k in ISSUE_GROUPS})

    def test_feasibility_cross(self):
        b = self.c('b', [2, 3], [1, 2])
        for state, expected in [('feasible', 'certainly_dominated_ids'),
                                ('unknown', 'unresolved_ids'),
                                ('infeasible', 'proven_nondominated_ids')]:
            with self.subTest(state=state):
                a = self.c('a', [1, 2], [3, 4], state)
                r = rank(self.p, [a, b])
                self.assertIn('b', r[expected])
                self.assertEqual(r['dominated_by'].get('b'), ['a'] if state == 'feasible' else None)
                self.assertFalse(r['release_authority'])
                self.assertEqual(r, rank(self.p, [b, a]))

    def test_unknown_competitor_cannot_dominate(self):
        a = self.c('a', [3, 4], [0, 1], 'unknown')
        b = self.c('b', [1, 2], [2, 3])
        self.assertEqual(rank(self.p, [a, b])['proven_nondominated_ids'], ['b'])

    def test_physical_fail_overrides_feasible(self):
        a = self.c('a', [0, 0], [4, 4])
        a['physical_issue_groups']['1'] = 'FAIL'
        b = self.c('b', [1, 1], [2, 2])
        r = rank(self.p, [a, b])
        self.assertEqual(r['infeasible_ids'], ['a'])
        self.assertEqual(r['proven_nondominated_ids'], ['b'])

    def test_missing_and_incompatible_competitors(self):
        b = self.c('b', [2, 3], [1, 2])
        for a in [self.c('a', None, [1, 2]), self.c('a', [1, 1], [5, 5], level='different')]:
            self.assertEqual(rank(self.p, [a, b])['unresolved_ids'], ['a', 'b'])

    def test_bounds_and_ties(self):
        a = self.c('a', [1, 2], [3, 4])
        b = self.c('b', [2, 3], [1, 2])
        self.assertEqual(objective_relation(a['intervals'], b['intervals'], self.p['objectives']), 'certain_dominance')
        self.assertEqual(rank(self.p, [a, b])['witnesses']['b'][0]['strict_axes'], ['margin'])
        d = copy.deepcopy(a)
        d['id'] = 'd'
        self.assertEqual(rank(self.p, [a, d])['unresolved_ids'], ['a', 'd'])
        a['intervals'] = d['intervals'] = {'mass': [1, 1], 'margin': [2, 2]}
        self.assertEqual(rank(self.p, [a, d])['proven_nondominated_ids'], ['a', 'd'])

    def test_invalid(self):
        for bad in ([2, 1], [True, 2], [0, float('inf')], 1, [1]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                rank(self.p, [self.c('a', bad, [1, 2])])
        a = self.c('a', [1, 2], [1, 2])
        with self.assertRaises(ValueError):
            rank(self.p, [a, a])
        with self.assertRaises(ValueError):
            rank(self.p, [{**a, 'profile': 'other'}])
        with self.assertRaises(ValueError):
            rank(self.p, [{**a, 'feasibility': True}])
        with self.assertRaises(ValueError):
            rank(self.p, [{**a, 'physical_issue_groups': {}}])

    def test_scenario_empty_and_missing(self):
        a = self.c('a', None, None, 'unknown')
        b = self.c('b', None, None, 'unknown')
        a['scenarios'] = {'s1': dict(feasibility='feasible', metrics=dict(mass=1, margin=2)),
                          's2': dict(feasibility='unknown', metrics=dict(mass=0, margin=5))}
        b['scenarios'] = {'s1': dict(feasibility='feasible', metrics=dict(mass=2, margin=1)),
                          's2': dict(feasibility='feasible', metrics=dict(mass=2, margin=1))}
        r = scenario_fronts(self.p, [a, b], ['s1', 's2', 's3'])
        self.assertEqual(r['scenarios']['s1']['front_ids'], ['a'])
        self.assertEqual(r['scenarios']['s2']['front_ids'], ['b'])
        self.assertFalse(r['scenarios']['s2']['complete_observed_feasible_set'])
        self.assertEqual(r['scenarios']['s3']['unknown_ids'], ['a', 'b'])
        self.assertEqual(r['intersection_ids'], [])
        self.assertEqual(r['union_ids'], ['a', 'b'])
        self.assertEqual(r['appearances'], {'a': 1, 'b': 1})
        self.assertEqual(r['scenario_count'], 3)
        self.assertFalse(r['full_domain_guarantee'])

    def test_coverage_requires_eligible_witness_and_target(self):
        b = self.c('b', [2, 3], [1, 2])
        for state, expected in [('feasible', True), ('unknown', False), ('infeasible', False)]:
            a = self.c('a', [1, 2], [3, 4], state)
            self.assertEqual(coverage(self.p, [a], [b], {'mass': 0, 'margin': 0})['all_covered'], expected)
        a = self.c('a', [1, 2], [3, 4], level='other')
        self.assertFalse(coverage(self.p, [a], [b], {'mass': 0, 'margin': 0})['all_covered'])
        a['evidence_level'] = 'model-v1'
        self.assertFalse(coverage(self.p, [a], [b], {'mass': None, 'margin': 0})['all_covered'])
        self.assertFalse(coverage(self.p, [a], [], {'mass': 0, 'margin': 0})['all_covered'])
        b['feasibility'] = 'unknown'
        self.assertFalse(coverage(self.p, [a], [b], {'mass': 0, 'margin': 0})['all_covered'])

    def test_new_objective_revives_candidate(self):
        a = self.c('a', [1, 1], [3, 3])
        b = self.c('b', [2, 2], [2, 2])
        self.assertEqual(rank(self.p, [a, b])['certainly_dominated_ids'], ['b'])
        self.p['objectives']['cost'] = 'min'
        a['intervals']['cost'] = [100, 100]
        b['intervals']['cost'] = [50, 50]
        self.assertEqual(rank(self.p, [a, b])['proven_nondominated_ids'], ['a', 'b'])

    def test_coverage_roundoff_does_not_create_false_witness(self):
        a = self.c('a', [1., 1.], [2, 2])
        b = self.c('b', [-2.**-54, -2.**-54], [2, 2])
        self.assertFalse(coverage(self.p, [a], [b], {'mass': 1., 'margin': 0})['all_covered'])

    def test_contradictory_observations_rejected_by_all_entrypoints(self):
        b = self.c('b', [2, 2], [1, 1])
        b['scenarios'] = {'s': dict(feasibility='feasible', metrics=dict(mass=2, margin=1))}
        for feasibility, mass, margin in [('infeasible', 1, 3), ('feasible', 3, 3),
                                          ('feasible', 1, 4)]:
            a = self.c('a', [1, 1], [3, 3])
            a['scenarios'] = {'s': dict(feasibility=feasibility, metrics=dict(mass=mass, margin=margin))}
            for call in (lambda: rank(self.p, [a, b]),
                         lambda: scenario_fronts(self.p, [a, b], ['s']),
                         lambda: coverage(self.p, [a], [b], {'mass': 0, 'margin': 0}),
                         lambda: coverage(self.p, [b], [a], {'mass': 0, 'margin': 0})):
                with self.subTest(feasibility=feasibility, mass=mass, margin=margin), self.assertRaises(ValueError):
                    call()

    def test_domain_infeasible_can_have_feasible_scenario_and_missing_is_allowed(self):
        a = self.c('a', [1, 1], [3, 3], 'infeasible')
        a['scenarios'] = {'s': dict(feasibility='feasible', metrics=dict(mass=1, margin=3))}
        b = self.c('b', [2, 2], [1, 1])
        self.assertEqual(rank(self.p, [a, b])['proven_nondominated_ids'], ['b'])
        self.assertEqual(scenario_fronts(self.p, [a, b], ['s'])['scenarios']['s']['front_ids'], ['a'])
        self.assertFalse(coverage(self.p, [a], [b], {'mass': 0, 'margin': 0})['all_covered'])


if __name__ == '__main__':
    unittest.main()
