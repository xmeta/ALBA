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
        for c in r['cases']:
            self.assertEqual(len(c['groups']),144)
            self.assertEqual({(g['payload_kg'],g['setting_kg'],g['relative_drag_Nm'],tuple(g['initial_pose_deg']),tuple(g['velocity_signs'])) for g in c['groups']},
                set(product((3.,5.),(0.,3.,5.),(0.,.25,1.),((0.,0.),(30.,-30.)),tuple(product((-1.,1.),repeat=2)))))
            for g in c['groups']:
                self.assertEqual({x['duration_s'] for x in g['durations']},{.1,.125,.15,.2,.25,.3,.4,.5})
                for x in g['durations']:
                    T=x['duration_s'];a,b=x['passing_lower'],x['failing_upper']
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

if __name__=='__main__':unittest.main()
