import itertools
import math
import unittest
import numpy as np
from envelope import ROOT,load_model
from transmission_evidence_ledger import read_json
from spur_elbow_reference import gear_blank,layout,torques,report

class SpurElbowReferenceTests(unittest.TestCase):
    def test_geometry_and_spin(self):
        for N,width,hub in itertools.product((2,3,5),(6.,10.),(20.5,23.)):
            pin=gear_blank(20,6.,width);wheel=gear_blank(20*N,hub,width)
            for z,n,b in ((pin,20,6.),(wheel,20*N,hub)):
                R=.75*(n+2);M=math.pi*(R**2-b**2)*width*7850e-9
                self.assertEqual(z['outer_radius_mm'],R);self.assertEqual(z['pitch_radius_mm'],.75*n)
                self.assertAlmostEqual(z['blank_mass_kg'],M,places=12)
                self.assertAlmostEqual(z['blank_polar_inertia_kgm2'],M*(R**2+b**2)/2e6,places=12)
        # Independent coordinate Jacobian: phi2=q1+q2, motor
        # absolute angle=q1-N*q2. Kinetic energy correction to q1,q2.
        tau=np.array([[4.,8.],[-3.,5.],[5.,-4.],[2.,6.]])
        w=np.array([[2.,-1.],[1.,3.],[-2.,-1.],[1.,1.]])
        a=np.array([[4.,1.],[-1.,5.],[3.,-2.],[3.,4.]])
        for N in (2,3,5):
            J=.000529
            for eta in (1.,.95):
                s,m,v,p,loss,err=torques(tau,w,a,N,J,eta)
                self.assertLessEqual(err,1e-10)
                for k in range(len(w)):
                    qd=np.array([w[k,0],w[k,1]-w[k,0]])
                    qdd=np.array([a[k,0],a[k,1]-a[k,0]])
                    B=np.array([1.,-N])
                    correction=J*(np.outer(B,B)-np.diag([1.,0.]))@qdd
                    q=np.array([sum(tau[k]),tau[k,1]])+correction
                    self.assertAlmostEqual(s[k],q[0]);self.assertAlmostEqual(v[k],-N*qd[1])
                    self.assertAlmostEqual(p[k],q@qd)
                    expected=q[1]/(-N)
                    out=tau[k,1]*qd[1]
                    if abs(qd[1])>1e-8:
                        expected+=(-tau[k,1]/N)*((1/eta if out>=0 else eta)-1)
                    self.assertAlmostEqual(m[k],expected)
                    self.assertGreaterEqual(loss[k],-1e-10)
                    self.assertAlmostEqual(s[k]*qd[0]+m[k]*v[k],p[k]+loss[k])

    def test_report(self):
        load=lambda n:read_json(ROOT/'results'/n)
        r=load('cad_spur_elbow_reference.json');p=load('cad_evidence_mass_tip.json')
        src=read_json(ROOT/'bom/motor_catalogue_observations.json')
        obs={x['id']:x for x in src['observations']}
        parents={(x['case_id'],x['design_id']):x for x in p['cases'] if x['scenario']=='G_tip_compact'}
        self.assertEqual((r['candidate_count'],r['cycle_count'],r['stop_count']),(144,10368,27648))
        self.assertEqual(r['physical_gates'],'OPEN');self.assertFalse(r['hardware_motion_authorized']);self.assertFalse(r['mass_reference_is_exclusion'])
        self.assertEqual(r['actual_qualified_ids'],[]);self.assertEqual(r['complete_system_front_ids'],[])
        self.assertEqual({tuple(x['source_identity']) for x in r['cases']},{(*k,m,N,w) for k in parents for m,N,w in itertools.product(('ro80-lite','ro100-lite'),(2,3,5),(6.,10.))})
        self.assertEqual(len(r['cases']),144)
        removed={('upper','remote belt incl. wrap translation'),('fore','rim'),('fore','web'),('fore','flange_negative'),('fore','flange_positive')}
        for x in r['cases']:
            key=tuple(x['source_identity']);mid,N,width=key[2:];o=obs[mid];g=x['geometry'];parent=parents[key[:2]]
            self.assertEqual(g['ratio'],N);self.assertEqual(g['rotation_sign'],-1);self.assertEqual(g['module_mm'],1.5)
            self.assertEqual(g['center_distance_mm'],15*(1+N));self.assertAlmostEqual(g['motor_axis_upper_x_m'],.24-.015*(1+N))
            before={(a['owner'],a['name']):a for a in parent['mass_ledger']};after={(a['owner'],a['name']):a for a in x['mass_ledger']}
            self.assertEqual(set(map(tuple,x['removed_row_ids'])),removed)
            self.assertEqual(len(after),len(x['mass_ledger']));self.assertFalse(set(after)&removed)
            for k in set(before)-removed:self.assertEqual(before[k],after[k])
            self.assertEqual(len(set(after)-set(before)),6)
            pin=g['pinion'];wheel=g['wheel'];hub=wheel['bore_radius_mm']
            self.assertIn(hub,(20.5,23.))
            for a,n,b in ((pin,20,6.),(wheel,20*N,hub)):
                R=.75*(n+2);M=math.pi*(R*R-b*b)*width*7850e-9
                self.assertAlmostEqual(a['blank_mass_kg'],M,places=12);self.assertAlmostEqual(a['blank_polar_inertia_kgm2'],M*(R*R+b*b)/2e6,places=12)
            J=o['rotor_inertia_kgm2']+pin['blank_polar_inertia_kgm2']
            self.assertAlmostEqual(g['spin_polar_inertia_kgm2'],J,places=12)
            z=x['metrics'];self.assertAlmostEqual(z['moving_allocation_kg'],parent['reconciliation']['moving_link_allocation_kg']-sum(before[k]['mass_kg'] for k in removed)+o['kit_mass_kg']+.02+pin['blank_mass_kg']+wheel['blank_mass_kg'],places=12)
            for owner,field in (('upper','upper_mass_com_I'),('fore','fore_mass_com_I')):
                rr=[a for a in after.values() if a['owner']==owner];M=sum(a['mass_kg'] for a in rr)
                C=sum(a['mass_kg']*a['x_m'] for a in rr)/M
                I=sum(a['I_com_kgm2']+a['mass_kg']*(a['x_m']**2+a.get('y_m',0.)**2) for a in rr)-M*C*C
                for a,b in zip(x[field],(M,C,I)):self.assertAlmostEqual(a,b,places=12)
            cy=x['cycles'];st=x['stops'];self.assertEqual((len(cy),len(st)),(72,192))
            self.assertEqual({(a['payload_kg'],a['setting_kg'],a['move'],a['drag_Nm']) for a in cy},
                set(itertools.product((3.,5.),(0.,3.,5.),('corotation','counterrotation','shoulder_only','forearm_only'),(0.,.25,1.))))
            for a in cy:
                self.assertEqual(a['sample_count'],2003)
                self.assertLess(abs(a['net_work_residual_J']),1e-5)
                self.assertGreaterEqual(a['transmission_loss_reference_J'],0.)
                self.assertLessEqual(a['virtual_work_error_W'],1e-10)
                v=1.875*math.pi/3/(.5 if a['payload_kg']==3. else .65)
                f={'corotation':0,'counterrotation':2,'shoulder_only':1,'forearm_only':1}[a['move']]
                self.assertAlmostEqual(a['motor_peak_relative_speed_rad_s'],N*f*v)
            mu,cu,Iu=x['upper_mass_com_I'];mf,cf,If=x['fore_mass_com_I']
            for a,b in zip(st,parent['stops']):
                for k in ('payload_kg','setting_kg','pose','ray'):self.assertEqual(a[k],b[k])
                V=b['bounds']['absolute_speed_box_rad_s'];alpha=b['bounds']['absolute_acceleration_box_rad_s2'];mt=b['payload_kg']+.15
                A=Iu+mu*cu**2+(mf+mt)*.24**2;B=If+mf*cf**2+mt*.2**2;H=.24*(mf*cf+mt*.2)
                t1=A*alpha[0]+H*math.hypot(alpha[1],V[1]**2)+9.81*(mu*cu+(mf+mt)*.24)
                t2=B*alpha[1]+H*math.hypot(alpha[0],V[0]**2)+9.81*(mf*cf+mt*.2)
                self.assertAlmostEqual(a['shoulder_output_triangle_Nm'],t1+t2+N*J*sum(alpha))
                self.assertAlmostEqual(a['motor_shaft_triangle_Nm'],(t2+1)/(.95*N)+J*((1+N)*alpha[0]+N*alpha[1]))
                self.assertAlmostEqual(a['motor_relative_speed_triangle_rad_s'],N*sum(V))
            matched=[a for a in cy if a['payload_kg']==a['setting_kg']]
            peak=max(a['motor_peak_shaft_Nm'] for a in cy);rms=max(a['motor_rms_shaft_Nm'] for a in matched);stop=max(a['motor_shaft_triangle_Nm'] for a in st)
            self.assertEqual(z['motor_peak_utilization'],peak/o['peak_torque_Nm'])
            self.assertEqual(z['matched_motor_rms_utilization'],rms/o['rated_torque_Nm'])
            self.assertEqual(z['motor_stop_triangle_utilization'],stop/o['peak_torque_Nm'])
            self.assertEqual(x['scalar_peak_reference_met'],peak<=o['peak_torque_Nm'])
            self.assertEqual(x['scalar_matched_rms_reference_met'],rms<=o['rated_torque_Nm'])
            self.assertEqual(x['scalar_stop_triangle_reference_met'],stop<=o['peak_torque_Nm'])
            self.assertEqual(z['shoulder_stop_triangle_Nm'],max(a['shoulder_output_triangle_Nm'] for a in st))
            self.assertEqual(z['matched_positive_mechanical_input_work_J'],max(a['positive_total_mechanical_input_work_J'] for a in matched))
            self.assertEqual(z['wheel_blank_face_width_mm'],width)
            self.assertFalse(x['actual_qualified']);self.assertIsNone(x['actual_complete_BOM']);self.assertIsNone(g['actual_fit'])
        cases=r['cases']
        fields=('scalar_peak_reference_met','scalar_matched_rms_reference_met','scalar_stop_triangle_reference_met','rated_speed_scalar_reference_met')
        self.assertEqual([sum(x[k] for x in cases) for k in fields],[96,120,72,144])
        self.assertEqual(sum(all(x[k] for k in fields) for x in cases),72)
        fixed=(
            ([x['metrics']['moving_allocation_kg'] for x in cases],.986367120419,2.535921696394),
            ([q['motor_peak_shaft_Nm'] for x in cases for q in [max(x['cycles'],key=lambda y:y['motor_peak_shaft_Nm'])]],3.354160759,8.384714564),
            ([max(q['motor_rms_shaft_Nm'] for q in x['cycles'] if q['payload_kg']==q['setting_kg']) for x in cases],.591008012,1.477017628),
            ([max(q['motor_shaft_triangle_Nm'] for q in x['stops']) for x in cases],4.011158196,9.980052595),
            ([x['metrics']['shoulder_stop_triangle_Nm'] for x in cases],41.392069947,45.921142928),
            ([x['metrics']['matched_positive_mechanical_input_work_J'] for x in cases],10.744867770,12.843249523),
        )
        for vals,lo,hi in fixed:
            self.assertAlmostEqual(min(vals),lo,places=7)
            self.assertAlmostEqual(max(vals),hi,places=7)
        pr=r['profiles'][0];rr=pr['ranking'];obj=pr['profile']['objectives'];cases=r['cases']
        self.assertEqual(rr['eligible_count'],144);self.assertFalse(rr['release_authority'])
        def dom(a,b):
            d=[(a['metrics'][k]-b['metrics'][k])*(1 if v=='min' else -1) for k,v in obj.items()]
            return max(d)<=0 and min(d)<0
        w={a['id']:sorted(b['id'] for b in cases if dom(b,a)) for a in cases}
        self.assertEqual(rr['conditional_front_ids'],sorted(k for k,v in w.items() if not v))
        self.assertEqual(rr['dominated_by'],{k:v for k,v in w.items() if v})

if __name__=='__main__':unittest.main()
