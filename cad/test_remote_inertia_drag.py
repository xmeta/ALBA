import math
import unittest
import numpy as np
from remote_inertia_drag import ROOT,report,manifest,components
from elbow_distal_loads import report as distal_report
from envelope import load_model
from evidence_contract import digest

class DragTests(unittest.TestCase):
    def test_components(self):
        d,u,g,t=components([1.,2.,3.],[2.,-4.,6.],[1.,-1.,0.],.004,.5,.25)
        np.testing.assert_allclose(d,[.004,-.008,.012])
        np.testing.assert_allclose(d+u,[.008,-.016,.024])
        np.testing.assert_allclose(g,[.25,-.25,0.])
        np.testing.assert_allclose(t,[1.254,1.742,3.012])
        for J,f,D in ((.004,1.1,0.),(.004,.5,-1.),(True,.5,0.)):
            with self.assertRaises(ValueError):components([1.],[0.],[0.],J,f,D)

    def test_population_and_scalar_oracles(self):
        r=report(ROOT/'results');parent=distal_report(ROOT/'results')
        m=load_model(ROOT/'config/nominal.toml')
        by={c['parent_case_id']:c for c in parent['cases']}
        self.assertEqual(len(r['cases']),192)
        self.assertEqual({(c['parent_case_id'],c['payload_kg'],c['move']) for c in r['cases']},
            {(c['parent_case_id'],p,n) for c in parent['cases'] for p in (3.,5.) for n in ('corotation','counterrotation','shoulder_only','forearm_only')})
        self.assertEqual(r['total_j2_extra_inertia_kgm2'],.004)
        for c in r['cases']:
            seed=by[c['parent_case_id']];p,T=c['payload_kg'],c['T_s']
            b=next(z for z in seed['benchmarks'] if z['payload_kg']==p)
            m1,x1,I1=seed['upper_mass_com_I'];m2,x2,I2=seed['fore_mass_com_I']
            mt=p+m.arm.tool_mass;L1,L2=m.arm.L1,m.arm.L2
            A=I1+m1*x1*x1+(m2+mt)*L1*L1
            B=I2+m2*x2*x2+mt*L2*L2;H=L1*(m2*x2+mt*L2)
            G1=9.81*(m1*x1+(m2+mt)*L1);G2=9.81*(m2*x2+mt*L2)
            delta={'corotation':(60,60),'counterrotation':(60,-60),'shoulder_only':(60,0),'forearm_only':(0,60)}[c['move']]
            points=[]
            for k in range(1001):
                s=k/1000
                q1,q2=[math.radians(d)*(10*s**3-15*s**4+6*s**5) for d in delta]
                w1,w2=[math.radians(d)*30*s*s*(1-s)**2/T for d in delta]
                a1,a2=[math.radians(d)*60*s*(1-s)*(1-2*s)/T**2 for d in delta]
                angle=q1-q2
                tau=B*a2+H*(math.cos(angle)*a1-math.sin(angle)*w1*w1)+G2*math.cos(q2)
                tau1=A*a1+H*(math.cos(angle)*a2+math.sin(angle)*w2*w2)+G1*math.cos(q1)
                points.append((tau,tau1,a1,a2,w2-w1,q1,q2,w1,w2))
            self.assertEqual(c['sample_count_each_move'],1001)
            self.assertEqual(len(c['scenarios']),9)
            self.assertEqual({(z['downstream_fraction'],z['relative_drag_Nm']) for z in c['scenarios']},{(f,D) for f in (0.,.5,1.) for D in (0.,.25,1.)})
            for z in c['scenarios']:
                f,D=z['downstream_fraction'],z['relative_drag_Nm']
                self.assertAlmostEqual(z['downstream_extra_inertia_kgm2'],f*.004)
                self.assertAlmostEqual(z['upstream_extra_inertia_kgm2'],(1-f)*.004)
                out=[];back=[];diss=[];primary={s:[0.,0.] for s in (0.,3.,5.)}
                drag_pair1=[];drag_pair2=[];losses={s:[[],[]] for s in primary}
                for tau,tau1,a1,a2,rel,q1,q2,w1,w2 in points:
                    drag=D*math.copysign(1,rel) if abs(rel)>1e-8 else 0.
                    out.append(tau+f*.004*a2+drag);back.append(tau+f*.004*a2-drag)
                    diss.append(drag*rel)
                    drag_pair1.append(-2*drag*w1);drag_pair2.append(2*drag*w2)
                    for setting in primary:
                        comp1=.95*9.81*setting*L1*math.cos(q1);comp2=.95*9.81*setting*L2*math.cos(q2)
                        l1=tau1+.002*a1-comp1;l2=tau+.004*a2-comp2
                        primary[setting]=[max(primary[setting][0],abs(l1-drag),abs(l1+drag)),max(primary[setting][1],abs(l2+drag),abs(l2-drag))]
                        for i,(load,vel) in enumerate(((l1,w1),(l2,w2))):
                            value=0.
                            for sign in (1.,-1.):
                                shifted=load+sign*drag*(-1 if i==0 else 1)
                                speed=sign*vel
                                if abs(speed)>1e-8:
                                    value+=abs(shifted*speed)*(1/.95-1 if shifted*speed>=0 else 1-.95)
                            losses[setting][i].append(value)
                for field,value in (('sampled_outbound_min_signed_Nm',min(out)),('sampled_outbound_max_signed_Nm',max(out)),
                    ('sampled_return_min_signed_Nm',min(back)),('sampled_return_max_signed_Nm',max(back)),
                    ('sampled_cycle_abs_peak_Nm',max(map(abs,out+back))),('sampled_peak_drag_dissipation_W',max(diss))):
                    self.assertAlmostEqual(z[field],value,places=8)
                bound=b['ideal_distal_box_bound_Nm']+f*.004*b['acceleration_bound_rad_s2']+D
                self.assertAlmostEqual(z['conditional_box_bound_Nm'],bound)
                self.assertAlmostEqual(z['conditional_effective_tension_difference_bound_N'],bound*math.pi/.110)
                amax=b['acceleration_bound_rad_s2'];vmax=b['velocity_bound_rad_s']
                move=c['move']
                expect={'corotation':(B+f*.004+H)*amax+G2,
                        'counterrotation':(B+f*.004)*amax+H*math.sqrt(amax**2+vmax**4)+G2+D,
                        'shoulder_only':H*math.sqrt(amax**2+vmax**4)+G2+D,
                        'forearm_only':(B+f*.004)*amax+G2+D}[move]
                self.assertAlmostEqual(z['move_specific_conditional_box_bound_Nm'],expect)
                self.assertLessEqual(z['sampled_cycle_abs_peak_Nm'],expect+1e-8)
                self.assertLessEqual(expect,bound+1e-8)
                self.assertAlmostEqual(z['move_specific_effective_tension_difference_bound_N'],expect*math.pi/.110)
                self.assertEqual([t['common_mode_N'] for t in z['move_specific_tension_projections']],[150.,250.,400.,600.,1000.,1100.])
                for t in z['move_specific_tension_projections']:
                    P=t['common_mode_N'];half=expect*math.pi/.220;lo=P-half;hi=P+half
                    self.assertAlmostEqual(t['positive_endpoint']['span_a_N'],hi)
                    self.assertAlmostEqual(t['positive_endpoint']['span_b_N'],lo)
                    self.assertAlmostEqual(t['negative_endpoint']['span_a_N'],lo)
                    self.assertAlmostEqual(t['negative_endpoint']['span_b_N'],hi)
                    self.assertEqual(t['conditional_positive_tension'],lo>0)
                    self.assertEqual(t['conditional_belt_only_reaction_N'],2*P if lo>0 else None)
                    self.assertEqual(t['arithmetic_proof_reference_margin_N'],2000-2*P if lo>0 else None)
                    self.assertIsNone(t['actual_proof_sufficient'])
                def integ(y):return math.fsum((a+b)*T/2000 for a,b in zip(y,y[1:]))
                W1,W2=integ(drag_pair1),integ(drag_pair2)
                Wd=2*integ(diss)
                exact=2*D*abs(math.radians(delta[1]-delta[0]))
                self.assertAlmostEqual(z['sampled_cycle_drag_work_J'],Wd,places=9)
                for actual,expected in zip(z['sampled_cycle_drag_generalized_work_J'],(W1,W2)):self.assertAlmostEqual(actual,expected,places=9)
                self.assertAlmostEqual(W1+W2,Wd,places=9)
                self.assertAlmostEqual(z['deadband_free_exact_drag_work_J'],exact)
                self.assertAlmostEqual(z['deadband_and_quadrature_difference_J'],exact-Wd,places=9)
                self.assertAlmostEqual(z['sampled_cycle_downstream_inertia_net_work_J'],0.)
                self.assertAlmostEqual(z['sampled_cycle_upstream_inertia_net_work_J'],0.)
                for label,J in (('downstream',f*.004),('upstream',(1-f)*.004),('total',.004)):
                    outward=[J*point[3]*point[8] for point in points]
                    returning=[]
                    for k in range(1001):
                        u=k/1000;angle=-math.radians(delta[1])
                        wr=angle*30*u**2*(1-u)**2/T;ar=angle*60*u*(1-u)*(1-2*u)/T**2
                        returning.append(J*ar*wr)
                    iw=z['inertia_work_by_partition'][label]
                    self.assertAlmostEqual(iw['outbound_sampled_work_J'],integ(outward),places=10)
                    self.assertAlmostEqual(iw['return_sampled_work_J'],integ(returning),places=10)
                    self.assertAlmostEqual(iw['sampled_net_work_J'],integ(outward)+integ(returning),places=10)
                    self.assertEqual(iw['outbound_kinetic_energy_change_J'],0.)
                    self.assertEqual(iw['return_kinetic_energy_change_J'],0.)
                for key in z['inertia_work_by_partition']['total']:
                    iw=z['inertia_work_by_partition']
                    self.assertAlmostEqual(iw['downstream'][key]+iw['upstream'][key],iw['total'][key],places=10)
                self.assertEqual([x['setting_kg'] for x in z['primary_generalized_load_sensitivities']],[0.,3.,5.])
                for x in z['primary_generalized_load_sensitivities']:
                    for k,value in zip(('j1_generalized_load_cycle_peak_Nm','j2_generalized_load_cycle_peak_Nm'),primary[x['setting_kg']]):
                        self.assertAlmostEqual(x[k],value,places=8)
                    for i,expected in enumerate((W1,W2)):
                        loss=integ(losses[x['setting_kg']][i])
                        self.assertAlmostEqual(x['generalized_load_net_work_J'][i],expected,places=8)
                        self.assertAlmostEqual(x['recomputed_primary_proxy_loss_work_J'][i],loss,places=8)
                        self.assertAlmostEqual(x['motor_port_net_work_J'][i],expected+loss,places=8)
                if c['move']=='corotation':self.assertEqual(z['sampled_peak_drag_dissipation_W'],0.)
                self.assertEqual(z['physical_gates'],'OPEN')
        self.assertIsNone(r['actual_transmitted_envelope'])
        self.assertFalse(r['command_guard_approved'])
        self.assertEqual(manifest(r)['canonical_report_sha256'],digest(r))

if __name__=='__main__':unittest.main()
