import math
import unittest
from envelope import ROOT
from transmission_evidence_ledger import read_json
from supported_spur_allocation import support_rows
from spur_support_evidence import observations

class SupportedSpurAllocationTests(unittest.TestCase):
    def test_report(self):
        load=lambda n:read_json(ROOT/'results'/n)
        r=load('cad_supported_spur_allocation.json')
        support=load('cad_spur_support_evidence.json');offset=load('cad_positive_offset_spur.json')
        web=load('cad_webbed_spur_reference.json');parent=load('cad_evidence_mass_tip.json')
        src=read_json(ROOT/'bom/spur_support_catalogue.json')
        motors={x['id']:x for x in read_json(ROOT/'bom/motor_catalogue_observations.json')['observations']}
        sl={tuple(x['source_identity']):x for x in support['layouts']}
        sc={tuple(x['source_identity']):x for x in support['cases']}
        oc={tuple(x['source_identity']):x for x in offset['cases']}
        wc={tuple(x['source_identity']):x for x in web['cases']}
        pp={(x['case_id'],x['design_id']):x for x in parent['cases'] if x['scenario']=='G_tip_compact'}
        self.assertEqual((r['candidate_count'],r['cycle_count'],r['stop_count']),(3456,248832,663552))
        self.assertEqual(len(r['candidates']),3456)
        self.assertEqual({tuple(x['source_identity']) for x in r['candidates']},{(*k,f) for k in sc for f in (.25,.75)})
        self.assertEqual(r['physical_gates'],'OPEN')
        self.assertFalse(r['hardware_motion_authorized']);self.assertFalse(r['mass_reference_is_exclusion'])
        self.assertEqual(r['actual_qualified_ids'],[])
        by={}
        for x in r['candidates']:
            k=tuple(x['source_identity']);frac=k[-1];s=sc[k[:-1]];p=oc[k[:-2]];g=wc[k[:-3]]['geometry'];N=k[3]
            lk=tuple(s['layout_identity']);c=sl[lk]['cartridge']
            self.assertEqual(x['parent_candidate_id'],p['id']);self.assertEqual(tuple(x['support_source_identity']),k[:-1]);self.assertEqual(tuple(x['layout_identity']),lk)
            self.assertEqual(x['assumed_effective_bearing_spin_mass_fraction'],frac)
            rows={a['name']:a for a in x['added_rows']}
            self.assertEqual(len(rows),7);self.assertEqual(len(x['added_rows']),7)
            M=0.;I=0.;spin=0.;pos=g['motor_axis_upper_x_m']
            for a in c['stock_parts']:
                v=a['envelope'];row=rows[v['name']]
                self.assertAlmostEqual(row['mass_kg'],a['mass_kg'],places=12)
                self.assertAlmostEqual(row['I_com_kgm2'],a['polar_inertia_kgm2'],places=12)
                M+=row['mass_kg'];I+=row['I_com_kgm2']
                if v['owner']=='spin':spin+=row['I_com_kgm2']
            for i in range(2):
                for label,f in (('effective_spin',frac),('effective_fixed',1-frac)):
                    a=rows['support_bearing_'+str(i)+'_'+label]
                    self.assertAlmostEqual(a['mass_kg'],.022*f,places=12)
                    self.assertAlmostEqual(a['I_com_kgm2'],.022*f*116e-6,places=12)
                    M+=a['mass_kg'];I+=a['I_com_kgm2']
                    if label=='effective_spin':spin+=a['I_com_kgm2']
            for a in rows.values():
                self.assertEqual(a['owner'],'upper')
                self.assertAlmostEqual(a['x_m'],pos,places=12)
                self.assertEqual(a['y_m'],0.)
            self.assertAlmostEqual(M,s['added_support_stock_reference_kg'],places=12)
            self.assertAlmostEqual(spin,x['added_spin_inertia_kgm2'],places=12)
            J=p['spin_polar_inertia_kgm2']+spin
            self.assertAlmostEqual(J,x['spin_polar_inertia_kgm2'],places=12)
            mu,cu,Iu=p['upper_mass_com_I'];mf,cf,If=p['fore_mass_com_I']
            new=mu+M;cen=(mu*cu+M*pos)/new
            Ic=Iu+mu*(cu-cen)**2+I+M*(pos-cen)**2
            for v,e in zip(x['upper_mass_com_I'],(new,cen,Ic)):self.assertAlmostEqual(v,e,places=12)
            self.assertEqual(x['fore_mass_com_I'],p['fore_mass_com_I'])
            z=x['metrics'];self.assertAlmostEqual(z['moving_allocation_kg'],new+mf,places=12)
            self.assertAlmostEqual(z['moving_allocation_kg'],s['arithmetic_partial_mass_kg'],places=12)
            self.assertEqual((x['cycle_count'],x['stop_count']),(72,192))
            self.assertEqual((x['comparison_detail']['matched_cycle_count'],x['comparison_detail']['stop_count']),(24,192))
            self.assertAlmostEqual(x['mesh_reference']['output_torque_triangle_Nm'],p['mesh_reference']['output_torque_triangle_Nm'],places=10)
            m=motors[k[2]]
            self.assertAlmostEqual(z['motor_peak_utilization'],x['normal_peak_witness']['motor_peak_shaft_Nm']/m['peak_torque_Nm'])
            self.assertAlmostEqual(z['matched_motor_rms_utilization'],x['matched_rms_witness']['motor_rms_shaft_Nm']/m['rated_torque_Nm'])
            F=[];Q=[];B=[];T=[]
            for st in pp[k[:2]]['stops']:
                a=st['bounds']['absolute_acceleration_box_rad_s2'];v=st['bounds']['absolute_speed_box_rad_s'];mt=st['payload_kg']+.15
                S=new*cen+(mf+mt)*.24;D=mf*cf+mt*.2
                h1=math.hypot(a[0],v[0]**2);h2=math.hypot(a[1],v[1]**2)
                A=Ic+new*cen**2+(mf+mt)*.24**2;C=If+mf*cf**2+mt*.2**2;H=.24*D
                q1=A*a[0]+H*h2+9.81*S;q2=C*a[1]+H*h1+9.81*D
                F.append(9.81*(new+mf+mt)+S*h1+D*h2)
                Q.append(q1+q2+N*J*sum(a))
                T.append(q2+1)
                B.append((q2+1)/(.95*N)+J*((1+N)*a[0]+N*a[1]))
            self.assertAlmostEqual(z['max_stop_moving_force_triangle_N'],max(F),places=10)
            self.assertAlmostEqual(z['max_stop_whole_moment_triangle_Nm'],max(Q),places=10)
            self.assertAlmostEqual(x['stop_motor_witness']['motor_shaft_triangle_Nm'],max(B),places=10)
            self.assertAlmostEqual(x['stop_mesh_witness']['transmitted_output_torque_triangle_Nm'],max(T),places=10)
            self.assertAlmostEqual(z['motor_stop_triangle_utilization'],max(B)/m['peak_torque_Nm'],places=10)
            self.assertEqual(x['scalar_reference_met'],all(z[f]<=1 for f in ('motor_peak_utilization','matched_motor_rms_utilization','motor_stop_triangle_utilization')))
            self.assertFalse(x['actual_qualified']);self.assertFalse(x['actual_mass_ownership_reconciled'])
            self.assertIsNone(x['actual_installed_mass_kg']);self.assertIsNone(x['actual_complete_BOM']);self.assertIsNone(x['actual_complete_cost_JPY'])
            for f in ('cycle_results_sha256','stop_results_sha256'):
                self.assertEqual(len(x[f]),64);self.assertTrue(all(ch in '0123456789abcdef' for ch in x[f]))
            by[k]=x
        for k in sc:
            a,b=by[(*k,.25)],by[(*k,.75)]
            self.assertAlmostEqual(a['metrics']['moving_allocation_kg'],b['metrics']['moving_allocation_kg'],places=12)
            self.assertAlmostEqual(b['spin_polar_inertia_kgm2']-a['spin_polar_inertia_kgm2'],.044*.5*116e-6,places=12)
            self.assertGreater(b['metrics']['max_stop_whole_moment_triangle_Nm'],a['metrics']['max_stop_whole_moment_triangle_Nm'])
        for frac,ext in ((.25,((41.583987047735,46.174558398426),(3.350765450528,8.384734109992),(.588677537438,1.477031045052),(4.007676858733,9.980263623185))),(.75,((41.584142719735,46.174947578426),(3.350728934832,8.384697594296),(.588652475747,1.477005979960),(4.008104956733,9.980458213185)))):
            cohort=[x for k,x in by.items() if k[-1]==frac]
            self.assertEqual([sum(x['metrics'][f]<=1 for x in cohort) for f in ('motor_peak_utilization','matched_motor_rms_utilization','motor_stop_triangle_utilization')],[1152,1440,864])
            self.assertEqual(sum(x['scalar_reference_met'] for x in cohort),864)
            vals=([x['metrics']['max_stop_whole_moment_triangle_Nm'] for x in cohort],
                  [x['normal_peak_witness']['motor_peak_shaft_Nm'] for x in cohort],
                  [x['matched_rms_witness']['motor_rms_shaft_Nm'] for x in cohort],
                  [x['stop_motor_witness']['motor_shaft_triangle_Nm'] for x in cohort])
            for v,(lo,hi) in zip(vals,ext):
                self.assertAlmostEqual(min(v),lo,places=7)
                self.assertAlmostEqual(max(v),hi,places=7)
        for name,lo,hi in (
            ('moving_allocation_kg',1.063917541215,2.664721956837),
            ('max_matched_positive_net_mechanical_work_J',10.824964212186,12.957591691973),
            ('max_matched_net_mechanical_power_W',48.469648647185,62.925295823743),
            ('max_stop_moving_force_triangle_N',105.187781071930,126.910521457507)):
            v=[x['metrics'][name] for x in by.values()]
            self.assertAlmostEqual(min(v),lo,places=7)
            self.assertAlmostEqual(max(v),hi,places=7)
        import numpy as np
        for frac,p in zip((.25,.75),r['profiles']):
            group={x['id']:x for k,x in by.items() if k[-1]==frac}
            rank=p['ranking'];obj=p['profile']['objectives']
            self.assertEqual(p['profile']['id'],'support_spin_'+str(frac))
            self.assertEqual(rank['eligible_count'],1728);self.assertFalse(rank['release_authority'])
            self.assertEqual(set(p['candidate_ids']),set(group))
            ids=list(group);A=np.array([[group[k]['metrics'][f]*(1 if d=='min' else -1) for f,d in obj.items()] for k in ids])
            w={}
            for i,k in enumerate(ids):
                mask=np.all(A<=A[i],axis=1)&np.any(A<A[i],axis=1)
                values=sorted(j for j,keep in zip(ids,mask) if keep)
                if values:w[k]=values
            self.assertEqual(rank['conditional_front_ids'],sorted(set(ids)-set(w)))
            self.assertEqual(rank['dominated_by'],w)

if __name__=='__main__':unittest.main()
