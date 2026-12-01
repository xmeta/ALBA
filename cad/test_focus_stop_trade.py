import math
import numpy as np
import unittest
from itertools import product
from focus_stop_trade import stop
from envelope import ROOT,load_model
from transmission_evidence_ledger import read_json

def oracle(c,z,s,v):
    m1,c1,I1=c['upper_mass_com_I'];m2,c2,I2=c['fore_mass_com_I']
    T=z['stop_time_s'];mt=z['payload_kg']+.15;setting=z['setting_kg'];D=z['relative_drag_Nm']
    u=np.linspace(0,1,101);initial=np.array(s['initial_velocity_signs'])*v
    q=np.radians(s['initial_pose_deg'])+T*(u-u*u/2)[:,None]*initial
    w=(1-u)[:,None]*initial;a=-initial/T
    N=np.array([3.,2.5]);A=I1+m1*c1*c1+(m2+mt)*.24**2+.002
    B=I2+m2*c2*c2+mt*.2**2+.004;H=.24*(m2*c2+mt*.2)
    G=np.array([9.81*(m1*c1+(m2+mt)*.24-.95*setting*.24),9.81*(m2*c2+mt*.2-.95*setting*.2)])
    delta=q[:,0]-q[:,1];h=H*np.cos(delta);k=H*np.sin(delta)
    rel=w[:,1]-w[:,0];drag=np.where(abs(rel)>1e-8,D*np.sign(rel),0.)
    load=np.column_stack((A*a[0]+h*a[1]+k*w[:,1]**2-drag,B*a[1]+h*a[0]-k*w[:,0]**2+drag))+G*np.cos(q)
    loss=np.where(abs(w)>1e-8,np.where(load*w>=0,1/.95-1,1-.95)*abs(load)*np.sign(w),0.)
    torque=(load+loss)/N+N*.000529*a
    mech=torque*N*w;bus=np.sum(np.where(mech>=0,mech/.95,mech*.95)+(torque/.53)**2,axis=1)
    def energy(x):
        p=n=0.
        for a,b in zip(x[:-1],x[1:]):
            if a*b<0:p+=max(a,b)**2/(2*abs(a-b));n+=min(a,b)**2/(2*abs(a-b))
            else:p+=max(0.,a+b)/2;n+=max(0.,-a-b)/2
        return p*T/100,n*T/100
    peak=np.max(abs(torque),axis=0);P=max(0.,float(max(bus)));R=max(0.,float(-min(bus)))
    angle=np.degrees(q[:,1]-q[:,0]);guard=bool(max(peak)<=12 and P<=2600+1e-8 and P/40<=60+1e-8 and R<=1500+1e-8)
    return peak,P,R,energy(bus),[energy(mech[:,i])[1] for i in range(2)],angle,guard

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
        counts=np.zeros(6,dtype=int)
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
                flags=[]
                for a in samples:
                    peak,P,R,E,brake,angle,guard=oracle(mc,z,a,v)
                    np.testing.assert_allclose(a['motor_peak_abs_torque_Nm'],peak,rtol=1e-10,atol=1e-8)
                    np.testing.assert_allclose([a['bus_peak_source_W'],a['bus_peak_regeneration_W']], [P,R],rtol=1e-10,atol=1e-8)
                    np.testing.assert_allclose([a['source_energy_J'],a['regen_energy_J']],E,rtol=1e-10,atol=1e-8)
                    np.testing.assert_allclose(a['motor_negative_mechanical_energy_J'],brake,rtol=1e-10,atol=1e-8)
                    np.testing.assert_allclose(a['relative_angle_range_deg'],[min(angle),max(angle)],atol=1e-9)
                    inrange=bool(min(angle)>=-150 and max(angle)<=150)
                    self.assertEqual(a['relative_joint_range_sampled'],inrange);self.assertEqual(a['sampled_peak_model_guard'],guard)
                    self.assertEqual(a['peak_phase_reference_met'],bool(max(peak)/.2<=62))
                    counts[:3]+=[guard,inrange,guard and inrange];flags.append((guard,inrange))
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
                g=all(a for a,b in flags);j=all(b for a,b in flags);counts[3:]+=[g,j,g and j]
                self.assertEqual(z['all_listed_stop_samples_relative_joint_range'],j)
                self.assertIsNone(z['actual_combined_feasibility'])
        self.assertEqual(counts.tolist(),[10264,12240,9256,1008,1008,720])

if __name__=='__main__':unittest.main()
