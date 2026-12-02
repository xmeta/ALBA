import itertools
import json
import math
import unittest
import numpy as np
from envelope import ROOT
from transmission_evidence_ledger import read_json
from tcp_compliance_reference import section,link_matrix,matrices,report

class TCPComplianceTests(unittest.TestCase):
    def test_analytic(self):
        E=70e9
        for mode in ('independent_tubes','ideal_axial_coupling'):
            g=section(.02,.018,.016,mode)
            A=math.pi*(.01**2-.009**2)
            I=math.pi*(.01**4-.009**4)/4
            self.assertAlmostEqual(g['pair_area_m2'],2*A,places=15)
            self.assertAlmostEqual(g['pair_Iz_m4'],2*I+(2*A*.016**2 if mode=='ideal_axial_coupling' else 0),places=17)
        L=.14;A=.0001;I=1e-8
        C=link_matrix(E,A,I,0.,L,[L/2,0.])
        np.testing.assert_allclose(C,np.diag([L/(E*A),L**3/(3*E*I)]),rtol=1e-13,atol=1e-16)
        for vals in ((.018,.020,.016,'independent_tubes'),(.02,.018,True,'independent_tubes'),(.02,.018,.016,'unknown')):
            with self.assertRaises(ValueError):section(*vals)

    def check_poses(self,case,g,E,K,kind):
        # Independent two-node Gauss quadrature (exact quadratic integrands).
        self.assertEqual([p['relative_angle_deg'] for p in case['poses']],list(range(-150,151,30)))
        for p in case['poses']:
            phi=math.radians(p['relative_angle_deg']);e1=np.array([1.,0.]);e2=np.array([math.cos(phi),math.sin(phi)])
            parts=[]
            for e,s,L,r in ((e1,g['upper'],g['upper_length_m'],.12*e1+.2*e2),(e2,g['fore'],.14,.082*e2)):
                C=np.zeros((2,2))
                for x in (-L/(2*math.sqrt(3)),L/(2*math.sqrt(3))):
                    h=r-x*e;v=np.array([-h[1],h[0]])
                    C+=L/2/E*(np.outer(e,e)/s['pair_area_m2']+np.outer(v,v)/s['pair_Iz_m4'])
                parts.append(C)
            a=np.array([0.,.24]);b=.2*np.array([-e2[1],e2[0]])
            if kind=='relative':a=a+b
            J=np.outer(a,a)/K[0]+np.outer(b,b)/K[1]
            C=parts[0]+parts[1]+J
            for key,arr in zip(('upper_tube_compliance_m_N','fore_tube_compliance_m_N','spring_compliance_m_N','total_compliance_m_N'),(*parts,J,C)):
                np.testing.assert_allclose(p[key],arr,rtol=1e-12,atol=1e-16)
            tr=C[0,0]+C[1,1];disc=math.hypot(C[0,0]-C[1,1],2*C[0,1])
            self.assertAlmostEqual(p['directional_max_m_N'],(tr+disc)/2,places=14)
            np.testing.assert_allclose(p['principal_compliance_m_N'],[(tr-disc)/2,(tr+disc)/2],rtol=1e-10,atol=1e-16)
            self.assertAlmostEqual(p['point_force_displacement_reference_mm'],1000*5.15*9.81*(tr+disc)/2,places=10)
            self.assertAlmostEqual(p['downward_point_force_displacement_mm'],1000*5.15*9.81*math.hypot(C[0,1],C[1,1]),places=10)
            self.assertIsNone(p['actual_TCP_error_mm'])
        self.assertEqual(case['max_sampled_directional_compliance_m_N'],max(p['directional_max_m_N'] for p in case['poses']))
        self.assertIsNone(case['actual_assembled_compliance'])

    def test_report(self):
        load=lambda n:read_json(ROOT/'results'/n)
        r=load('cad_tcp_compliance_reference.json');f=load('cad_harmonized_mechanical_front.json');i=load('cad_integrated_link_allocations.json');c=load('cad_tendon_drive_concept.json')
        self.assertEqual((r['candidate_count'],r['common_profile_count'],r['common_candidate_profile_count'],r['common_geometry_evaluation_count'],r['cable_candidate_count']),(312,12,3744,144,96))
        self.assertEqual(r['physical_gates'],'OPEN');self.assertFalse(r['hardware_motion_authorized']);self.assertFalse(r['mass_reference_is_exclusion'])
        self.assertEqual(r['actual_qualified_ids'],[]);self.assertIsNone(r['actual_assembled_stiffness']);self.assertIsNone(r['actual_TCP_accuracy'])
        by={x['id']:x for x in f['candidates']}
        gs={(x['case_id'],x['design_id']):x for x in i['cases'] if x['architecture']=='cross' and x['design_id']!='control'}
        cc={(x['case_id'],x['design_id'],x['diameter_mm'],x['shell_wall_mm']):x for x in c['cases']}
        self.assertEqual(len(r['profiles']),13)
        expected=set(itertools.product((70e9,140e9),('independent_tubes','ideal_axial_coupling'),(1000.,5000.,10000.)))
        self.assertEqual({(x['assumed_E_Pa'],x['tube_coupling'],x['assumed_spring_K_Nm_rad'][0]) for x in r['common_scenarios']},expected)
        profiles={p['profile']['id']:p for p in r['profiles']}
        objective='max_sampled_directional_compliance_m_N'
        def check_rank(pid,metrics):
            p=profiles[pid];self.assertEqual(set(p['candidate_ids']),set(metrics));self.assertEqual(p['ranking']['eligible_count'],len(metrics))
            obj=p['profile']['objectives']
            self.assertEqual(set(obj),set(f['profiles'][0]['profile']['objectives'])|{objective})
            self.assertTrue(all(d=='min' for d in obj.values()))
            def dom(a,b):
                delta=[metrics[a][k]-metrics[b][k] for k in obj]
                return max(delta)<=0 and min(delta)<0
            w={a:sorted(b for b in metrics if dom(b,a)) for a in metrics}
            self.assertEqual(p['ranking']['conditional_front_ids'],sorted(a for a,v in w.items() if not v))
            self.assertEqual(p['ranking']['dominated_by'],{a:v for a,v in w.items() if v})
            self.assertFalse(p['ranking']['release_authority'])
        for s in r['common_scenarios']:
            E=s['assumed_E_Pa'];K=s['assumed_spring_K_Nm_rad'];mode=s['tube_coupling']
            self.assertEqual(K,[K[0],K[0]]);self.assertEqual(s['spring_coordinates'],'relative')
            v={(x['case_id'],x['design_id']):x for x in s['geometry_results']}
            self.assertEqual(set(v),set(gs));self.assertEqual(len(v),12)
            for k,x in v.items():
                g=x['geometry'];old=gs[k];self.assertAlmostEqual(g['upper_length_m'],(240-2*old['trim_mm'])/1000)
                for name,ro,ri,offset in (('upper',.01,.009,old['chord_mm']/1000),('fore',.009,.008,.015)):
                    A=math.pi*(ro**2-ri**2);I=math.pi*(ro**4-ri**4)/4
                    self.assertAlmostEqual(g[name]['pair_area_m2'],2*A,places=15)
                    self.assertAlmostEqual(g[name]['pair_Iz_m4'],2*I+(2*A*offset**2 if mode=='ideal_axial_coupling' else 0),places=17)
                self.check_poses(x,g,E,K,'relative')
            fixed={
                (70e9,'independent_tubes',52.):(13.908571161,4.467113241,3.286931001),
                (70e9,'ideal_axial_coupling',52.):(12.115774336,2.674316416,1.494134176),
                (140e9,'independent_tubes',52.):(12.855196780,3.413738860,2.233556620),
                (140e9,'ideal_axial_coupling',52.):(11.958798368,2.517340448,1.337158208),
                (70e9,'independent_tubes',53.):(13.879991133,4.438533213,3.258350973),
                (70e9,'ideal_axial_coupling',53.):(12.111481402,2.670023482,1.489841242),
                (140e9,'independent_tubes',53.):(12.840906767,3.399448847,2.219266607),
                (140e9,'ideal_axial_coupling',53.):(11.956651901,2.515193981,1.335011741),
            }
            for k,x in v.items():
                expected_mm=fixed[E,mode,gs[k]['trim_mm']][(1000.,5000.,10000.).index(K[0])]
                self.assertAlmostEqual(x['max_sampled_point_force_displacement_reference_mm'],expected_mm,places=7)
                self.assertEqual(x['worst_sampled_relative_angle_deg'],0)
            check_rank(s['profile_id'],{cid:dict(x['metrics'],**{objective:v[tuple(x['source_identity'][:2])][objective]}) for cid,x in by.items()})
        cable={x['id']:x for x in r['cable_cases']};self.assertEqual(set(cable),{cid for cid,x in by.items() if x['kind']=='cable'})
        common=next(s for s in r['common_scenarios'] if s['assumed_E_Pa']==70e9 and s['tube_coupling']=='ideal_axial_coupling' and s['assumed_spring_K_Nm_rad']==[5000.,5000.])
        geo={(x['case_id'],x['design_id']):x['geometry'] for x in common['geometry_results']}
        for cid,x in cable.items():
            k=tuple(by[cid]['source_identity']);K=[5000.,cc[k]['geometry']['reference_torsional_stiffness_full_length_Nm_rad']]
            self.assertEqual(x['assumed_spring_K_Nm_rad'],K)
            self.assertEqual(x['spring_coordinates'],'absolute')
            self.check_poses(x,geo[k[:2]],70e9,K,'absolute')
            fixed=(4.407126066,2.456478038,1.773751228,1.457746248) if gs[k[:2]]['trim_mm']==52. else (4.402833133,2.452185105,1.769458295,1.453453314)
            self.assertAlmostEqual(x['max_sampled_point_force_displacement_reference_mm'],fixed[(2.,3.,4.,5.).index(k[2])],places=7)
            self.assertEqual(x['worst_sampled_relative_angle_deg'],0)
        check_rank('cable_assumed_strand_compliance',{cid:dict(by[cid]['metrics'],**{objective:x[objective]}) for cid,x in cable.items()})
        with self.assertRaises(ValueError):report(dict(f,candidates=f['candidates'][:-1]),i,c)

if __name__=='__main__':unittest.main()
