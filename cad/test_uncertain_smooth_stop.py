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
        motor=read_json(ROOT/'results/cad_fore_motor_cycle.json');rem=read_json(ROOT/'results/cad_fore_remote_envelope.json')
        mm={x['case_id']:x for x in motor['cases']};rr={x['case_id']:x for x in rem['cases']}
        self.assertEqual({x['case_id'] for x in r['cases']},set(mm))
        groups={}
        for c in r['cases']:
            m1,c1,I1=mm[c['case_id']]['upper_mass_com_I'];m2,c2,I2=mm[c['case_id']]['fore_mass_com_I']
            self.assertEqual(len(c['rows']),768)
            self.assertEqual({(z['payload_kg'],z['setting_kg'],tuple(z['initial_pose_deg']),tuple(z['normalized_velocity_ray']),z['duration_s']) for z in c['rows']},
                set(product((3.,5.),(0.,3.,5.),((0.,0.),(30.,-30.)),rays,(.125,.2,.3,.5))))
            for z in c['rows']:
                b=z['passing'];f=z['failing'];T=z['duration_s']
                self.assertEqual(z['status'],'BRACKETED');self.assertIsNotNone(b);self.assertIsNotNone(f)
                p=z['payload_kg'];setting=z['setting_kg'];mt=p+.15;ray=z['normalized_velocity_ray']
                normal=[x for x in mm[c['case_id']]['cycles'] if x['payload_kg']==p and x['setting_kg']==setting]
                self.assertEqual(z['normal_rms_reference_all'],all(x['rated_torque_rms_reference_met'] for x in normal))
                self.assertEqual(z['normal_sampled_guard_all'],all(x['model_sampled_peak_guard_at_min_bus'] for x in normal))
                Q=max(x['normal_bound_Nm'] for x in rr[c['case_id']]['scenarios'] if x['payload_kg']==p)
                F=max(x['normal_force_bound_N'] for x in rr[c['case_id']]['scenarios'] if x['payload_kg']==p)
                A=I1+m1*c1*c1+(m2+mt)*.24**2+.002;B=I2+m2*c2*c2+mt*.2**2+.004;H=.24*(m2*c2+mt*.2);G=9.81*(m2*c2+mt*.2)
                for y in (b,f):
                    V=y['absolute_speed_box_rad_s'];a=y['absolute_acceleration_box_rad_s2'];h=[H*math.hypot(a[1],V[1]**2),H*math.hypot(a[0],V[0]**2)]
                    cos=[]
                    for lo,hi in y['absolute_angle_hulls_deg']:
                        cos.append(1. if any(lo<=180*k<=hi for k in range(-5,6)) else max(abs(math.cos(math.radians(lo))),abs(math.cos(math.radians(hi)))))
                    tau=[(A*a[0]+h[0]+abs(9.81*(m1*c1+(m2+mt)*.24-.95*setting*.24))*cos[0]+1)/(3*.95)+3*.000529*a[0],(B*a[1]+h[1]+abs(G-9.81*.95*setting*.2)*cos[1]+1)/(2.5*.95)+2.5*.000529*a[1]]
                    for u,v in zip(y['motor_torque_bound_Nm'],tau):self.assertAlmostEqual(u,v)
                    mech=sum(u*n*v for u,n,v in zip(tau,(3,2.5),V))
                    self.assertAlmostEqual(y['source_upper_W'],mech/.95+sum((u/.53)**2 for u in tau));self.assertAlmostEqual(y['regen_upper_W'],mech*.95)
                    remote=max(Q,B*a[1]+h[1]+G*cos[1]+1)
                    self.assertAlmostEqual(y['combined_remote_bound_Nm'],remote)
                    self.assertAlmostEqual(y['combined_force_bound_N'],max(F,(m2+mt)*9.81+(m2+mt)*.24*math.hypot(a[0],V[0]**2)+(m2*c2+mt*.2)*math.hypot(a[1],V[1]**2)))
                    self.assertAlmostEqual(y['common_interval_N'][0],remote/(.220/math.pi)+10)
                for matched in (False,True):
                    if not matched or p==setting:groups.setdefault((p,T,matched),[]).append((max(map(abs,b['nominal_velocity_rad_s'])),c['case_id'],z))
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

        self.assertEqual({(x['payload_kg'],x['duration_s'],x['matched_setting_only']) for x in r['summary']},set(groups))
        for x in r['summary']:
            g=groups[x['payload_kg'],x['duration_s'],x['matched_setting_only']];v=min(y[0] for y in g)
            self.assertEqual(x['condition_count'],len(g));self.assertEqual(x['passing_count'],len(g))
            self.assertAlmostEqual(x['common_sampled_ray_speed_boundary_rad_s'],v)
            self.assertEqual({(y['case_id'],y['setting_kg'],tuple(y['pose']),tuple(y['ray'])) for y in x['limiting_cases']},{(cid,z['setting_kg'],tuple(z['initial_pose_deg']),tuple(z['normalized_velocity_ray'])) for a,cid,z in g if a==v})

if __name__=='__main__':unittest.main()
