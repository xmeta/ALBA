import math
import unittest
from itertools import product
from uncertain_smooth_stop import bound,bracket,cosine_max
from envelope import ROOT,load_model
from transmission_evidence_ledger import read_json

class SmoothTests(unittest.TestCase):
    def test_cosine(self):
        self.assertEqual(cosine_max(-.1,.2),1)
        self.assertAlmostEqual(cosine_max(.4,.8),math.cos(.4))
        self.assertEqual(cosine_max(3,4),1)
    def test_arbitrary_vector(self):
        m=load_model(ROOT/'config/nominal.toml');T=.2
        b=bound(m,5.,5.,1.,(30,-30),(2.,-1.),T,20.,100.)
        self.assertEqual(b['absolute_speed_box_rad_s'],[2.05,1.05])
        for v,a,j in zip(b['absolute_speed_box_rad_s'],b['absolute_acceleration_box_rad_s2'],b['absolute_jerk_box_rad_s3']):
            self.assertAlmostEqual(a,1.5*v/T);self.assertAlmostEqual(j,6*v/T**2)
        e=2+math.degrees(.1*(.02+T/2))
        self.assertAlmostEqual(b['relative_angle_hull_deg'][0],-60-math.degrees(3*(.02+T/2))-e)
        self.assertAlmostEqual(b['relative_angle_hull_deg'][1],-60+e)
        with self.assertRaises(ValueError):bound(m,5.,5.,1.,(0,0),(0,0),0,20.,100.)
    def test_report(self):
        r=read_json(ROOT/'results/cad_uncertain_smooth_stop.json')
        self.assertEqual((r['case_count'],r['condition_count']),(16,12288))
        self.assertEqual(len(r['summary']),16);self.assertEqual(r['actual_qualified_ids'],[])
        rays={(a,b) for a,b in product((-1.,-.5,0.,.5,1.),repeat=2) if max(abs(a),abs(b))==1}
        m=load_model(ROOT/'config/nominal.toml')
        for c in r['cases']:
            self.assertEqual(len(c['rows']),768)
            self.assertEqual({(z['payload_kg'],z['setting_kg'],tuple(z['initial_pose_deg']),tuple(z['normalized_velocity_ray']),z['duration_s']) for z in c['rows']},
                set(product((3.,5.),(0.,3.,5.),((0.,0.),(30.,-30.)),rays,(.125,.2,.3,.5))))
            for z in c['rows']:
                b=z['passing'];f=z['failing'];T=z['duration_s']
                if b is not None:
                    self.assertTrue(b['sufficient_model_inequalities_met']);self.assertTrue(all(v>1e-6 for v in b['margins'].values()))
                    V=b['absolute_speed_box_rad_s'];w=b['nominal_velocity_rad_s']
                    for x,y,a,j in zip(w,V,b['absolute_acceleration_box_rad_s2'],b['absolute_jerk_box_rad_s3']):
                        self.assertAlmostEqual(y,abs(x)+.05);self.assertAlmostEqual(a,1.5*y/T);self.assertAlmostEqual(j,6*y/T**2)
                    q=z['initial_pose_deg'];rel=q[1]-q[0];d=math.degrees((w[1]-w[0])*(.02+T/2));e=2+math.degrees(.1*(.02+T/2))
                    self.assertAlmostEqual(b['relative_angle_hull_deg'][0],rel+min(0,d)-e);self.assertAlmostEqual(b['relative_angle_hull_deg'][1],rel+max(0,d)+e)
                    self.assertAlmostEqual(b['source_energy_upper_J'],b['source_upper_W']*(T+.02))
                    self.assertAlmostEqual(b['regen_energy_upper_J'],b['regen_upper_W']*(T+.02))
                    self.assertIsNone(b['actual_stop_feasible'])
                if f is not None:self.assertFalse(f['sufficient_model_inequalities_met'])
                if b is not None and f is not None:self.assertLess(max(map(abs,f['nominal_velocity_rad_s']))-max(map(abs,b['nominal_velocity_rad_s'])),1e-9)

if __name__=='__main__':unittest.main()
