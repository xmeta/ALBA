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
                points.append((tau,tau1,a1,a2,w2-w1,q1,q2))
            self.assertEqual(c['sample_count_each_move'],1001)
            self.assertEqual(len(c['scenarios']),9)
            self.assertEqual({(z['downstream_fraction'],z['relative_drag_Nm']) for z in c['scenarios']},{(f,D) for f in (0.,.5,1.) for D in (0.,.25,1.)})
            for z in c['scenarios']:
                f,D=z['downstream_fraction'],z['relative_drag_Nm']
                self.assertAlmostEqual(z['downstream_extra_inertia_kgm2'],f*.004)
                self.assertAlmostEqual(z['upstream_extra_inertia_kgm2'],(1-f)*.004)
                out=[];back=[];diss=[];primary={s:[0.,0.] for s in (0.,3.,5.)}
                for tau,tau1,a1,a2,rel,q1,q2 in points:
                    drag=D*math.copysign(1,rel) if abs(rel)>1e-8 else 0.
                    out.append(tau+f*.004*a2+drag);back.append(tau+f*.004*a2-drag)
                    diss.append(drag*rel)
                    for setting in primary:
                        comp1=.95*9.81*setting*L1*math.cos(q1);comp2=.95*9.81*setting*L2*math.cos(q2)
                        l1=tau1+.002*a1-comp1;l2=tau+.004*a2-comp2
                        primary[setting]=[max(primary[setting][0],abs(l1-drag),abs(l1+drag)),max(primary[setting][1],abs(l2+drag),abs(l2-drag))]
                for field,value in (('sampled_outbound_min_signed_Nm',min(out)),('sampled_outbound_max_signed_Nm',max(out)),
                    ('sampled_return_min_signed_Nm',min(back)),('sampled_return_max_signed_Nm',max(back)),
                    ('sampled_cycle_abs_peak_Nm',max(map(abs,out+back))),('sampled_peak_drag_dissipation_W',max(diss))):
                    self.assertAlmostEqual(z[field],value,places=8)
                bound=b['ideal_distal_box_bound_Nm']+f*.004*b['acceleration_bound_rad_s2']+D
                self.assertAlmostEqual(z['conditional_box_bound_Nm'],bound)
                self.assertAlmostEqual(z['conditional_effective_tension_difference_bound_N'],bound*math.pi/.110)
                self.assertEqual([x['setting_kg'] for x in z['primary_generalized_load_sensitivities']],[0.,3.,5.])
                for x in z['primary_generalized_load_sensitivities']:
                    for k,value in zip(('j1_generalized_load_cycle_peak_Nm','j2_generalized_load_cycle_peak_Nm'),primary[x['setting_kg']]):
                        self.assertAlmostEqual(x[k],value,places=8)
                if c['move']=='corotation':self.assertEqual(z['sampled_peak_drag_dissipation_W'],0.)
                self.assertEqual(z['physical_gates'],'OPEN')
        self.assertIsNone(r['actual_transmitted_envelope'])
        self.assertFalse(r['command_guard_approved'])
        self.assertEqual(manifest(r)['canonical_report_sha256'],digest(r))

if __name__=='__main__':unittest.main()
