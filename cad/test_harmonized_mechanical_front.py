import itertools
import json
import math
import unittest
import numpy as np
from envelope import ROOT,load_model
from transmission_evidence_ledger import read_json
from harmonized_mechanical_front import integrate_power,report

class HarmonizedMechanicalFrontTests(unittest.TestCase):
    def test_piecewise_linear(self):
        self.assertEqual(integrate_power([0,2],[-2,2]),(1.,1.,0.))
        self.assertEqual(integrate_power([0,3],[2,-1]),(2.,.5,1.5))
        self.assertEqual(integrate_power([0,2],[0,4]),(4.,0.,4.))
        self.assertEqual(integrate_power([0,2],[-4,0]),(0.,4.,-4.))
        self.assertEqual(integrate_power([0,1,2],[2,-2,2]),(1.,1.,0.))
        for t,p in (([0,0],[1,2]),([0,1],[1,float('nan')]),([0,1],[1]),([0],[1])):
            with self.assertRaises(ValueError):integrate_power(t,p)

    def test_report(self):
        r=read_json(ROOT/'results/cad_harmonized_mechanical_front.json')
        belt=read_json(ROOT/'results/cad_evidence_mass_tip.json')
        cable=read_json(ROOT/'results/cad_tendon_drive_concept.json')
        direct=read_json(ROOT/'results/cad_direct_drive_reference.json')
        integrated=read_json(ROOT/'results/cad_integrated_link_allocations.json')
        self.assertEqual((r['candidate_count'],r['cycle_count'],r['stop_count']),(312,22464,59904))
        self.assertEqual(r['physical_gates'],'OPEN');self.assertFalse(r['hardware_motion_authorized'])
        self.assertFalse(r['mass_reference_is_exclusion']);self.assertEqual(r['complete_system_front_ids'],[])
        self.assertEqual(r['hardware_verified_front_ids'],[]);self.assertEqual(r['actual_qualified_ids'],[])
        bp={(x['case_id'],x['design_id'],x['scenario']):x for x in belt['cases']}
        cp={(x['case_id'],x['design_id'],x['diameter_mm'],x['shell_wall_mm']):x for x in cable['cases']}
        dp={(x['case_id'],x['design_id'],x['package']['active_package_mass_kg'],x['package']['rotor_mass_fraction'],x['package']['outer_radius_mm']):x for x in direct['cases'] if x['kind']=='relative'}
        sources={'belt':bp,'cable':cp,'direct':dp}
        self.assertEqual(tuple(map(len,sources.values())),(72,96,144))
        by={x['id']:x for x in r['candidates']}
        expected={kind+':'+json.dumps(k,separators=(',',':'),ensure_ascii=True) for kind,g in sources.items() for k in g}
        self.assertEqual(set(by),expected);self.assertEqual(len(r['candidates']),312)
        unknown=('complete_installed_mass_kg','complete_cost_JPY','assembled_stiffness_Nm_rad','assembled_TCP_rms_m','actual_cycle_energy_J','actual_thermal_margin_C')
        obj={'moving_allocation_kg':'min','max_matched_positive_net_mechanical_work_J':'min','max_matched_net_mechanical_power_W':'min','max_stop_moving_force_triangle_N':'min','max_stop_whole_moment_triangle_Nm':'min'}
        expected_moves={'corotation':(60,60),'counterrotation':(60,-60),'shoulder_only':(60,0),'forearm_only':(0,60)}
        for x in r['candidates']:
            kind=x['kind'];k=tuple(x['source_identity']);src=sources[kind][k];base=src if kind=='belt' else bp[*k[:2],'G_tip_compact']
            ref=src['reconciliation'] if kind=='belt' else src
            self.assertEqual(x['upper_mass_com_I'],ref['upper_mass_com_I']);self.assertEqual(x['fore_mass_com_I'],ref['fore_mass_com_I'])
            z=x['metrics'];self.assertTrue(all(z[k] is None for k in unknown));self.assertFalse(x['actual_qualified'])
            self.assertTrue(all(v=='OPEN' for v in x['physical_issue_groups'].values()))
            self.assertAlmostEqual(z['moving_allocation_kg'],x['upper_mass_com_I'][0]+x['fore_mass_com_I'][0],places=12)
            cycles=x['cycles'];stops=x['stops'];self.assertEqual((len(cycles),len(stops)),(72,192))
            self.assertEqual({(q['payload_kg'],q['setting_kg'],q['move'],q['drag_Nm']) for q in cycles},
                set(itertools.product((3.,5.),(0.,3.,5.),expected_moves,(0.,.25,1.))))
            for q in cycles:
                self.assertEqual(q['sample_count'],2003)
                self.assertEqual(q['duration_s'],3. if q['payload_kg']==3. else 6.)
                self.assertLessEqual(q['virtual_work_error_W'],1e-10)
                a,b=expected_moves[q['move']];drag=2*q['drag_Nm']*abs(b-a)*math.pi/180
                self.assertAlmostEqual(q['ideal_closed_cycle_drag_work_J'],drag,places=12)
                self.assertAlmostEqual(q['positive_net_mechanical_work_J']-q['negative_net_mechanical_work_magnitude_J'],q['signed_net_mechanical_work_J'],places=11)
                self.assertAlmostEqual(q['quadrature_drag_residual_J'],q['signed_net_mechanical_work_J']-drag,places=12)
                self.assertLess(abs(q['quadrature_drag_residual_J']),1e-5)
                self.assertGreaterEqual(q['positive_net_mechanical_work_J'],0.)
                self.assertGreaterEqual(q['negative_net_mechanical_work_magnitude_J'],0.)
            # Independent kinetic-energy and potential-energy power formula
            # for the matched 3kg counterrotation, D=1. Compare signed-power
            # samples and integrate each segment, including sign crossings.
            mu,cu,Iu=x['upper_mass_com_I'];mf,cf,If=x['fore_mass_com_I'];p=3.;mt=p+.15;T=.5
            u=np.linspace(0.,1.,1001);s=10*u**3-15*u**4+6*u**5;v=(30*u**2-60*u**3+30*u**4)/T;acc=(60*u-180*u**2+120*u**3)/T**2
            angle=s*math.pi/3;speed=v*math.pi/3;alpha=acc*math.pi/3
            A=Iu+mu*cu**2+(mf+mt)*.24**2;B=If+mf*cf**2+mt*.2**2;H=.24*(mf*cf+mt*.2)
            g1=9.81*(mu*cu+(mf+mt)*.24-.95*p*.24)
            g2=9.81*(mf*cf+mt*.2-.95*p*.2)
            # Tkin=.5*(A+B-2Hcos(2angle))*speed^2;
            # dTkin/dt=(A+B-2Hcos(2angle))*speed*alpha
            # +2Hsin(2angle)*speed^3.
            conservative=(A+B-2*H*np.cos(2*angle))*speed*alpha+2*H*np.sin(2*angle)*speed**3+(g1-g2)*np.cos(angle)*speed
            loss=2*np.abs(speed)
            power=np.concatenate((conservative+loss,[0.],(-conservative+loss)[::-1][1:],[0.]))
            t=np.concatenate((u*T,[1.5],1.5+u[1:]*T,[3.]))
            pos=0.
            for a,b,dt in zip(power[:-1],power[1:],np.diff(t)):
                if a>=0 and b>=0:pos+=dt*(a+b)/2
                elif a*b<0:pos+=dt*max(a,b)**2/(2*abs(a-b))
            q=next(q for q in cycles if (q['payload_kg'],q['setting_kg'],q['move'],q['drag_Nm'])==(3.,3.,'counterrotation',1.))
            self.assertAlmostEqual(q['positive_net_mechanical_work_J'],pos,places=9)
            self.assertAlmostEqual(q['peak_net_mechanical_power_W'],max(power),places=9)
            for q,s in zip(stops,base['stops']):
                for key in ('payload_kg','setting_kg','pose','ray'):self.assertEqual(q[key],s[key])
                p=s['payload_kg'];mt=p+.15;V=s['bounds']['absolute_speed_box_rad_s'];a=s['bounds']['absolute_acceleration_box_rad_s2']
                M=mu+mf+mt;S=mu*cu+(mf+mt)*.24;D=mf*cf+mt*.2
                A=Iu+mu*cu**2+(mf+mt)*.24**2;B=If+mf*cf**2+mt*.2**2;H=.24*D
                h1=math.hypot(a[0],V[0]**2);h2=math.hypot(a[1],V[1]**2)
                self.assertAlmostEqual(q['moving_force_triangle_N'],M*9.81+S*h1+D*h2)
                self.assertAlmostEqual(q['whole_moment_triangle_Nm'],A*a[0]+B*a[1]+H*(h1+h2)+9.81*(S+D))
            matched=[q for q in cycles if q['payload_kg']==q['setting_kg']]
            self.assertEqual(z['max_matched_positive_net_mechanical_work_J'],max(q['positive_net_mechanical_work_J'] for q in matched))
            self.assertEqual(z['max_matched_net_mechanical_power_W'],max(q['peak_net_mechanical_power_W'] for q in matched))
            self.assertEqual(z['max_stop_moving_force_triangle_N'],max(q['moving_force_triangle_N'] for q in stops))
            self.assertEqual(z['max_stop_whole_moment_triangle_Nm'],max(q['whole_moment_triangle_Nm'] for q in stops))
        fixed={
            'belt':((.744776976810,.800799577300),(10.469838676815,10.553955110960),(45.793619035203,46.372844426552),(100.888226197905,101.653518594439),(40.722869503495,40.905687679622)),
            'cable':((.661608167673,.781689564369),(10.391364914573,10.502071906299),(45.203402050820,46.036262348183),(99.803876833202,101.343765611447),(40.535314441594,40.799917594966)),
            'direct':((.751771164867,1.039865474320),(10.529486399399,10.943825570701),(46.198163848955,49.137841109483),(101.100606135319,105.143844238488),(40.848658526507,41.772737248112)),
        }
        for kind,expected in fixed.items():
            group=[x for x in r['candidates'] if x['kind']==kind]
            for field,(lo,hi) in zip(obj,expected):
                values=[x['metrics'][field] for x in group]
                self.assertAlmostEqual(min(values),lo,places=7)
                self.assertAlmostEqual(max(values),hi,places=7)
        self.assertEqual([(g['profile']['id'],g['ranking']['candidate_count'],g['ranking']['eligible_count']) for g in r['profiles']],
            [('harmonized_link_only',312,312),('belt_link_only',72,72),('cable_link_only',96,96),('direct_link_only',144,144),('complete_system_evidence',312,0)])
        for g in r['profiles'][:-1]:
            self.assertEqual(g['profile']['objectives'],obj)
            eligible=[by[k] for k in g['candidate_ids']]
            def dom(a,b):
                diff=[a['metrics'][k]-b['metrics'][k] for k in obj]
                return max(diff)<=0 and min(diff)<0
            witnesses={a['id']:sorted(b['id'] for b in eligible if dom(b,a)) for a in eligible}
            self.assertEqual(g['ranking']['conditional_front_ids'],sorted(k for k,v in witnesses.items() if not v))
            self.assertEqual(g['ranking']['dominated_by'],{k:v for k,v in witnesses.items() if v})
            self.assertEqual(g['ranking']['excluded'],[])
            self.assertFalse(g['ranking']['release_authority'])
        with self.assertRaises(ValueError):report(load_model(ROOT/'config/nominal.toml'),belt,cable,dict(direct,cases=direct['cases'][:-1]),integrated)

if __name__=='__main__':unittest.main()
