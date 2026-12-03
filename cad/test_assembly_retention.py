import copy
import json
import os
from pathlib import Path
import unittest

from assembly_retention import assess_retention

ROOT=Path(__file__).resolve().parents[1]
EVIDENCE=Path(os.environ.get('ALBA_RETENTION_EVIDENCE_DIR',str(ROOT/'results')))


class RetentionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packages=json.loads((EVIDENCE/'cad_assembly_packages.json').read_text(encoding='utf-8'))['packages']

    def test_real_candidates(self):
        self.assertEqual({p['architecture'] for p in self.packages},{'belt','cable','direct','spur'})
        for p in self.packages:
            with self.subTest(architecture=p['architecture']):
                r=assess_retention(p)
                self.assertEqual(r['candidate_id'],p['candidate_id'])
                self.assertEqual(r['issue4_status'],'OPEN')
                self.assertFalse(r['proof_test_authorized'])
                self.assertFalse(r['hardware_motion_authorized'])
                self.assertFalse(r['procurement_authorized'])
                self.assertEqual(len(r['modeled_requirements']),2)
                self.assertTrue(all(x['status']=='OPEN' and not x['authorized'] for x in r['staged_fixture_plan']))
                self.assertTrue(all(not x['quote_request_sent'] for x in r['proposed_components']))
                for row in r['modeled_requirements']:
                    g1,g2=row['static_absolute_axis_hold_Nm']
                    self.assertAlmostEqual(row['static_relative_shoulder_hold_Nm'],g1+g2)
                    self.assertAlmostEqual(row['static_relative_elbow_hold_Nm'],g2)
                    A,B,H=(row['absolute_axis_inertia_coefficients_kgm2'][k] for k in ('A','B','H'))
                    w=row['speed_box_absolute_rad_s'][0]
                    self.assertAlmostEqual(row['whole_moving_body_kinetic_energy_upper_J'],.5*(A+B+2*abs(H))*w*w)
                    self.assertAlmostEqual(row['fixed_shoulder_elbow_kinetic_energy_upper_J'],.5*B*w*w)
                    self.assertAlmostEqual(row['whole_gravity_potential_drop_upper_J'],2*(g1+g2))
                    self.assertIsNone(row['actual_stop_time_s'])
                    self.assertIsNone(row['actual_required_rated_torque_Nm'])
                for item in r['proposed_components']:
                    self.assertEqual(set(item['lots']),{'1','10','100'})
                    self.assertTrue(all(x['quote_JPY'] is None for x in item['lots'].values()))
                json.dumps(r,allow_nan=False)

    def test_reject_corrupt_evidence(self):
        for edit in (
            lambda p:p.update(candidate_id='other'),
            lambda p:p['assessment']['static_loads']['cases'][0]['absolute_axis_torque_Nm'].__setitem__(0,0),
            lambda p:p['assessment']['static_loads']['cases'][0]['absolute_axis_inertia_coefficients_kgm2'].update(A=0),
            lambda p:p['assessment']['static_loads']['cases'].pop(),
            lambda p:p['assessment'].update(hardware_motion_authorized=True),
            lambda p:next(g for g in p['assessment']['physical_tests'] if g['id']=='joint_safety').update(status='PASS'),
            lambda p:p['modeled_metrics'].update(max_stop_moving_force_triangle_N=-1)):
            p=copy.deepcopy(self.packages[0])
            edit(p)
            with self.assertRaises(ValueError):
                assess_retention(p)

    def test_distinct_architecture_faults(self):
        results=[assess_retention(p) for p in self.packages]
        self.assertEqual(len({r['fault_paths'][1]['fault'] for r in results}),4)
        for r in results:
            self.assertIn('independent elbow-local',r['fault_paths'][1]['required'])
            self.assertTrue(all(x['actual_result'] is None for x in r['staged_fixture_plan']))


if __name__=='__main__':
    unittest.main()
