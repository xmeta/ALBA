import copy
import json
import os
import unittest
from pathlib import Path

from assembly_improved_comparison import compare, modified_retention, OBJECTIVES

ROOT=Path(__file__).resolve().parents[1]
EVIDENCE=Path(os.environ.get('ALBA_IMPROVED_EVIDENCE_DIR',str(ROOT/'results')))


class ImprovedComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=json.loads((EVIDENCE/'cad_assembly_packages.json').read_text(encoding='utf-8'))
        cls.result=compare(cls.source)

    def test_actual_population_and_fail_closed(self):
        r=self.result
        ledger=r['ledger']
        families={f:sum(x['family']==f for x in ledger.values()) for f in
                  ('seed','cable_variant','bare_spur','supported_spur','ilm_direct')}
        expected_bare=int(self.source['drive_improvements']['spur_selected_id'] not in
                          {x['candidate_id'] for x in self.source['packages']})
        self.assertEqual(families,dict(seed=4,cable_variant=25,bare_spur=expected_bare,supported_spur=4,ilm_direct=1))
        self.assertEqual(r['candidate_count'],34+expected_bare)
        self.assertEqual(r['scenario_count'],40+expected_bare)
        self.assertEqual(set(r['ranking']['unresolved_ids']),set(ledger))
        self.assertEqual(r['installed_front_ids'],[])
        self.assertEqual(r['ranking']['proven_nondominated_ids'],[])
        for cid,c in ledger.items():
            self.assertEqual(cid,c['id'])
            self.assertEqual(c['installed_intervals'],dict.fromkeys(OBJECTIVES))
            self.assertEqual(len(c['physical_tests']),14)
            self.assertTrue(all(g['status']=='OPEN' and g['candidate_id']==cid for g in c['physical_tests']))
            self.assertTrue(all(not q['sent'] for q in c['quote_requests']))
            self.assertFalse(c['hardware_motion_authorized'])
            self.assertIsNone(c['actual_complete_cost_JPY'])
            n={'supported_spur':2,'ilm_direct':3}.get(c['family'],1)
            self.assertEqual(len(c['model_scenarios']),n)
            for s in c['model_scenarios']:
                self.assertEqual(s['installed_metrics'],dict.fromkeys(OBJECTIVES))
                self.assertEqual(s['installed_feasibility'],'unknown')
                self.assertEqual(len(s['retention']['modeled_requirements']),2)
        json.dumps(r,allow_nan=False)

    def test_common_metrics_and_motor_scope(self):
        ledger=self.result['ledger']
        d=self.source['drive_improvements']
        for v in d['cable_variants']:
            s=ledger[v['id']]['model_scenarios'][0]
            self.assertEqual(s['common_modeled_metrics'],v['common_modeled_metrics'])
            self.assertEqual(s['common_comparison_detail'],v['common_comparison_detail'])
            self.assertEqual(s['mass_ledger'],v['mass_ledger'])
        ilm=next(r for r in ledger.values() if r['family']=='ilm_direct')
        for s,c in zip(ilm['model_scenarios'],sorted(d['direct_large_motor_sensitivity']['cases'],key=lambda c:c['rotor_fraction_assumption'])):
            self.assertEqual(s['common_modeled_metrics'],c['common_modeled_metrics'])
            self.assertEqual(s['common_comparison_detail'],c['common_comparison_detail'])
            self.assertEqual(s['mass_ledger'],c['mass_ledger'])
        for r in ledger.values():
            if r['family']=='supported_spur':
                self.assertTrue(all(s['common_comparison_detail']['stop_count']==192 and s['mass_ledger'] for s in r['model_scenarios']))
            self.assertTrue(all('recipient' in q and 'source' in q and q['decision_impact'] for q in r['quote_requests']))
        original=next(p for p in self.source['packages'] if p['architecture']=='spur')
        if original['source_identity'][2]=='ro80-lite':
            self.assertNotIn(original['candidate_id'],self.result['proposed_motor_lots']['spur']['eligible_candidate_ids'])
            self.assertNotIn('concept_motor_lots',ledger[original['candidate_id']]['procurement'])
        for a,ref in self.result['proposed_motor_lots'].items():
            for cid in ref['eligible_candidate_ids']:
                self.assertEqual(ledger[cid]['architecture'],a)
                self.assertEqual(ledger[cid]['procurement']['concept_motor_lots'],ref['reference'])

    def test_retention_modified_and_seed_oracle(self):
        for p in self.source['packages']:
            r=modified_retention(p['architecture'],p['modeled_link_mass_com_inertia'],
                                 p['modeled_metrics']['moving_allocation_kg'])
            expected=self.result['ledger'][p['candidate_id']]['model_scenarios'][0]['retention']
            for row,oracle in zip(r['modeled_requirements'],expected['modeled_requirements']):
                for k in ('static_relative_shoulder_hold_Nm','static_relative_elbow_hold_Nm',
                          'whole_moving_body_kinetic_energy_upper_J','whole_kinetic_plus_gravity_reference_J'):
                    self.assertAlmostEqual(row[k],oracle[k])
        r=modified_retention('cable',[[.2,.12,.001],[.3,.1,.002]],.5)
        s=modified_retention('cable',[[.2,.12,.001],[.4,.1,.002]],.6)
        self.assertGreater(s['modeled_requirements'][0]['static_relative_shoulder_hold_Nm'],
                           r['modeled_requirements'][0]['static_relative_shoulder_hold_Nm'])
        with self.assertRaises(ValueError):
            modified_retention('cable',[[.2,.12,.001],[.3,.1,.002]],.6)

    def test_negative_source_scope_and_coverage(self):
        packages=self.source['packages']
        for edit in (
            lambda d:d['cable_variants'].pop(),
            lambda d:d['cable_variants'][0].update(actual_feasibility='feasible'),
            lambda d:d['cable_variants'][0].update(parent_candidate_id='wrong'),
            lambda d:d['spur_supported_reselection']['layouts'][0]['scenarios'].pop(),
            lambda d:d['direct_large_motor_sensitivity']['cases'].pop(),
            lambda d:d.update(hardware_motion_authorized=True)):
            d=copy.deepcopy(self.source['drive_improvements'])
            edit(d)
            with self.assertRaises(ValueError):
                compare(packages,d)


if __name__=='__main__':
    unittest.main()
