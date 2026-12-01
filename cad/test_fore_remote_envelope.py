import math
import unittest
from itertools import product
from fore_remote_envelope import screen
from envelope import ROOT,load_model
from transmission_evidence_ledger import read_json

class RemoteTests(unittest.TestCase):
    def test_failed_box_not_qualified(self):
        m=load_model(ROOT/'config/nominal.toml')
        support=dict(support_z_mm=[-12.,12.],root_z_mm=-24.,shaft_radii_mm=[10.,6.])
        x=screen(m,17.,87.18047,100.,534.,1000.,5670.,support)
        self.assertLess(x['stop_low_N'],0)
        self.assertIsNone(x['conditional_combined_support_upper_bounds'])
        self.assertFalse(x['positive_and_strictly_below_proof_reference'])

    def test_strict_boundaries(self):
        m=load_model(ROOT/'config/nominal.toml');r=m.belts.remote_teeth*m.belts.pitch/(2*math.pi)
        support=dict(support_z_mm=[-12.,12.],root_z_mm=-24.,shaft_radii_mm=[10.,6.])
        Q=2*r*400.
        for n,s,expected in ((Q,Q,(False,False)),(Q/2,Q,(True,False)),(Q,Q/2,(False,True)),(Q/2,Q/2,(True,True))):
            x=screen(m,n,s,10.,20.,400.,5670.,support)
            self.assertEqual((x['normal_positive'],x['stop_positive']),expected)
            self.assertEqual(x['combined_positive'],all(expected))
            self.assertEqual(x['conditional_combined_support_upper_bounds'] is not None,all(expected))
        x=screen(m,Q,Q,10.,20.,1000.,5670.,support)
        self.assertTrue(x['combined_positive']);self.assertEqual(x['arithmetic_proof_reference_margin_N'],0.)
        self.assertFalse(x['positive_and_strictly_below_proof_reference'])

    def test_population_and_oracle(self):
        r=read_json(ROOT/'results/cad_fore_remote_envelope.json')
        inserts=read_json(ROOT/'results/cad_fore_insert_trade.json')
        by={c['case_id']:c for c in inserts['cases']}
        self.assertEqual(len(r['cases']),96);self.assertEqual({x['case_id'] for x in r['cases']},set(by))
        self.assertEqual(r['scenario_count'],62208)
        low=read_json(ROOT/'results/cad_low_overhang_interfaces.json')
        cuts={x['case_id']:x['ideal_rim_to_bridge_path']['minimum_moment_sum_mm3'] for x in low['cases']}
        total=0;counts={};bounds={};groups={}
        for c in r['cases']:
            old=by[c['case_id']];self.assertEqual(c['fore_mass_com_I'],old['fore_mass_com_I'])
            M,C,I=c['fore_mass_com_I'];K=c['cut_minimum_moment_mm3'];radius=.110/math.pi
            self.assertEqual(K,cuts[old['design_key']['parent_case_id']])
            s,root,ro=(10.,22.,8.5) if c['bearing']=='61903-2RS1' else (12.,24.,10.)
            self.assertEqual(len(c['scenarios']),108)
            self.assertEqual({(z['payload_kg'],z['downstream_fraction'],z['relative_drag_Nm'],z['speed_scope'],z['stop_time_s']) for z in c['scenarios']},
                set(product((3.,5.),(0.,.5,1.),(0.,.25,1.),('benchmark','configured'),(.1,.2,.5))))
            for z in c['scenarios']:
                p=z['payload_kg'];mt=p+.15;T=.5 if p==3 else .65
                self.assertEqual(T,z['T_s'])
                v=1.875*math.pi/3/T;a=10/math.sqrt(3)*math.pi/3/T**2
                B=I+M*C*C+mt*.2**2+z['downstream_fraction']*.004;H=.24*(M*C+mt*.2);G=9.81*(M*C+mt*.2);D=z['relative_drag_Nm']
                moves={'corotation':B*a+H*a+G,'counterrotation':B*a+H*math.hypot(a,v*v)+G+D,
                    'shoulder_only':H*math.hypot(a,v*v)+G+D,'forearm_only':B*a+G+D}
                for k,q in moves.items():self.assertAlmostEqual(z['normal_move_bounds_Nm'][k],q)
                Q=max(moves.values());sv=v if z['speed_scope']=='benchmark' else 4*math.pi;sa=sv/z['stop_time_s']
                S=B*sa+H*math.hypot(sa,sv*sv)+G+D
                def force(v,a):return (M+mt)*9.81+((M+mt)*.24+M*C+mt*.2)*math.hypot(a,v*v)
                F=force(v,a);Fs=force(sv,sa)
                self.assertAlmostEqual(z['normal_bound_Nm'],Q);self.assertAlmostEqual(z['stop_bound_Nm'],S)
                self.assertAlmostEqual(z['normal_force_bound_N'],F);self.assertAlmostEqual(z['stop_force_bound_N'],Fs)
                self.assertAlmostEqual(z['strict_common_mean_lower_boundary_N'],max(Q,S)/(2*radius))
                self.assertEqual({x['common_N'] for x in z['common_modes']},{150.,250.,400.,600.,1000.,1100.})
                self.assertEqual(len(z['common_modes']),6)
                g=(p,z['speed_scope'],z['stop_time_s']);boundary=max(Q,S)/(2*radius)
                groups.setdefault(g,[]).append((boundary,c['case_id'],z['downstream_fraction'],D))
                for x in z['common_modes']:
                    P=x['common_N'];R=2*P;lo=P-max(Q,S)/(2*radius);both=lo>0
                    self.assertAlmostEqual(x['normal_low_N'],P-Q/(2*radius));self.assertAlmostEqual(x['stop_low_N'],P-S/(2*radius))
                    self.assertEqual(x['normal_positive'],P-Q/(2*radius)>0)
                    self.assertEqual(x['stop_positive'],P-S/(2*radius)>0)
                    self.assertAlmostEqual(x['combined_high_N'],P+boundary)
                    self.assertEqual(x['combined_positive'],both)
                    self.assertEqual(x['positive_and_strictly_below_proof_reference'],both and R<2000)
                    self.assertAlmostEqual(x['conditional_full_bound_cut_demand_MPa'],1000*max(Q,S)/K)
                    if both:
                        self.assertEqual(x['conditional_belt_reaction_N'],R)
                        self.assertEqual(x['arithmetic_proof_reference_margin_N'],2000-R)
                        L=x['conditional_combined_support_upper_bounds'];Fmax=max(F,Fs)
                        self.assertAlmostEqual(L['left_radial_triangle_bound_N'],R/2+(31-s)*Fmax/(2*s))
                        self.assertAlmostEqual(L['right_radial_triangle_bound_N'],R/2+(31+s)*Fmax/(2*s))
                        moment=(root*R+(31+root)*Fmax)/1000
                        self.assertAlmostEqual(L['root_bending_triangle_bound_Nm'],moment)
                        self.assertAlmostEqual(L['unnotched_root_bending_triangle_bound_MPa'],moment*1000/(math.pi*(ro**4-6**4)/(4*ro)))
                    else:
                        self.assertIsNone(x['conditional_belt_reaction_N']);self.assertIsNone(x['conditional_combined_support_upper_bounds'])
                        self.assertIsNone(x['arithmetic_proof_reference_margin_N'])
                    k=(p,z['speed_scope'],z['stop_time_s'],P)
                    n=counts.setdefault(k,[0,0,0]);n[0]+=1;n[1]+=both;n[2]+=both and R<2000
                    bounds.setdefault(k,[]).append(boundary)
                    self.assertIsNone(x['actual_feasibility']);total+=1
        self.assertEqual(total,62208);self.assertEqual(len(r['summary']),72)
        self.assertEqual({(x['payload_kg'],x['speed_scope'],x['stop_time_s'],x['common_N']) for x in r['summary']},set(counts))
        for x in r['summary']:
            k=(x['payload_kg'],x['speed_scope'],x['stop_time_s'],x['common_N'])
            self.assertEqual([x['total'],x['both'],x['both_strict_reference']],counts[k])
            self.assertAlmostEqual(x['maximum_required_common_N'],max(bounds[k]))
            self.assertAlmostEqual(x['minimum_low_span_N'],k[-1]-max(bounds[k]))
        self.assertEqual(len(r['continuous_summary']),12)
        self.assertEqual({(x['payload_kg'],x['speed_scope'],x['stop_time_s']) for x in r['continuous_summary']},set(groups))
        for x in r['continuous_summary']:
            k=(x['payload_kg'],x['speed_scope'],x['stop_time_s']);g=groups[k];lo=max(q[0] for q in g)
            self.assertEqual(x['hypothesis_count'],864);self.assertAlmostEqual(x['maximum_required_boundary_N'],lo)
            self.assertAlmostEqual(x['minimum_required_boundary_N'],min(q[0] for q in g))
            self.assertEqual(x['open_interval_nonempty'],lo<1000)
            self.assertEqual(x['strict_reference_upper_N'],1000.)
            if lo<1000:self.assertAlmostEqual(x['low_span_reserve_supremum_N'],1000-lo)
            else:self.assertIsNone(x['low_span_reserve_supremum_N'])
            self.assertAlmostEqual(x['open_interval_width_N'],max(0,1000-lo))
            self.assertEqual(x['fixed_grid_common_modes_covering_all'],[P for P in (150,250,400,600,1000,1100) if lo<P<1000])
            self.assertEqual({(y['case_id'],y['downstream_fraction'],y['relative_drag_Nm']) for y in x['limiting_hypotheses']},
                {(q[1],q[2],q[3]) for q in g if math.isclose(q[0],lo,abs_tol=1e-9,rel_tol=0)})
            self.assertEqual(len(x['reserve_sensitivity']),16)
            self.assertEqual({(y['requested_strict_low_span_reserve_N'],y['requested_strict_reference_margin_N']) for y in x['reserve_sensitivity']},set(product((0,10,25,50),(0,50,100,200))))
            for y in x['reserve_sensitivity']:
                a=lo+y['requested_strict_low_span_reserve_N'];b=1000-y['requested_strict_reference_margin_N']/2
                self.assertAlmostEqual(y['open_lower_N'],a);self.assertEqual(y['open_upper_N'],b)
                self.assertEqual(y['nonempty'],a<b)
                if a<b:
                    P=(a+b)/2;self.assertAlmostEqual(y['illustrative_midpoint_N'],P)
                    self.assertAlmostEqual(y['worst_low_span_at_midpoint_N'],P-lo)
                    self.assertAlmostEqual(y['worst_high_span_at_midpoint_N'],P+lo)
                    self.assertAlmostEqual(y['reference_margin_at_midpoint_N'],2000-2*P)
                else:
                    for field in ('illustrative_midpoint_N','worst_low_span_at_midpoint_N','worst_high_span_at_midpoint_N','reference_margin_at_midpoint_N'):self.assertIsNone(y[field])
        self.assertEqual(r['actual_qualified_ids'],[])

if __name__=='__main__':unittest.main()
