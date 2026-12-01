import hashlib
import math
import unittest
import numpy as np
from drive_intake_traces import ROOT,report,manifest,model_for,prepare,trace,encode,PORTS,N,COLUMNS
from elbow_distal_loads import report as distal_report
from envelope import load_model
from evidence_contract import digest

class IntakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=report(ROOT/'results')
        cls.p=distal_report(ROOT/'results')

    def test_population_and_synchronization(self):
        r=self.r;rows=r['traces']
        self.assertEqual(len(rows),576)
        self.assertEqual(r['sample_row_count'],576576)
        self.assertEqual([x['trace_index'] for x in rows],list(range(576)))
        self.assertEqual(sum(x['matched_setting'] for x in rows),192)
        self.assertEqual({(x['parent_case_id'],x['payload_kg'],x['T_s'],x['move'],x['setting_kg']) for x in rows},
             {(c['parent_case_id'],b['payload_kg'],b['T_s'],n,s) for c in self.p['cases'] for b in c['benchmarks'] for n in ('corotation','counterrotation','shoulder_only','forearm_only') for s in (0.,3.,5.)})
        groups={}
        for row in rows:
            self.assertEqual(row['sample_count'],1001)
            self.assertEqual(len(row['trace_csv_rows_sha256']),64)
            self.assertEqual(set(row['ports']),set(PORTS))
            for port in row['ports'].values():
                for k,v in port.items():
                    if isinstance(v,dict):
                        self.assertAlmostEqual(v['time_s'],row['T_s']*v['sample_index']/1000)
                        self.assertAlmostEqual(v['power_W'],v['torque_Nm']*v['speed_rad_s'])
            remote=row['ports']['j2_remote_ideal']
            speed=abs(remote['max_abs_speed']['speed_rad_s'])
            expected=(0 if row['move']=='corotation' else 2 if row['move']=='counterrotation' else 1)*1.875*math.pi/3/row['T_s']
            self.assertAlmostEqual(speed,expected)
            key=(row['parent_case_id'],row['payload_kg'],row['move'])
            if key in groups:self.assertEqual(remote,groups[key])
            groups[key]=remote
        self.assertIsNone(r['actual_transmitted_envelope'])
        self.assertIsNone(r['actual_belt_capacity_report'])
        self.assertFalse(r['command_guard_approved'])
        self.assertEqual(manifest(r)['canonical_report_sha256'],digest(r))

    def test_independent_port_oracles(self):
        nominal=load_model(ROOT/'config/nominal.toml')
        # Independent scalar generalized dynamics, port loss direction and
        # relative-frame kinematics at representative points in every move.
        by={x['parent_case_id']:x for x in self.p['cases']}
        for c in self.p['cases']:
            m=model_for(nominal,c);arm=m.arm
            for p,T in ((3.,.5),(5.,.65)):
                mt=p+arm.tool_mass;H=arm.L1*(arm.m2*arm.c2+mt*arm.L2)
                A=arm.I1+arm.m1*arm.c1**2+(arm.m2+mt)*arm.L1**2
                B=arm.I2+arm.m2*arm.c2**2+mt*arm.L2**2
                G1=9.81*(arm.m1*arm.c1+(arm.m2+mt)*arm.L1)
                G2=9.81*(arm.m2*arm.c2+mt*arm.L2)
                for name,delta in (('corotation',(60,60)),('counterrotation',(60,-60)),('shoulder_only',(60,0)),('forearm_only',(0,60))):
                    prepared=prepare(m,p,T,delta)
                    for setting in (0.,3.,5.):
                        record=next(x for x in self.r['traces'] if (x['parent_case_id'],x['payload_kg'],x['move'],x['setting_kg'])==(c['parent_case_id'],p,name,setting))
                        arr=trace(m,p,T,setting,prepared,record['trace_index'])
                        self.assertEqual(hashlib.sha256(encode(arr)).hexdigest(),record['trace_csv_rows_sha256'])
                        for k in (0,137,500,863,1000):
                            u=k/1000
                            q1,q2=[math.radians(d)*(10*u**3-15*u**4+6*u**5) for d in delta]
                            w1,w2=[math.radians(d)*30*u**2*(1-u)**2/T for d in delta]
                            a1,a2=[math.radians(d)*60*u*(1-u)*(1-2*u)/T**2 for d in delta]
                            q=q1-q2
                            distal=B*a2+H*(math.cos(q)*a1-math.sin(q)*w1*w1)+G2*math.cos(q2)
                            ideal1=A*a1+H*(math.cos(q)*a2+math.sin(q)*w2*w2)+G1*math.cos(q1)
                            balance=[m.balancer.payload_compensation_fraction*9.81*setting*L*math.cos(angle) for L,angle in ((arm.L1,q1),(arm.L2,q2))]
                            extras=[m.drive.extra_inertia1*a1,m.drive.extra_inertia2*a2]
                            loads=[ideal1+extras[0]-balance[0],distal+extras[1]-balance[1]]
                            primary=[]
                            for load,vel,ratio in zip(loads,(w1,w2),(m.drive.N1,m.drive.N2)):
                                coeff=1/m.drive.efficiency-1 if load*vel>=0 else 1-m.drive.efficiency
                                loss=coeff*abs(load)*math.copysign(1,vel) if abs(vel)>1e-8 else 0.
                                primary.append((load+loss)/ratio)
                            expected=[record['trace_index'],k,T*u,q1,q2,w1,w2,a1,a2,*primary,*loads,m.drive.N1*w1,m.drive.N2*w2,distal,w2-w1,*balance,*extras]
                            np.testing.assert_allclose(arr[k],expected,rtol=1e-10,atol=1e-9)

if __name__=='__main__':unittest.main()
