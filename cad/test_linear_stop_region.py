import math
import unittest
from itertools import product
from linear_stop_region import bounds,boundary
from envelope import ROOT,load_model
from transmission_evidence_ledger import read_json

class RegionTests(unittest.TestCase):
    def test_monotonic(self):
        m=load_model(ROOT/'config/nominal.toml')
        for T in (.1,.125,.5):
            old=None
            for v in (0.,1.,2.,4.,8.,4*math.pi):
                r=bounds(m,5.,5.,1.,v,T,(30.,-30.),(1.,-1.),20.)
                self.assertAlmostEqual(r['relative_angle_interval_deg'][0],-60-math.degrees(v*T))
                if old:
                    for key in r['margins']:self.assertLessEqual(r['margins'][key],old['margins'][key]+1e-9)
                old=r
        r=boundary(m,5.,5.,1.,.125,(30.,-30.),(1.,-1.),20.)
        self.assertIsNotNone(r['passing_lower']);self.assertTrue(r['passing_lower']['sufficient_model_inequalities_met'])

    def test_report(self):
        r=read_json(ROOT/'results/cad_linear_stop_region.json')
        self.assertEqual((r['case_count'],r['group_count'],r['duration_count'],r['prior_trace_bound_checks']),(16,2304,18432,13824))
        self.assertEqual(r['actual_qualified_ids'],[])
        motor=read_json(ROOT/'results/cad_fore_motor_cycle.json');remote=read_json(ROOT/'results/cad_fore_remote_envelope.json')
        ms={x['case_id']:x for x in motor['cases']};rs={x['case_id']:x for x in remote['cases']}
        self.assertEqual({x['case_id'] for x in r['cases']},set(ms));self.assertEqual(len(r['cases']),16)
        minima={};front_count=0
        for c in r['cases']:
            m1,c1,I1=ms[c['case_id']]['upper_mass_com_I'];m2,c2,I2=ms[c['case_id']]['fore_mass_com_I']
            rr=rs[c['case_id']];K=rr['cut_minimum_moment_mm3']
            self.assertEqual(len(c['groups']),144)
            self.assertEqual({(g['payload_kg'],g['setting_kg'],g['relative_drag_Nm'],tuple(g['initial_pose_deg']),tuple(g['velocity_signs'])) for g in c['groups']},
                set(product((3.,5.),(0.,3.,5.),(0.,.25,1.),((0.,0.),(30.,-30.)),tuple(product((-1.,1.),repeat=2)))))
            for g in c['groups']:
                self.assertEqual(len(g['durations']),8)
                p=g['payload_kg'];mt=p+.15;setting=g['setting_kg'];D=g['relative_drag_Nm']
                A=I1+m1*c1*c1+(m2+mt)*.24**2+.002;B=I2+m2*c2*c2+mt*.2**2+.004;H=.24*(m2*c2+mt*.2);G=9.81*(m2*c2+mt*.2)
                residual=(abs(9.81*(m1*c1+(m2+mt)*.24-.95*setting*.24)),abs(G-9.81*.95*setting*.2))
                Q=max(x['normal_bound_Nm'] for x in rr['scenarios'] if x['payload_kg']==p and x['relative_drag_Nm']==D)
                self.assertEqual({x['duration_s'] for x in g['durations']},{.1,.125,.15,.2,.25,.3,.4,.5})
                for x in g['durations']:
                    T=x['duration_s'];a,b=x['passing_lower'],x['failing_upper']
                    self.assertEqual(x['status'],'BRACKETED_SUFFICIENT_MODEL_BOUNDARY')
                    self.assertIsNotNone(a);self.assertIsNotNone(b)
                    self.assertTrue(0<=a['initial_speed_rad_s']<b['initial_speed_rad_s']<=4*math.pi)
                    for z in (a,b):
                        v=z['initial_speed_rad_s'];acc=v/T;coupling=H*math.hypot(acc,v*v)
                        drag=D if g['velocity_signs'][0]!=g['velocity_signs'][1] else 0.
                        tau=[(A*acc+coupling+residual[0]+drag)/(3*.95)+3*.000529*acc,(B*acc+coupling+residual[1]+drag)/(2.5*.95)+2.5*.000529*acc]
                        for actual,expected in zip(z['absolute_motor_torque_bound_Nm'],tau):self.assertAlmostEqual(actual,expected)
                        for actual,expected in zip(z['absolute_phase_current_bound_A'],tau):self.assertAlmostEqual(actual,expected/.2)
                        mech=sum(t*n*v for t,n in zip(tau,(3,2.5)));source=mech/.95+sum((t/.53)**2 for t in tau)
                        self.assertAlmostEqual(z['source_power_upper_W'],source);self.assertAlmostEqual(z['regen_power_upper_W'],mech*.95)
                        self.assertAlmostEqual(z['source_energy_upper_J'],source*T);self.assertAlmostEqual(z['regen_energy_upper_J'],mech*.95*T)
                        remote=max(Q,B*acc+coupling+G+D)
                        self.assertAlmostEqual(z['remote_bound_Nm'],remote);self.assertAlmostEqual(z['strict_common_interval_N'][0],remote/(.220/math.pi)+10)
                    minima[p,T]=min(minima.get((p,T),math.inf),a['initial_speed_rad_s'])
                    F=(m2+mt)*9.81+((m2+mt)*.24+m2*c2+mt*.2)*math.hypot(a['initial_speed_rad_s']/T,a['initial_speed_rad_s']**2)
                    N=F/2+(a['remote_bound_Nm']+.048*F)*1000/30
                    self.assertAlmostEqual(a['conditional_full_body_stop_insert_demand']['conditional_uniform_axial_bond_shear_MPa'],N/(2*math.pi*7.8*30))
                    self.assertAlmostEqual(a['conditional_full_remote_cut_demand_MPa'],a['remote_bound_Nm']*1000/K)
                    if a is not None:
                        self.assertTrue(a['sufficient_model_inequalities_met'])
                        v=a['initial_speed_rad_s'];q=g['initial_pose_deg'];s=g['velocity_signs']
                        final=q[1]-q[0]+math.degrees((s[1]-s[0])*v*T/2)
                        self.assertAlmostEqual(a['relative_angle_interval_deg'][0],min(q[1]-q[0],final))
                        self.assertAlmostEqual(a['relative_angle_interval_deg'][1],max(q[1]-q[0],final))
                        self.assertTrue(all(y>=0 for y in a['margins'].values()))
                        self.assertGreater(a['margins']['strict_tension_interval_N'],0)
                        self.assertIsNone(a['actual_stop_feasible'])
                    if b is not None:self.assertFalse(b['sufficient_model_inequalities_met'])
                    if a is not None and b is not None:self.assertLess(b['initial_speed_rad_s']-a['initial_speed_rad_s'],1e-10)
                valid=[x['passing_lower'] for x in g['durations'] if x['passing_lower'] is not None]
                expected={(x['duration_s'],x['initial_speed_rad_s']) for x in valid if not any(y['duration_s']<=x['duration_s'] and y['initial_speed_rad_s']>=x['initial_speed_rad_s'] and (y['duration_s']<x['duration_s'] or y['initial_speed_rad_s']>x['initial_speed_rad_s']) for y in valid)}
                self.assertEqual({(x['duration_s'],x['initial_speed_rad_s']) for x in g['discrete_speed_duration_front']},expected)
                front_count+=len(expected)
        self.assertEqual(front_count,15248)
        for p,values in ((3,[6.029971435,7.080872514,7.888069569,7.853981634,6.283185307,5.235987756,3.926990817,3.141592654]),(5,[3.259058792,3.967125002,4.579904064,5.513030916,6.144292692,5.235987756,3.926990817,3.141592654])):
            for T,v in zip((.1,.125,.15,.2,.25,.3,.4,.5),values):self.assertAlmostEqual(minima[p,T],v,places=7)

if __name__=='__main__':unittest.main()
