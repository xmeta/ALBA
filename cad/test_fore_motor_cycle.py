import math
import numpy as np
import unittest
from itertools import product
from fore_motor_cycle import cycle
from drive_intake_traces import prepare
from envelope import ROOT,load_model
from transmission_evidence_ledger import read_json

def independent_cycle(c,b):
    m1,c1,I1=c['upper_mass_com_I'];m2,c2,I2=c['fore_mass_com_I']
    p=b['payload_kg'];T=b['T_s'];setting=b['setting_kg'];D=b['relative_drag_Nm'];mt=p+.15
    d=np.array({'corotation':(1,1),'counterrotation':(1,-1),'shoulder_only':(1,0),'forearm_only':(0,1)}[b['move']])*math.pi/3
    t=np.linspace(0,1,1001)
    q=(10*t**3-15*t**4+6*t**5)[:,None]*d
    v=(30*t**2-60*t**3+30*t**4)[:,None]*d/T
    a=(60*t-180*t**2+120*t**3)[:,None]*d/T**2
    dwell=1. if p==3 else 2.35
    time=np.r_[T*t,T+dwell,T+dwell+T*t[1:],2*(T+dwell)]
    def stack(x,sign=1):return np.concatenate((x,x[-1:],sign*x[::-1][1:],x[:1]))
    q,v,a=stack(q),stack(v,-1),stack(a)
    N=np.array([3.,2.5]);A=I1+m1*c1*c1+(m2+mt)*.24**2+.002
    B=I2+m2*c2*c2+mt*.2**2+.004;H=.24*(m2*c2+mt*.2)
    G=np.array([9.81*(m1*c1+(m2+mt)*.24-.95*setting*.24),9.81*(m2*c2+mt*.2-.95*setting*.2)])
    delta=q[:,0]-q[:,1];h=H*np.cos(delta);s=H*np.sin(delta)
    rel=v[:,1]-v[:,0];drag=np.where(abs(rel)>1e-8,D*np.sign(rel),0.)
    load=np.column_stack((A*a[:,0]+h*a[:,1]+s*v[:,1]**2-drag,B*a[:,1]+h*a[:,0]-s*v[:,0]**2+drag))+G*np.cos(q)
    loss=np.where(abs(v)>1e-8,np.where(load*v>=0,1/.95-1,1-.95)*abs(load)*np.sign(v),0.)
    torque=(load+loss)/N+N*.000529*a
    mechanical=torque*N*v
    bus=np.sum(np.where(mechanical>=0,mechanical/.95,mechanical*.95)+(torque/.53)**2,axis=1)
    dt=np.diff(time);duration=time[-1]
    rms=np.sqrt(np.sum(dt[:,None]*(torque[:-1]**2+torque[1:]**2)/2,axis=0)/duration)
    pos=neg=0.
    for x,y,h in zip(bus[:-1],bus[1:],dt):
        if x*y<0:
            pos+=h*max(x,y)**2/(2*abs(x-y));neg+=h*min(x,y)**2/(2*abs(x-y))
        else:
            pos+=h*max(0.,x+y)/2;neg+=h*max(0.,-x-y)/2
    return np.max(abs(torque),axis=0),rms,max(0.,float(max(bus))),max(0.,float(-min(bus))),pos,neg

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
        total=passed=rated=0;groups={}
        for c in r['cases']:
            old=by[c['case_id']]
            self.assertEqual(c['fore_mass_com_I'],old['fore_mass_com_I']);self.assertEqual(c['upper_mass_com_I'],parents[old['upstream_design_key']['parent_case_id']])
            self.assertAlmostEqual(c['upper_mass_com_I'][0]+c['fore_mass_com_I'][0],c['total_allocated_mass_kg'])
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
                op,orr,oP,oR,oE,oN=independent_cycle(c,b)
                np.testing.assert_allclose(peak,op,atol=1e-8,rtol=1e-10);np.testing.assert_allclose(rms,orr,atol=1e-8,rtol=1e-10)
                for x,y in ((P,oP),(R,oR),(pos,oE),(neg,oN)):self.assertAlmostEqual(x,y,places=7)
                self.assertEqual(b['rated_torque_rms_reference_met'],max(rms)<=m.motor.rated_torque)
                self.assertEqual(b['peak_phase_current_reference_met'],max(b['motor_peak_abs_phase_current_A'])<=m.motor.peak_current)
                self.assertEqual(b['mean_positive_bus_power_reference_met'],pos/duration<=m.power.continuous_power)
                rated+=b['rated_torque_rms_reference_met'];groups.setdefault((p,b['setting_kg'],b['relative_drag_Nm']),[]).append((c['case_id'],b))
                self.assertFalse(b['actual_guard_approved']);passed+=expected;total+=1
        self.assertEqual((total,passed,rated),(1152,1152,1056));self.assertEqual(r['cycle_count'],total);self.assertEqual(r['sampled_model_guard_pass_count'],passed)
        self.assertEqual(len(r['summary']),18);self.assertEqual({(x['payload_kg'],x['setting_kg'],x['relative_drag_Nm']) for x in r['summary']},set(groups))
        for x in r['summary']:
            g=groups[x['payload_kg'],x['setting_kg'],x['relative_drag_Nm']];self.assertEqual(x['cycle_count'],len(g))
            for key,flag in (('sampled_guard_pass_count','model_sampled_peak_guard_at_min_bus'),('rated_rms_reference_pass_count','rated_torque_rms_reference_met'),('peak_phase_current_reference_pass_count','peak_phase_current_reference_met'),('mean_positive_bus_power_reference_pass_count','mean_positive_bus_power_reference_met')):
                self.assertEqual(x[key],sum(b[flag] for _,b in g))
            self.assertEqual(set(x['extrema']),{'motor_peak_abs_torque_Nm','motor_rms_torque_Nm','motor_peak_abs_phase_current_A','bus_peak_source_W','bus_peak_regeneration_W','mean_positive_bus_power_W'})
            for key,record in x['extrema'].items():
                val,cid,move=max((max(b[key]) if isinstance(b[key],list) else b[key],i,b['move']) for i,b in g)
                self.assertEqual((record['value'],record['case_id'],record['move']),(val,cid,move))
                b=next(b for i,b in g if i==cid and b['move']==move);self.assertEqual(record['motor_axes'],[i+1 for i,v in enumerate(b[key]) if v==val] if isinstance(b[key],list) else [])

if __name__=='__main__':unittest.main()
