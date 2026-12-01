import math
import unittest
from itertools import product
from focus_stop_trade import stop
from envelope import ROOT,load_model
from transmission_evidence_ledger import read_json

class FocusTests(unittest.TestCase):
    def test_static(self):
        m=load_model(ROOT/'config/nominal.toml')
        x=stop(m,3.,3.,1.,0.,.2,(0.,0.),(1.,-1.))
        self.assertEqual(x['final_pose_deg'],[0.,0.])
        self.assertEqual(x['motor_peak_abs_speed_rad_s'],[0.,0.])
        self.assertEqual(x['regen_energy_J'],0.)
        self.assertAlmostEqual(x['source_energy_J'],.2*sum((a/.53)**2 for a in x['motor_peak_abs_torque_Nm']))
    def test_report(self):
        r=read_json(ROOT/'results/cad_focus_stop_trade.json')
        rem=read_json(ROOT/'results/cad_fore_remote_envelope.json')
        mot=read_json(ROOT/'results/cad_fore_motor_cycle.json')
        by={x['case_id']:x for x in rem['cases']};ms={x['case_id']:x for x in mot['cases']}
        self.assertEqual(len(r['cases']),16);self.assertEqual({x['case_id'] for x in r['cases']},set(ms))
        self.assertEqual((r['scenario_count'],r['stop_sample_trace_count']),(1728,13824))
        self.assertEqual(r['actual_qualified_ids'],[])
        for c in r['cases']:
            rr=by[c['case_id']];mc=ms[c['case_id']]
            self.assertEqual(len(c['scenarios']),108)
            self.assertEqual({(z['payload_kg'],z['speed_scope'],z['stop_time_s'],z['relative_drag_Nm'],z['setting_kg']) for z in c['scenarios']},
                set(product((3.,5.),('benchmark','configured'),(.1,.2,.5),(0.,.25,1.),(0.,3.,5.))))
            for z in c['scenarios']:
                p,scope,T,D,setting=(z[k] for k in ('payload_kg','speed_scope','stop_time_s','relative_drag_Nm','setting_kg'))
                zs=[a for a in rr['scenarios'] if (a['payload_kg'],a['speed_scope'],a['stop_time_s'],a['relative_drag_Nm'])==(p,scope,T,D)]
                lo=max(a['strict_common_mean_lower_boundary_N'] for a in zs)
                self.assertEqual(z['remote_open_lower_N'],lo)
                self.assertEqual(z['remote_open_interval_nonempty'],lo<1000)
                self.assertEqual(z['illustrative_strict_reserve_10N_and_reference_50N'],lo+10<975)
                normal=[a for a in mc['cycles'] if (a['payload_kg'],a['setting_kg'],a['relative_drag_Nm'])==(p,setting,D)]
                self.assertEqual(z['normal_rated_rms_reference_all'],all(a['rated_torque_rms_reference_met'] for a in normal))
                self.assertEqual(z['normal_sampled_peak_guard_all'],all(a['model_sampled_peak_guard_at_min_bus'] for a in normal))
                v=zs[0]['initial_speed_bound_rad_s'];samples=z['stop_samples']
                self.assertEqual(len(samples),8)
                self.assertEqual({(tuple(a['initial_pose_deg']),tuple(a['initial_velocity_signs'])) for a in samples},set(product(((0.,0.),(30.,-30.)),tuple(product((-1.,1.),repeat=2)))))
                for a in samples:
                    self.assertEqual(a['sample_count'],101)
                    for i,(q,s) in enumerate(zip(a['initial_pose_deg'],a['initial_velocity_signs'])):
                        self.assertAlmostEqual(a['final_pose_deg'][i],q+math.degrees(s*v*T/2))
                        self.assertAlmostEqual(a['motor_peak_abs_speed_rad_s'][i],v*(3 if i==0 else 2.5))
                        self.assertAlmostEqual(a['motor_peak_abs_phase_current_A'][i],a['motor_peak_abs_torque_Nm'][i]/.2)
                    self.assertGreaterEqual(a['regen_energy_J'],0);self.assertGreaterEqual(a['source_energy_J'],0)
                    self.assertLessEqual(a['regen_energy_J'],T*a['bus_peak_regeneration_W']+1e-8)
                    self.assertLessEqual(a['source_energy_J'],T*a['bus_peak_source_W']+1e-8)
                    self.assertIsNone(a['actual_stop_feasible'])
                self.assertEqual(z['all_listed_stop_samples_peak_model_guard'],all(a['sampled_peak_model_guard'] for a in samples))
                self.assertIsNone(z['actual_combined_feasibility'])

if __name__=='__main__':unittest.main()
