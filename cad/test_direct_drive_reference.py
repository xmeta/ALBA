import itertools
import json
import math
import unittest
import numpy as np
from envelope import ROOT,load_model
from transmission_evidence_ledger import read_json
from direct_drive_reference import coordinates,signed,package

class DirectDriveReferenceTests(unittest.TestCase):
    def test_virtual_work_and_static(self):
        tau=np.array([[3.,7.],[-4.,5.]])
        w=np.array([[2.,-3.],[.5,4.]])
        q,v=coordinates(tau,w,'relative')
        np.testing.assert_array_equal(q,[[10.,7.],[1.,5.]])
        np.testing.assert_array_equal(v,[[2.,-5.],[.5,3.5]])
        np.testing.assert_allclose(np.sum(q*v,axis=1),np.sum(tau*w,axis=1),atol=1e-12)
        m=load_model(ROOT/'config/nominal.toml')
        zero=np.zeros((1,2))
        tau=signed(m,5.,0.,1.,zero,zero,zero)
        a=m.arm;mt=5.+a.tool_mass
        np.testing.assert_allclose(tau,[[9.81*(a.m1*a.c1+(a.m2+mt)*a.L1),9.81*(a.m2*a.c2+mt*a.L2)]])
        # Internal relative drag transfers equal and opposite torque.
        vel=np.array([[1.,-2.]])
        d=signed(m,5.,0.,1.,zero,vel,zero)-signed(m,5.,0.,0.,zero,vel,zero)
        np.testing.assert_allclose(d,[[1.,-1.]])
        for bad in ((.15,.25,35.,35.),(.1,.25,35.,20.5),(.15,True,35.,20.5),(.15,.25,float('nan'),20.5)):
            with self.assertRaises(ValueError):package(*bad)

    def test_report(self):
        r=read_json(ROOT/'results/cad_direct_drive_reference.json')
        p=read_json(ROOT/'results/cad_evidence_mass_tip.json')
        parents={(x['case_id'],x['design_id']):x for x in p['cases'] if x['scenario']=='G_tip_compact'}
        self.assertEqual((r['case_count'],r['cycle_count'],r['stop_count']),(156,11232,29952))
        self.assertEqual(len(r['cases']),156)
        self.assertEqual(r['physical_gates'],'OPEN')
        self.assertFalse(r['hardware_motion_authorized']);self.assertFalse(r['mass_reference_is_exclusion'])
        self.assertEqual(r['actual_qualified_ids'],[])
        specs=list(itertools.product((.15,.25,.4),(.25,.5),(35.,45.)))
        expected={json.dumps([*k,'absolute' if s is None else 'relative',s],separators=(',',':')) for k in parents for s in (None,*specs)}
        by={x['id']:x for x in r['cases']};self.assertEqual(set(by),expected)
        removed={('upper','remote belt incl. wrap translation'),('fore','rim'),('fore','web'),('fore','flange_negative'),('fore','flange_positive')}
        for x in r['cases']:
            k=(x['case_id'],x['design_id']);old=parents[k]
            before={(q['owner'],q['name']):q for q in old['mass_ledger']}
            after={(q['owner'],q['name']):q for q in x['mass_ledger']}
            self.assertEqual(len(after),len(x['mass_ledger']))
            self.assertFalse(x['actual_qualified']);self.assertIsNone(x['actual_complete_BOM']);self.assertIsNone(x['actual_cost_JPY'])
            g=x['package'];relative=x['kind']=='relative'
            if relative:
                mass=g['active_package_mass_kg'];f=g['rotor_mass_fraction'];R=g['outer_radius_mm'];h=g['hub_radius_mm'];rad=(h+R)/2
                self.assertIn(h,(20.5,23.))
                self.assertEqual(g['airgap_center_radius_mm'],rad)
                self.assertEqual(g['rotor_annulus_mm'],[h,rad-.25]);self.assertEqual(g['stator_annulus_mm'],[rad+.25,R])
                self.assertEqual(set(map(tuple,x['removed_row_ids'])),removed)
                self.assertEqual(set(after)&removed,set())
                for key in before.keys()-removed:self.assertEqual(before[key],after[key])
                new={key:q for key,q in after.items() if key not in before}
                e={('fore','direct_rotor_allocation'):(mass*f,0.,h,rad-.25),
                   ('upper','direct_stator_allocation'):(mass*(1-f),.24,rad+.25,R),
                   ('upper','direct_upper_interface_allocation'):(.01,.24,h,R),
                   ('fore','direct_fore_interface_allocation'):(.01,0.,h,R)}
                self.assertEqual(set(new),set(e))
                for key,(M,C,ri,ro) in e.items():
                    q=new[key];self.assertAlmostEqual(q['mass_kg'],M,places=12)
                    self.assertEqual(q['x_m'],C)
                    self.assertAlmostEqual(q['I_com_kgm2'],M*(ri**2+ro**2)/2e6,places=12)
                self.assertIsNone(g['actual_torque_capacity_Nm']);self.assertIsNone(g['actual_motor_sku'])
                self.assertAlmostEqual(x['moving_allocation_kg'],old['reconciliation']['moving_link_allocation_kg']-sum(before[key]['mass_kg'] for key in removed)+mass+.02)
            else:
                self.assertIsNone(g);self.assertEqual(before,after);self.assertEqual(x['removed_row_ids'],[])
                self.assertIsNone(x['required_elbow_stop_torque_density_Nm_kg'])
            for owner,key in (('upper','upper_mass_com_I'),('fore','fore_mass_com_I')):
                rr=[q for q in after.values() if q['owner']==owner];M=sum(q['mass_kg'] for q in rr)
                C=sum(q['mass_kg']*q['x_m'] for q in rr)/M
                I=sum(q['I_com_kgm2']+q['mass_kg']*(q['x_m']**2+q.get('y_m',0.)**2) for q in rr)-M*C*C
                for a,b in zip(x[key],(M,C,I)):self.assertAlmostEqual(a,b,places=12)
            self.assertAlmostEqual(x['moving_allocation_kg'],sum(q['mass_kg'] for q in after.values()))
            cycles=x['cycles'];stops=x['stops'];self.assertEqual((len(cycles),len(stops)),(72,192))
            self.assertEqual({(q['payload_kg'],q['setting_kg'],q['move'],q['drag_Nm']) for q in cycles},
                set(itertools.product((3.,5.),(0.,3.,5.),('corotation','counterrotation','shoulder_only','forearm_only'),(0.,.25,1.))))
            for q in cycles:
                self.assertEqual(q['sample_count'],2003)
                self.assertLessEqual(q['total_signed_power_identity_max_error_W'],1e-10)
                v=1.875*math.pi/3/(.5 if q['payload_kg']==3. else .65)
                a,b={'corotation':(1,1),'counterrotation':(1,-1),'shoulder_only':(1,0),'forearm_only':(0,1)}[q['move']]
                self.assertAlmostEqual(q['output_peak_speed_rad_s'][0],abs(a)*v)
                self.assertAlmostEqual(q['output_peak_speed_rad_s'][1],abs(b-a if relative else b)*v)
            mu,cu,Iu=x['upper_mass_com_I'];mf,cf,If=x['fore_mass_com_I']
            for q,s in zip(stops,old['stops']):
                for key in ('payload_kg','setting_kg','pose','ray'):self.assertEqual(q[key],s[key])
                V=s['bounds']['absolute_speed_box_rad_s'];a=s['bounds']['absolute_acceleration_box_rad_s2']
                mt=s['payload_kg']+.15
                S=mu*cu+(mf+mt)*.24;D=mf*cf+mt*.2
                A=Iu+mu*cu*cu+(mf+mt)*.24**2;B=If+mf*cf*cf+mt*.2**2;H=.24*D
                t1=A*a[0]+H*math.hypot(a[1],V[1]**2)+9.81*S
                t2=B*a[1]+H*math.hypot(a[0],V[0]**2)+9.81*D
                self.assertAlmostEqual(q['output_torque_triangle_Nm'][0],t1+t2 if relative else t1+1.)
                self.assertAlmostEqual(q['output_torque_triangle_Nm'][1],t2+1.)
                self.assertEqual(q['output_speed_triangle_rad_s'],[V[0],V[0]+V[1]] if relative else V)
            v=x['metrics'];matched=[q for q in cycles if q['payload_kg']==q['setting_kg']]
            for name,rr,key in (('peak_output_torque_Nm',cycles,'output_peak_torque_Nm'),
                ('matched_output_rms_Nm',matched,'output_rms_torque_Nm'),('peak_output_speed_rad_s',cycles,'output_peak_speed_rad_s'),
                ('stop_output_torque_triangle_Nm',stops,'output_torque_triangle_Nm'),('stop_output_speed_triangle_rad_s',stops,'output_speed_triangle_rad_s')):
                self.assertEqual(v[name],[max(q[key][i] for q in rr) for i in (0,1)])
            self.assertEqual(v['max_matched_positive_mechanical_work_J'],max(sum(q['output_positive_mechanical_work_J']) for q in matched))
            if relative:
                self.assertAlmostEqual(x['required_elbow_peak_torque_density_Nm_kg'],v['peak_output_torque_Nm'][1]/mass)
                self.assertAlmostEqual(x['required_elbow_stop_torque_density_Nm_kg'],v['stop_output_torque_triangle_Nm'][1]/mass)
        for kind,expected in (
            ('absolute',(.746019359037,.781713589878,21.611070247,21.710020272,16.774147507,16.774534238,23.838834568,23.939620340,18.884034935,18.884447197)),
            ('relative',(.751771164867,1.039865474321,38.508330096,39.415055931,16.772980820,16.775520000,40.848658527,41.772737248,18.882791494,18.885497810))):
            group=[x for x in r['cases'] if x['kind']==kind]
            fields=[[x['moving_allocation_kg'] for x in group]]
            fields.extend([x['metrics'][name][axis] for x in group] for name in ('peak_output_torque_Nm','stop_output_torque_triangle_Nm') for axis in (0,1))
            actual=[v for rr in fields for v in (min(rr),max(rr))]
            for a,b in zip(actual,expected):self.assertAlmostEqual(a,b,places=7)
        self.assertEqual([(g['profile']['id'],g['ranking']['candidate_count'],g['ranking']['eligible_count']) for g in r['profiles']],
                         [('absolute_output_demand_reference',12,12),('relative_output_demand_reference',144,144)])
        for g in r['profiles']:
            cand=g['candidates'];obj=g['profile']['objectives']
            def dom(a,b):
                diff=[a['metrics'][k]-b['metrics'][k] for k in obj]
                return max(diff)<=0 and min(diff)<0
            self.assertEqual(g['ranking']['conditional_front_ids'],sorted(a['id'] for a in cand if not any(dom(b,a) for b in cand)))
            self.assertFalse(g['ranking']['release_authority'])

if __name__=='__main__':unittest.main()
