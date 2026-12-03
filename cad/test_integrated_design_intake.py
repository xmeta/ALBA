import copy
import unittest
from pathlib import Path

from integrated_design_intake import (COUNTS, GATES, ROOT, TASK, report)
from integrated_pareto import candidate, profile_result
from harmonized_mechanical_front import OBJECTIVES
from transmission_evidence_ledger import read_json


def fixture():
    rows, costs = [], []
    basis = dict(region='JP', currency='JPY', tax='included', shipping='excluded_unknown',
                 lot_robots=1, price_kind='public_listing_reference_not_quote')
    sku = ['RE2008UUC0', '61903-2RS1', '61908-2RS1', 'CPFT2018RC', 'CPFT1816RC', 'RE2508UUC0']
    obs = [dict(id=str(i), sku=s, price_JPY=100+i, package_qty=1, status='UNKNOWN')
           for i, s in enumerate(sku)]
    for a, n in COUNTS.items():
        for i in range(n):
            kind = ('webbed-spur' if a == 'spur' else 'catalogue-ro'
                    if a == 'direct' and i >= 144 else a)
            metrics = dict(zip(OBJECTIVES, (1., 2., 3., 4., 5.)))
            if i == 2:
                metrics['max_matched_net_mechanical_power_W'] = 9.
            c = candidate(kind, (a, i), metrics, dict(actual_qualified=None),
                          {'catalogue-ro': '2', 'webbed-spur': '3'}.get(kind, '1')*64)
            c.update(architecture=a, upstream_candidate_id=c['id'],
                     upper_mass_com_I=[.5, .1, .01], fore_mass_com_I=[.5, .1, .01],
                     comparison_detail=dict(matched_cycle_count=24, stop_count=192))
            rows.append(c)
            if kind in ('belt', 'cable', 'direct'):
                roles = ['elbow bearing', 'shoulder bearings', 'shoulder bearings',
                         'upper tube blank', 'fore tube blank']
                quantities = [1, 2, 2, 1, 1]
                ids = [[['upper', 'ring_catalogue_upper'], ['fore', 'ring_catalogue_fore']],
                       ['J1_lower_bearing', 'J1_nested_bearing'], ['J2_lower_bearing', 'J2_upper_bearing'],
                       [['upper', 'two trimmed tubes']], [['fore', 'two trimmed tubes']]]
                lines = [dict(role=roles[j], sku=sku[j], quantity_required=quantities[j], package_qty=1,
                              packages=quantities[j], package_price_JPY=100+j,
                              purchase_reference_JPY=quantities[j]*(100+j), represented_ids=ids[j],
                              cut_length_mm=[None, None, None, 136., 140.][j],
                              observation_id=str(j), availability='UNKNOWN',
                              actual_procurement_verified=False, actual_installed_cost_JPY=None)
                         for j in range(5)]
                costs.append(dict(id=c['id'], kind=kind, source_identity=c['source_identity'],
                                  moving_allocation_kg=1., actual_qualified=False,
                                  actual_complete_cost_JPY=None, actual_complete_BOM=None,
                                  all_listed_items_available_verified=False,
                                  purchase_lines=lines, priced_purchase_line_count=5,
                                  listed_partial_purchase_JPY=713,
                                  unpriced_moving_rows=[], other_unpriced_functions=[]))
    profiles = [profile_result(TASK['profile'], OBJECTIVES, (), '', rows)]
    profiles += [profile_result(a+'_modeled_mechanics', OBJECTIVES, (), '',
                                [c for c in rows if c['architecture'] == a]) for a in COUNTS]
    base = dict(front_sha256='1'*64, actual_qualified_ids=[], physical_gates='OPEN',
                hardware_motion_authorized=False)
    return (dict(base, study_version='alba-four-architecture-front-v1',
                 candidate_count=792, candidates=rows, profiles=profiles, ro_sha256='2'*64, web_sha256='3'*64,
                 complete_system_front_ids=[], hardware_verified_front_ids=[]),
            dict(base, study_version='alba-integrated-procurement-v1', candidate_count=312,
                 cases=costs, full_cost_front_ids=[], basis=basis, observed_date='fixture',
                 observations=obs))


class DesignIntakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f, cls.p = fixture()
        cls.nominal = (ROOT/'config/nominal.toml').read_bytes()

    def test_fixture(self):
        r = report(self.f, self.p, self.nominal)
        self.assertEqual((r['candidate_count'], r['partial_price_count'], r['unmapped_price_count']),
                         (792, 312, 480))
        for a, n in COUNTS.items():
            group = [c for c in r['candidates'] if c['architecture'] == a]
            self.assertEqual(len(group), n)
            # All ties retained, one candidate dominated by all others.
            self.assertEqual(len(r['profiles'][a]['representative_ids']), n-1)
            for c in group:
                self.assertEqual(len(c['release_gates']), 14)
                self.assertTrue(all(g['status'] == 'OPEN' and g['evidence'] is None
                                    for g in c['release_gates']))
                self.assertFalse(c['hardware_motion_authorized'])
                self.assertIsNone(c['complete_cost_JPY'])
                self.assertIsNone(c['full_CAD'])
        self.assertEqual(r['complete_system_front_ids'], [])
        self.assertEqual(r['full_cost_front_ids'], [])
        self.assertEqual(r['hardware_verified_front_ids'], [])
        reordered = report(dict(self.f, candidates=list(reversed(self.f['candidates']))),
                           dict(self.p, cases=list(reversed(self.p['cases']))), self.nominal)
        self.assertEqual(r['candidates'], reordered['candidates'])
        self.assertEqual(r['profiles'], reordered['profiles'])
        self.assertNotEqual(r['front_sha256'], reordered['front_sha256'])

    def test_rejects_bad_joins(self):
        for edit in ('duplicate', 'lineage', 'price', 'identity', 'status', 'front', 'source',
                     'sku', 'duplicate_line', 'role', 'represented', 'cut'):
            f, p = copy.deepcopy(self.f), copy.deepcopy(self.p)
            if edit == 'duplicate': p['cases'][1] = p['cases'][0]
            if edit == 'lineage': p['front_sha256'] = 'bad'
            if edit == 'price': p['cases'][0]['purchase_lines'][0]['purchase_reference_JPY'] = 0
            if edit == 'identity': p['cases'][0]['source_identity'] = ['wrong']
            if edit == 'status': f['candidates'][0]['physical_issue_groups']['1'] = 'PASS'
            if edit == 'front': f['profiles'][0]['ranking']['conditional_front_ids'].pop()
            if edit == 'source': f['candidates'][0]['source_sha256'] = '0'*64
            if edit == 'sku': p['cases'][0]['purchase_lines'][0]['sku'] = 'wrong'
            if edit == 'duplicate_line': p['cases'][0]['purchase_lines'][1] = p['cases'][0]['purchase_lines'][2]
            if edit == 'role': p['cases'][0]['purchase_lines'][1]['role'] = 'wrong'
            if edit == 'represented': p['cases'][0]['purchase_lines'][1]['represented_ids'] = []
            if edit == 'cut': p['cases'][0]['purchase_lines'][3]['cut_length_mm'] = 100.
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                report(f, p, self.nominal)
        with self.assertRaisesRegex(ValueError, 'nominal arm task mismatch'):
            report(self.f, self.p, self.nominal.replace(b'L1 = 0.24', b'L1 = 0.25'))

    def test_gate_register(self):
        lines = (ROOT/'results/release_gate_status.txt').read_text().splitlines()
        names = [s.split(':', 1)[0].removeprefix('OPEN  ') for s in lines if s.startswith('OPEN  ')]
        self.assertEqual(names, [name for _, _, name in GATES])

    def test_generated_report(self):
        f = read_json(ROOT/'results/cad_four_architecture_front.json')
        p = read_json(ROOT/'results/cad_integrated_procurement.json')
        r = read_json(ROOT/'results/cad_integrated_design_intake.json')
        self.assertEqual(r, report(f, p, self.nominal))
        original = {c['id']: c for c in f['candidates']}
        prices = {c['id']: c for c in p['cases']}
        self.assertEqual({c['id'] for c in r['candidates']}, set(original))
        for c in r['candidates']:
            x = original[c['id']]
            self.assertEqual(c['modeled_metrics'], {k: x['metrics'][k] for k in OBJECTIVES})
            self.assertEqual(c['modeled_link_mass_com_inertia'],
                             [x['upper_mass_com_I'], x['fore_mass_com_I']])
            if c['id'] in prices:
                self.assertEqual(c['cost']['purchase_lines'], prices[c['id']]['purchase_lines'])
                self.assertEqual(c['cost']['listed_partial_purchase_JPY'], 33247)
            else:
                self.assertIsNone(c['cost']['listed_partial_purchase_JPY'])
            self.assertIsNone(c['complete_cost_JPY'])
            self.assertTrue(all(g['status'] == 'OPEN' for g in c['release_gates']))
        for a, n in COUNTS.items():
            self.assertEqual(r['profiles'][a]['candidate_count'], n)
            self.assertTrue(r['profiles'][a]['representative_ids'])


if __name__ == '__main__':
    unittest.main()
