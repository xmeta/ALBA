import math
import unittest
import numpy as np
from envelope import ROOT,load_model,clearance
from integrated_elbow import report,rectangle,box_proxy,model_from_rows,resultant_peak,resultant_series,retained,components,CHOICES
from evidence_contract import load_evidence,case_key,stable_id,digest
from system_trade import trajectory

class IntegratedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m=load_model(ROOT/'config/nominal.toml');cls.r=report(cls.m,ROOT/'results')
    def test_stock_geometry_and_mass(self):
        b=rectangle('b','upper',10,30,-5,5,0,6)
        self.assertAlmostEqual(b['mass_kg'],20*10*6*2810e-9)
        self.assertAlmostEqual(b['x_m'],.020)
        self.assertAlmostEqual(b['I_com_kgm2'],b['mass_kg']*(.020**2+.010**2)/12)
        for dx,dy in ((8,10),(70,44)):
            b=rectangle('b','fore',-4,dx-4,-5,dy-5,30,36)
            from envelope import point_seg
            for a in (-150.,-21.3,0.,75.,150.):
                p=box_proxy(b,240.,a);t=math.radians(a)
                for x in (-4,dx-4):
                    for y in (-5,dy-5):
                        pt=(240+x*math.cos(t)-y*math.sin(t),x*math.sin(t)+y*math.cos(t))
                        self.assertLessEqual(point_seg(pt,p.a,p.b),p.r+1e-10)
    def test_source_allocation_and_moments(self):
        src,_=load_evidence(ROOT/'results')
        self.assertEqual(len(self.r['candidates']),3)
        for (kind,key),c in zip(CHOICES,self.r['candidates']):
            row=next(x for x in src[kind]['cases'] if case_key(kind,x)==key)
            self.assertEqual(c['parent_id'],stable_id(kind,key))
            self.assertEqual(c['concept_id'],'attachment-'+digest(c['concept_key']))
            self.assertAlmostEqual(c['whole_arm_allocated_mass_kg'],sum(x['mass_kg'] for x in retained(self.m))+row['subtotal_kg']+c['attachment_stock_mass_kg'])
            for owner,field in [('upper','upper_mass_com_I'),('fore','fore_mass_com_I')]:
                rr=[x for x in c['mass_ledger'] if x['owner']==owner];m,x,I=c[field]
                self.assertAlmostEqual(m,sum(a['mass_kg'] for a in rr));self.assertAlmostEqual(m*x,sum(a['mass_kg']*a['x_m'] for a in rr))
                self.assertAlmostEqual(I+m*x*x,sum(a['I_com_kgm2']+a['mass_kg']*(a['x_m']**2+a.get('y_m',0.)**2) for a in rr))
    def test_locked_model(self):
        from dataclasses import replace
        with self.assertRaises(ValueError):report(replace(self.m,arm=replace(self.m.arm,m1=.31)),ROOT/'results')
    def test_off_grid_attachment_pairs(self):
        from dataclasses import replace
        from refine_layout import CANDIDATES,candidate_parts
        for c in self.r['candidates']:
            g=c['clearance'];bounds={x['pair']:x['lower_mm'] for x in g['pairs']}
            for q1,q2 in ((-113.1,-150.),(39.2,-83.7),(0.,0.),(86.5,73.1),(120.,150.)):
                old=candidate_parts(self.m,q1,q2,CANDIDATES['reduced_chord_and_offset']);t=math.radians(q1)
                def rot(p):return (p[0]*math.cos(t)-p[1]*math.sin(t),p[0]*math.sin(t)+p[1]*math.cos(t))
                new=[box_proxy(b,240.,q2) for b in c['attachment_boxes']]
                all_parts={p.name:p for p in old+[replace(p,a=rot(p.a),b=rot(p.b)) for p in new]}
                for pair,bound in bounds.items():
                    a,b=pair.split(' / ');self.assertGreaterEqual(clearance(all_parts[a],all_parts[b])+1e-8,bound,pair)
    def test_static_resultant(self):
        self.assertAlmostEqual(resultant_peak(self.m,5.,.65,(0,0)),(self.m.arm.m2+self.m.arm.tool_mass+5)*9.81)
    def test_dynamic_resultants_and_proof_oracles(self):
        from refine_layout import forearm_resultants
        # Scalar position differentiation: independent polynomial and signs.
        # Explicit per-mass acceleration rather than combined first moment.
        for c in self.r['candidates']:
            alt,_,_=model_from_rows(self.m,c['mass_ledger'])
            arm=alt.arm
            fmax=0.
            for b in c['benchmarks']:
                p,T=b['payload_kg'],b['T_s']
                for name,deltas in (('corotation',(60,60)),('counterrotation',(60,-60)),
                                    ('shoulder_only',(60,0)),('forearm_only',(0,60))):
                    q,w,a=trajectory(T,deltas)
                    actual=resultant_series(alt,p,q,w,a)
                    if name=='corotation':
                        np.testing.assert_allclose(actual,forearm_resultants(alt,p,q[:,0],w[:,0],a[:,0]),rtol=1e-12,atol=1e-10)
                    expected=[]
                    for k in range(1001):
                        s=k/1000
                        tracks=[(math.radians(d)*(10*s**3-15*s**4+6*s**5),
                                 math.radians(d)*30*s**2*(1-s)**2/T,
                                 math.radians(d)*60*s*(1-s)*(1-2*s)/T**2) for d in deltas]
                        fx=fy=0.
                        for mass,length in ((arm.m2,arm.c2),(p+arm.tool_mass,arm.L2)):
                            ax=ay=0.
                            for L,(theta,v,acc) in zip((arm.L1,length),tracks):
                                ax-=L*(math.cos(theta)*v*v+math.sin(theta)*acc)
                                ay+=L*(-math.sin(theta)*v*v+math.cos(theta)*acc)
                            fx-=mass*ax
                            fy-=mass*(9.81+ay)
                        expected.append((fx,fy))
                    np.testing.assert_allclose(actual,expected,rtol=1e-11,atol=1e-9)
                    peak=max(math.hypot(*x) for x in expected)
                    self.assertAlmostEqual(peak,b['moves'][name]['sampled_distal_resultant_N'],places=8)
                    fmax=max(fmax,peak)
            # Frozen independent dimension and catalogue oracles for three selected seeds.
            bearing=c['design_key']['bearing']
            root,diameter,bore,spacing,C0,pitch={
                '61903-2RS1':(-22.,17.,12.,20.,2550.,None),
                '61804-2RS1':(-24.,20.,12.,24.,2320.,None),
                'RE 3010':(-19.5,30.,24.,None,8360.,43.5),
            }[bearing]
            proof=self.m.belts.remote_proof_reaction
            # Signed axial lever arms for independently aligned point forces.
            M=(proof*(0-root)+fmax*(30-root))/1000
            section_modulus=math.pi*(diameter**4-bore**4)/(32*diameter)
            if spacing is not None:
                # Equilibrium around each support, independent magnitudes.
                left=proof/2+abs(fmax*(spacing/2-30)/spacing)
                right=proof/2+abs(fmax*(30+spacing/2)/spacing)
                ratio=C0/max(left,right)
            else:
                ratio=C0/(proof+fmax+2*fmax*30/pitch)
            x=c['proof_plus_sampled_force_at_fore_lane_only']
            self.assertAlmostEqual(x['peak_sampled_distal_force_N'],fmax,places=8)
            self.assertAlmostEqual(x['root_bending_moment_Nm'],M,places=8)
            self.assertAlmostEqual(x['unnotched_root_stress_MPa'],M*1000/section_modulus,places=8)
            self.assertAlmostEqual(x['ratio'],ratio,places=10)

    def test_exact_clearance_pairs_and_debit(self):
        from refine_layout import CANDIDATES,pair_lower_bounds
        common={f'primary{i}_{suffix}' for i in (1,2) for suffix in ('output','input','span-1','span1')}
        common|={'motor1','motor2','remote_shoulder_flange','remote_elbow_flange','remote_span-1','remote_span1'}
        upper={'upper-1','upper1'}; fore={'fore-1','fore1'}
        expected={f'{a} / {b}' for a in ('upper_bridge','upper_post_-1','upper_post_1') for b in common|fore}
        expected|={f'fore_bridge / {b}' for b in common|upper|{'upper_bridge'}}
        expected|={'upper_post_-1 / fore_bridge','upper_post_1 / fore_bridge'}
        self.assertEqual(len(expected),67)
        # Independent explicit old name families, not the production PAIRS table.
        p1={x for x in common if x.startswith('primary1_')};p2={x for x in common if x.startswith('primary2_')}
        remote={x for x in common if x.startswith('remote_')}
        old=set()
        for left,right in ((p1,p2),(p1,{'motor2'}),(p2,{'motor1'}),({'motor1'},{'motor2'}),
                           (upper,fore),(upper|fore,remote),(upper|fore,p1|p2|{'motor1','motor2'})):
            old|={' / '.join(sorted((a,b))) for a in left for b in right}
        bounds=pair_lower_bounds(self.m,CANDIDATES['reduced_chord_and_offset'])
        self.assertEqual(len(old),85)
        self.assertEqual({x['pair'] for x in bounds},old)
        for c in self.r['candidates']:
            g=c['clearance']
            self.assertEqual({x['pair'] for x in g['pairs']},expected)
            self.assertAlmostEqual(g['added_stock_lower_mm'],min(x['lower_mm'] for x in g['pairs']))
            self.assertAlmostEqual(g['old_pair_lower_mm'],min(x['lower_bound_mm'] for x in bounds))
            self.assertAlmostEqual(g['combined_represented_lower_mm'],min(g['added_stock_lower_mm'],g['old_pair_lower_mm']))
            self.assertEqual(g['old_hypothetical_debit_mm'],1.)
            self.assertEqual(g['added_stock_hypothetical_debit_mm'],0.)
            self.assertAlmostEqual(g['old_after_hypothetical_debit_mm'],g['old_pair_lower_mm']-1.)
            self.assertAlmostEqual(g['combined_represented_lower_mm'],3. if c['design_key']['bearing']=='RE 3010' else 4.414087480216972)

    def test_common_task_and_clearance(self):
        for c in self.r['candidates']:
            self.assertEqual(c['physical_gates'],'OPEN');self.assertIsNone(c['complete_machine_cost_JPY'])
            self.assertEqual({(b['payload_kg'],b['T_s']) for b in c['benchmarks']},{(3.,.5),(5.,.65)})
            for b in c['benchmarks']:
                self.assertEqual(set(b['moves']),{'corotation','counterrotation','shoulder_only','forearm_only'})
                for v in b['moves'].values():
                    self.assertTrue(v['passes_existing_peak_model']);self.assertLessEqual(v['sampled_remote_peak_Nm'],b['distal_box_bound_Nm'])
            g=c['clearance'];self.assertEqual(g['added_pair_count'],67);self.assertEqual(len({r['pair'] for r in g['pairs']}),67)
            self.assertEqual(g['status'],'PROVEN_PROXY');self.assertGreaterEqual(g['added_stock_lower_mm'],3.)
            self.assertGreaterEqual(g['old_pair_lower_mm'],4.)

if __name__=='__main__':unittest.main()
