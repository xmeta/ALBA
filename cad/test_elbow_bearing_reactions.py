import math
import unittest
import numpy as np
from elbow_bearing_reactions import ROOT,report,manifest,support_loads,geometry
from elbow_web_relocation import report as web_report
from elbow_adapter_relief import report as relief_report
from elbow_distal_loads import report as distal_report
from envelope import load_model
from evidence_contract import digest,_read

class ReactionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.r=report(ROOT/'results')

    def test_equilibrium(self):
        belt=np.array([-800.,0.]);fore=np.array([20.,-50.])
        for s in (10.,12.):
            a,b=support_loads(belt,fore,s)
            np.testing.assert_allclose(a+b,belt+fore)
            np.testing.assert_allclose(-s*a+s*b,30*fore)
        a,b=support_loads(belt,fore,10.)
        np.testing.assert_allclose(a,[-420.,50.])
        np.testing.assert_allclose(b,[-360.,-100.])

    def test_population_and_independent_bounds(self):
        p=distal_report(ROOT/'results');m=load_model(ROOT/'config/nominal.toml')
        parent_by_id={c['parent_case_id']:c for c in p['cases']}
        self.assertEqual(len(self.r['cases']),48)
        counts=[0,0]
        visited=set();checked_moves=0
        for c in self.r['cases']:
            identity=(c['parent_case_id'],c['payload_kg'],c['T_s'])
            self.assertNotIn(identity,visited);visited.add(identity)
            parent=parent_by_id[c['parent_case_id']]
            b=next(x for x in parent['benchmarks'] if (x['payload_kg'],x['T_s'])==(c['payload_kg'],c['T_s']))
            mass,x,I=parent['fore_mass_com_I'];mt=c['payload_kg']+m.arm.tool_mass
            s,root,ro=(10.,-22.,8.5) if c['bearing']=='61903-2RS1' else (12.,-24.,10.)
            self.assertEqual(c['support_z_mm'],[-s,s])
            self.assertEqual(c['root_z_mm'],root)
            self.assertEqual(c['shaft_radii_mm'],[ro,6.])
            a=b['acceleration_bound_rad_s2'];v=b['velocity_bound_rad_s']
            F=(mass+mt)*9.81+((mass+mt)*m.arm.L1+mass*x+mt*m.arm.L2)*math.sqrt(a*a+v**4)
            self.assertEqual(len(c['scenarios']),18)
            self.assertEqual({(z['assumed_common_mode_N'],z['hypothetical_additive_abs_Nm']) for z in c['scenarios']},{(P,E) for P in (150.,250.,400.,600.,1000.,1100.) for E in (0.,10.,20.)})
            oracle={}
            for z in c['scenarios']:
                P,E=z['assumed_common_mode_N'],z['hypothetical_additive_abs_Nm']
                taut=P>(b['ideal_distal_box_bound_Nm']+E)*math.pi/.220
                self.assertEqual(z['loads'] is not None,taut)
                self.assertEqual(z['physical_gates'],'OPEN')
                counts[int(taut)]+=1
                if not taut:continue
                l=z['loads'];self.assertAlmostEqual(l['ideal_distal_force_box_bound_N'],F)
                self.assertAlmostEqual(l['left_radial_triangle_bound_N'],P+(30-s)/(2*s)*F)
                self.assertAlmostEqual(l['right_radial_triangle_bound_N'],P+(30+s)/(2*s)*F)
                M=(-root*2*P+(30-root)*F)/1000
                self.assertAlmostEqual(l['root_bending_triangle_bound_Nm'],M)
                self.assertAlmostEqual(l['unnotched_root_bending_triangle_bound_MPa'],M*1000/(math.pi*(ro**4-6**4)/(4*ro)))
                self.assertEqual(set(l['moves']),{'corotation','counterrotation','shoulder_only','forearm_only'})
                if P not in oracle:
                    oracle[P]={}
                    T=c['T_s']
                    for name,deltas in (('corotation',(60,60)),('counterrotation',(60,-60)),('shoulder_only',(60,0)),('forearm_only',(0,60))):
                        maxima=[0.,0.,0.]
                        for k in range(1001):
                            u=k/1000
                            tracks=[(math.radians(d)*(10*u**3-15*u**4+6*u**5),math.radians(d)*30*u**2*(1-u)**2/T,math.radians(d)*60*u*(1-u)*(1-2*u)/T**2) for d in deltas]
                            fx=fy=0.
                            for kg,L in ((mass,x),(mt,m.arm.L2)):
                                ax=ay=0.
                                for length,(q,vel,acc) in zip((m.arm.L1,L),tracks):
                                    ax-=length*(math.cos(q)*vel**2+math.sin(q)*acc)
                                    ay+=length*(-math.sin(q)*vel**2+math.cos(q)*acc)
                                fx-=kg*ax;fy-=kg*(9.81+ay)
                            q1=tracks[0][0];belt_half_x=-P*math.cos(q1);belt_half_y=-P*math.sin(q1)
                            A=math.hypot(belt_half_x+(s-30)/(2*s)*fx,belt_half_y+(s-30)/(2*s)*fy)
                            B=math.hypot(belt_half_x+(s+30)/(2*s)*fx,belt_half_y+(s+30)/(2*s)*fy)
                            M=math.hypot(-root*2*belt_half_x+(30-root)*fx,-root*2*belt_half_y+(30-root)*fy)/1000
                            maxima=[max(a,b) for a,b in zip(maxima,(A,B,M))]
                        oracle[P][name]=maxima
                for name,move in l['moves'].items():
                    checked_moves+=1
                    for key,value in zip(('sampled_left_radial_N','sampled_right_radial_N','sampled_root_bending_Nm'),oracle[P][name]):self.assertAlmostEqual(move[key],value,places=8)
                    self.assertAlmostEqual(move['sampled_unnotched_bending_MPa'],move['sampled_root_bending_Nm']*1000/(math.pi*(ro**4-6**4)/(4*ro)))
                    self.assertEqual(move['sample_count'],1001)
                    for k,j in (('sampled_left_radial_N','left_radial_triangle_bound_N'),('sampled_right_radial_N','right_radial_triangle_bound_N'),('sampled_root_bending_Nm','root_bending_triangle_bound_Nm')):
                        self.assertLessEqual(move[k],l[j]+1e-8)
                    # All trajectories start horizontal at rest: gravity is
                    # perpendicular to the belt; this endpoint is a lower
                    # bound on the sampled maxima.
                    self.assertGreaterEqual(move['sampled_left_radial_N']+1e-8,math.hypot(P,(30-s)/(2*s)*(mass+mt)*9.81))
                    self.assertGreaterEqual(move['sampled_right_radial_N']+1e-8,math.hypot(P,(30+s)/(2*s)*(mass+mt)*9.81))
        self.assertEqual(visited,{(c['parent_case_id'],b['payload_kg'],b['T_s']) for c in p['cases'] for b in c['benchmarks']})
        self.assertEqual(counts,[288,576])
        self.assertEqual(checked_moves,2304)
        self.assertIsNone(self.r['actual_bearing_equivalent_load_N'])
        self.assertIsNone(self.r['actual_proof_sufficient'])
        self.assertEqual(manifest(self.r)['canonical_report_sha256'],digest(self.r))

    def test_geometry_identity(self):
        p=distal_report(ROOT/'results');ws={x['case_id']:x for x in web_report(ROOT/'results')['cases']}
        rs={x['relief_id']:x for x in relief_report(ROOT/'results')['cases']}
        seeds={x['concept_id']:x for x in _read(ROOT/'results/cad_integrated_elbow.json')['candidates']}
        for c in p['cases']:
            w=ws[c['parent_case_id']];r=rs[c['parent_relief_id']];s=seeds[c['parent_concept_id']]
            self.assertEqual(geometry(c,w,r,s),(10.,-22.,8.5,6.) if c['bearing']=='61903-2RS1' else (12.,-24.,10.,6.))
            with self.assertRaises(ValueError):geometry(c,w,r,{**s,'concept_id':'other-same-bearing'})
            with self.assertRaises(ValueError):geometry(c,w,r,{**s,'design_key':{**s['design_key'],'spacing_mm':40}})
            stations=[{**a,'z0':a['z0']-1} if a['name']=='shaft' else a for a in w['stations']]
            with self.assertRaises(ValueError):geometry(c,{**w,'stations':stations},r,s)

if __name__=='__main__':unittest.main()
