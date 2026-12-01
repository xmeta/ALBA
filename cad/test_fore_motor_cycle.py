import math
import unittest
from itertools import product
from fore_motor_cycle import cycle
from drive_intake_traces import prepare
from envelope import ROOT,load_model
from transmission_evidence_ledger import read_json

class MotorTests(unittest.TestCase):
    def test_static_cycle(self):
        m=load_model(ROOT/'config/nominal.toml')
        p,T=3.,.5
        a=cycle(m,p,T,1.,prepare(m,p,T,(0,0)),p,1.)
        self.assertEqual(a['sample_count'],2003)
        self.assertEqual(a['cycle_time_s'],3.)
        self.assertEqual(a['motor_peak_abs_speed_rad_s'],[0.,0.])
        self.assertEqual(a['bus_peak_regeneration_W'],0.)
        for peak,rms,loss in zip(a['motor_peak_abs_torque_Nm'],a['motor_rms_torque_Nm'],a['mean_copper_loss_W']):
            self.assertAlmostEqual(peak,rms);self.assertAlmostEqual(loss,(peak/m.motor.motor_constant)**2)
        self.assertAlmostEqual(a['bus_positive_energy_J'],sum(a['mean_copper_loss_W'])*3.)
    def test_population_and_consistency(self):
        r=read_json(ROOT/'results/cad_fore_motor_cycle.json')
        i=read_json(ROOT/'results/cad_fore_insert_trade.json')
        d=read_json(ROOT/'results/cad_elbow_distal_loads.json')
        parents={c['parent_case_id']:c['upper_mass_com_I'] for c in d['cases']}
        m=load_model(ROOT/'config/nominal.toml')
        by={c['case_id']:c for c in i['cases'] if c['design_key']['overlap_mm']==30 and c['design_key']['bore_radius_mm'] in (4.5,5.5)}
        self.assertEqual(len(r['cases']),16);self.assertEqual({c['case_id'] for c in r['cases']},set(by))
        total=passed=0
        for c in r['cases']:
            old=by[c['case_id']]
            self.assertEqual(c['fore_mass_com_I'],old['fore_mass_com_I']);self.assertEqual(c['upper_mass_com_I'],parents[old['upstream_design_key']['parent_case_id']])
            self.assertEqual(len(c['cycles']),72)
            self.assertEqual({(b['payload_kg'],b['move'],b['setting_kg'],b['relative_drag_Nm']) for b in c['cycles']},
                set(product((3.,5.),('corotation','counterrotation','shoulder_only','forearm_only'),(0.,3.,5.),(0.,.25,1.))))
            for b in c['cycles']:
                T=b['T_s'];p=b['payload_kg'];duration=3. if p==3 else 6.
                self.assertAlmostEqual(b['cycle_time_s'],duration);self.assertEqual(b['sample_count'],2003)
                peak=b['motor_peak_abs_torque_Nm'];rms=b['motor_rms_torque_Nm'];speed=b['motor_peak_abs_speed_rad_s']
                for i,(a,z,I,W) in enumerate(zip(peak,rms,b['motor_peak_abs_phase_current_A'],b['mean_copper_loss_W'])):
                    self.assertLessEqual(z,a+1e-9);self.assertAlmostEqual(I,a/m.motor.kt);self.assertAlmostEqual(W,(z/m.motor.motor_constant)**2)
                    active=b['move']!=('forearm_only' if i==0 else 'shoulder_only')
                    self.assertAlmostEqual(speed[i],(m.drive.N1 if i==0 else m.drive.N2)*1.875*math.pi/3/T if active else 0.)
                pos=b['bus_positive_energy_J'];neg=b['bus_negative_energy_magnitude_J'];P=b['bus_peak_source_W'];R=b['bus_peak_regeneration_W']
                self.assertGreaterEqual(pos,0);self.assertGreaterEqual(neg,0);self.assertAlmostEqual(b['mean_net_bus_power_W'],(pos-neg)/duration)
                self.assertAlmostEqual(b['mean_positive_bus_power_W'],pos/duration)
                self.assertLessEqual(pos/duration,P+1e-8);self.assertLessEqual(neg/duration,R+1e-8)
                self.assertAlmostEqual(b['peak_source_current_at_min_bus_V_A'],P/m.limits.minimum_bus_voltage)
                expected=max(peak)<=m.motor.peak_torque and all(v<=n*m.limits.link_absolute_speed_rad_s+1e-8 for v,n in zip(speed,(m.drive.N1,m.drive.N2))) and P<=m.limits.peak_total_bus_power_W+1e-8 and P/m.limits.minimum_bus_voltage<=m.power.pulse_current+1e-8 and R<=m.power.regen_sink_power+1e-8
                self.assertEqual(b['model_sampled_peak_guard_at_min_bus'],expected)
                self.assertFalse(b['actual_guard_approved']);passed+=expected;total+=1
        self.assertEqual(total,1152);self.assertEqual(r['cycle_count'],total);self.assertEqual(r['sampled_model_guard_pass_count'],passed)

if __name__=='__main__':unittest.main()
