import hashlib
import gzip
import tempfile
from pathlib import Path
import math
import unittest
import numpy as np
from drive_intake_traces import ROOT,report,manifest,model_for,prepare,trace,encode,PORTS,N,COLUMNS,HEADER,verify_gzip,cycle_array,port_summary,split_linear_work
from elbow_distal_loads import report as distal_report
from envelope import load_model
from evidence_contract import digest

def check_extrema(test,arr,summary,raw=None):
    # Python min/max over explicit scalar values, first exact tie wins.
    rounded=raw.splitlines() if raw is not None else None
    for name,(i,j) in PORTS.items():
        s=summary[name]
        t=[float(x) for x in arr[:,i]];w=[float(x) for x in arr[:,j]]
        powers=[a*b for a,b in zip(t,w)]
        expected={'min_signed_torque':min(range(len(t)),key=t.__getitem__),
                  'max_signed_torque':max(range(len(t)),key=t.__getitem__),
                  'max_abs_torque':max(range(len(t)),key=lambda k:abs(t[k])),
                  'max_abs_speed':max(range(len(t)),key=lambda k:abs(w[k])),
                  'max_positive_or_least_negative_power':max(range(len(t)),key=powers.__getitem__),
                  'min_signed_power':min(range(len(t)),key=powers.__getitem__)}
        for field,k in expected.items():
            point=s[field]
            test.assertEqual(point['sample_index'],k)
            for key,value in (('time_s',arr[k,2]),('torque_Nm',t[k]),('speed_rad_s',w[k]),('power_W',powers[k])):
                test.assertEqual(point[key],value)
            if rounded is not None:
                values=[float(v) for v in rounded[k].split(b',')]
                test.assertEqual(values[1],k)
                # CSV uses 12 significant digits; extrema chosen on unrounded
                # values, never reselect a rounded near-tie.
                for a,b in ((values[2],point['time_s']),(values[i],t[k]),(values[j],w[k]),(values[i]*values[j],powers[k])):
                    test.assertTrue(math.isclose(a,b,rel_tol=2e-11,abs_tol=1e-12))
        test.assertEqual(s['has_positive_power'],any(p>0 for p in powers))
        test.assertEqual(s['has_negative_power'],any(p<0 for p in powers))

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
            cycle_remote=row['hypothetical_cycle']['ports']['j2_remote_ideal']
            if key in groups:self.assertEqual((remote,cycle_remote),groups[key])
            groups[key]=(remote,cycle_remote)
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
                        raw=encode(arr)
                        self.assertEqual(hashlib.sha256(raw).hexdigest(),record['trace_csv_rows_sha256'])
                        check_extrema(self,arr,record['ports'],raw)
                        dwell=1. if p==3. else 2.35
                        cyc=cycle_array(m,p,T,dwell,setting,prepared,record['trace_index'],arr)
                        cs=record['hypothetical_cycle'];duration=2*(T+dwell)
                        self.assertEqual(cs['sampled_node_count'],2003)
                        self.assertAlmostEqual(cs['cycle_time_s'],3. if p==3. else 6.)
                        self.assertAlmostEqual(cs['cycles_per_min'],20. if p==3. else 10.)
                        self.assertAlmostEqual(cs['moving_time_fraction'],2*T/duration)
                        self.assertIsNone(cs['actual_duty_cycle'])
                        expected_times=[T*k/1000 for k in range(1001)]+[T+dwell]+[T+dwell+T*k/1000 for k in range(1,1001)]+[duration]
                        np.testing.assert_allclose(cyc[:,2],expected_times,rtol=0,atol=1e-14)
                        for k in (0,1000,1001,2001,2002):
                            np.testing.assert_array_equal(cyc[k,[5,6,7,8,13,14,16]],[0.]*7)
                        for i,j in ((1000,1001),(2001,2002)):
                            np.testing.assert_array_equal(cyc[i,3:],cyc[j,3:])
                        np.testing.assert_allclose(cyc[1000,3:9],cyc[1001,3:9])
                        np.testing.assert_allclose(cyc[-2,3:9],cyc[-1,3:9])
                        np.testing.assert_allclose(cyc[1002:-1,3:5],arr[-2::-1,3:5])
                        np.testing.assert_allclose(cyc[1002:-1,5:7],-arr[-2::-1,5:7])
                        np.testing.assert_allclose(cyc[1002:-1,7:9],arr[-2::-1,7:9])
                        check_extrema(self,cyc,{n:z['extrema'] for n,z in cs['ports'].items()})
                        for n,(i,j) in PORTS.items():
                            z=cs['ports'][n]
                            times=cyc[:,2].tolist();torques=cyc[:,i].tolist();speeds=cyc[:,j].tolist()
                            power=[a*b for a,b in zip(torques,speeds)]
                            def integral(y):return math.fsum((b-a)*(f+g)/2 for a,b,f,g in zip(times,times[1:],y,y[1:]))
                            clip_pos=integral([max(p,0.) for p in power]);clip_neg=integral([max(-p,0.) for p in power])
                            # Independent scalar integration of positive/negative triangles.
                            pp=[];nn=[]
                            for ta,tb,pa,pb in zip(times,times[1:],power,power[1:]):
                                d=tb-ta
                                if pa*pb<0:
                                    zero=ta+d*abs(pa)/(abs(pa)+abs(pb))
                                    pp.append((zero-ta)*pa/2 if pa>0 else (tb-zero)*pb/2)
                                    nn.append(-(zero-ta)*pa/2 if pa<0 else -(tb-zero)*pb/2)
                                else:
                                    pp.append(d*(max(pa,0)+max(pb,0))/2)
                                    nn.append(d*(max(-pa,0)+max(-pb,0))/2)
                            pos=math.fsum(pp);neg=math.fsum(nn)
                            self.assertAlmostEqual(z['clipped_sample_trapezoid_positive_J'],clip_pos,places=10)
                            self.assertAlmostEqual(z['clipped_sample_trapezoid_negative_J'],clip_neg,places=10)
                            self.assertAlmostEqual(z['clipped_minus_split_positive_J'],clip_pos-pos,places=10)
                            self.assertAlmostEqual(z['clipped_minus_split_negative_J'],clip_neg-neg,places=10)
                            self.assertAlmostEqual(pos-neg,integral(power),places=10)
                            if n.endswith('_load') or n=='j2_remote_ideal':self.assertAlmostEqual(pos-neg,0.,places=9)
                            else:self.assertGreaterEqual(pos-neg,-1e-9)
                            if name=='corotation' and n=='j2_remote_ideal':self.assertEqual((pos,neg),(0.,0.))
                            self.assertAlmostEqual(z['time_weighted_rms_torque_Nm'],math.sqrt(integral([t*t for t in torques])/duration),places=10)
                            self.assertAlmostEqual(z['positive_mechanical_energy_J'],pos,places=10)
                            self.assertAlmostEqual(z['negative_mechanical_energy_magnitude_J'],neg,places=10)
                            self.assertAlmostEqual(z['net_mechanical_energy_J'],pos-neg,places=10)
                            self.assertAlmostEqual(z['mean_absolute_mechanical_power_W'],(pos+neg)/duration,places=10)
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
                            # Return visits the same state with reversed velocity;
                            # recompute directional loss independently.
                            if k<1000:
                                returned=cyc[2001-k]
                                rprimary=[]
                                for load,vel,ratio in zip(loads,(-w1,-w2),(m.drive.N1,m.drive.N2)):
                                    coeff=1/m.drive.efficiency-1 if load*vel>=0 else 1-m.drive.efficiency
                                    loss=coeff*abs(load)*math.copysign(1,vel) if abs(vel)>1e-8 else 0.
                                    rprimary.append((load+loss)/ratio)
                                np.testing.assert_allclose(returned[3:], [q1,q2,-w1,-w2,a1,a2,*rprimary,*loads,-m.drive.N1*w1,-m.drive.N2*w2,distal,w1-w2,*balance,*extras],rtol=1e-10,atol=1e-9)

    def test_split_work_crossing(self):
        for a,b in ((2.,-1.),(-1.,2.)):
            pos,neg=split_linear_work(np.array([a,b]),np.array([3.]))
            self.assertAlmostEqual(pos,2.)
            self.assertAlmostEqual(neg,.5)
        self.assertEqual(split_linear_work(np.array([0.,2.,0.]),np.array([1.,2.])),(3.,0.))

    def test_gzip_validation_negative_cases(self):
        # Small fixture with production block size and metadata format.
        arr=np.zeros((N,len(COLUMNS)));arr[:,1]=np.arange(N)
        raw=encode(arr)
        record=dict(trace_index=0,sample_count=N,trace_csv_rows_sha256=hashlib.sha256(raw).hexdigest())
        report=dict(study_version='fixture',parent_manifest=dict(canonical_report_sha256='parent'),
                    catalogue_sha256='catalogue',trace_count=1,sample_row_count=N,traces=[record],
                    uncompressed_csv_sha256=hashlib.sha256(HEADER+raw).hexdigest())
        mf=manifest(report)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'trace.gz'
            def write(data):path.write_bytes(gzip.compress(data,mtime=0))
            write(HEADER+raw)
            self.assertEqual(verify_gzip(path,report,mf)['sample_row_count'],N)
            lines=raw.splitlines(keepends=True)
            changed=lines[0].replace(b',0,0,',b',0,1,',1)
            self.assertNotEqual(changed,lines[0])
            for data in (b'bad\n'+raw,HEADER+b''.join(lines[:-1]),HEADER+lines[1]+lines[0]+b''.join(lines[2:]),HEADER+changed+b''.join(lines[1:]),HEADER+raw+lines[0]):
                write(data)
                with self.assertRaises(ValueError):verify_gzip(path,report,mf)
            write(HEADER+raw);path.write_bytes(path.read_bytes()[:-5])
            with self.assertRaises((EOFError,OSError,ValueError)):verify_gzip(path,report,mf)
            write(HEADER+raw)
            with self.assertRaises(ValueError):verify_gzip(path,report,{**mf,'canonical_report_sha256':'wrong'})

if __name__=='__main__':unittest.main()
