import math
import unittest
from dataclasses import replace
from envelope import ROOT,load_model,clearance,unit
from refine_layout import CANDIDATES,candidate_parts
from fork_elbow import fork_parts,local_pairs
from adaptive_gap import certify
from moment_elbow import RINGS,equivalent_radial,report
from elbow_stack import report as stack_report

class MomentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m=load_model(ROOT/'config/nominal.toml');cls.r=report(cls.m)
    def test_equivalent_load_oracle(self):
        self.assertAlmostEqual(equivalent_radial(1000,2000,100,40),1144)
        self.assertEqual(equivalent_radial(2000,0,0,34),2000)
        for a in [(1,1,1,0),(-1,1,1,10),(1,float('nan'),1,10)]:
            with self.assertRaises(ValueError):equivalent_radial(*a)
    def test_certification_states(self):
        self.assertEqual(certify(lambda a:4.,10.,4.)['status'],'PROVEN_PROXY')
        self.assertEqual(certify(lambda a:2.,10.,0.)['status'],'VIOLATION_SAMPLE')
        self.assertEqual(certify(lambda a:3.,10.,0.,max_depth=0)['status'],'UNPROVEN')
        # A true off-grid violation detected on refinement; gap Lipschitz constant <=1 mm/rad.
        def g(a):return 3.1-0.5*math.exp(-((a-75)/45)**2)
        self.assertTrue(all(g(a)>=3 for a in (-150,0,150)))
        # Analytic derivative bound: max |g'| = .5*sqrt(2/e)/45 per degree.
        radius=.5*math.sqrt(2/math.e)/math.radians(45)
        coarse=certify(g,radius,0.,max_depth=0)
        fine=certify(g,radius,0.)
        self.assertEqual(coarse['status'],'UNPROVEN')
        self.assertEqual(fine['status'],'VIOLATION_SAMPLE')
        self.assertLessEqual(coarse['lower_mm'],2.6)
        self.assertLessEqual(fine['lower_mm'],2.6)
        self.assertAlmostEqual(fine['sample_min_mm'],2.6)
    def test_catalogue_and_sweep(self):
        self.assertEqual([(b.dp,b.C0_N) for b in RINGS],[(29,3100),(34,3830),(43.5,8360),(48.5,9120),(53.5,10600)])
        r=self.r;self.assertEqual((r['case_count'],r['compatible_count'],r['passing_count']),(20,12,0))
        self.assertTrue(all(not x['filters']['mass_with_reserve'] for x in r['cases'] if 'filters' in x))
        for x in r['cases']:
            if 'filters' not in x:continue
            b=next(b for b in RINGS if b.name==x['bearing'])
            self.assertAlmostEqual(x['equivalent_radial_N'],x['radial_force_screen_N']+2000*x['tilting_moment_screen_Nm']/b.dp)
            self.assertAlmostEqual(x['subtotal_kg'],sum(x['components_kg'].values()))
    def test_independent_eccentric_load_and_stations(self):
        f=max(x['sampled_distal_resultant_N'] for x in stack_report(self.m)['loads'])
        for x in self.r['cases']:
            b=next(b for b in RINGS if b.name==x['bearing'])
            z,o=x['ring_z_mm'],x['forearm_z_mm']
            if b.D/2+2.5>=31 or z+b.B/2>12.5:
                self.assertEqual(x['status'],'INCOMPATIBLE_STATIONS')
                self.assertNotIn('filters',x)
                continue
            self.assertEqual(x['status'],'TRADE_ONLY_OPEN')
            self.assertAlmostEqual(x['radial_force_screen_N'],2000+f)
            moment=2000*abs(z)+f*abs(o-z)
            self.assertAlmostEqual(x['tilting_moment_screen_Nm'],moment/1000)
            self.assertAlmostEqual(x['equivalent_radial_N'],2000+f+2*moment/b.dp)
            root=min(-19.5,z-b.B/2-3)
            stress=32*(2000*abs(root)+f*abs(o-root))*b.d/(math.pi*(b.d**4-(b.d-6)**4))
            self.assertAlmostEqual(x['root_stress_proxy_MPa'],stress)
    def test_fork_all_pairs_off_grid_and_common_rotation(self):
        r=self.r['adaptive_fork']; x=r['candidate'];m=self.m
        p=fork_parts(m,x['reach_mm'],x['rail_width_mm'],x['rail_thickness_mm'],x['post_radius_mm'],17,*x['support_z_mm'])
        expected={a['pair']:a['lower_mm'] for a in r['pairs']}
        self.assertEqual(len(expected),40)
        self.assertEqual(r['status'],'PROVEN_PROXY');self.assertAlmostEqual(r['lower_mm'],3.)
        for q2 in (-150,-149.3,-103.7,-53.1,0,22.9,87.3,149.1,150):
            actual=local_pairs(m,p,q2)
            self.assertEqual({a.name+' / '+b.name for a,b in actual},set(expected))
            for a,b in actual:
                key=a.name+' / '+b.name;self.assertGreaterEqual(clearance(a,b)+1e-8,expected[key],key)
                for q1 in (-113.1,39.2):
                    u=unit(q1)
                    rot=lambda xy:(u[0]*xy[0]-u[1]*xy[1],u[1]*xy[0]+u[0]*xy[1])
                    aa=replace(a,a=rot(a.a),b=rot(a.b))
                    bb=next(k for k in candidate_parts(m,q1,q2,CANDIDATES['reduced_chord_and_offset']) if k.name==b.name)
                    self.assertAlmostEqual(clearance(aa,bb),clearance(a,b),places=8)
    def test_ring_disk_rotation_invariance(self):
        from envelope import Part
        x=next(x for x in self.r['cases'] if x['bearing']=='RE 3010' and x['ring_z_mm']==0 and x['forearm_z_mm']==30)
        E=(240.,0.);layout=CANDIDATES['reduced_chord_and_offset'];disk=Part('outer_seat_extension','new',E,E,30.,11.5,18.5)
        expected={p['pair']:p['gap_mm'] for p in x['local_pairs']}
        for q2 in (-150.,-82.5,0.,70.,150.):
            for p in candidate_parts(self.m,0.,q2,layout):
                if p.group in ('fore','upper'):
                    self.assertAlmostEqual(clearance(disk,p),expected[disk.name+' / '+p.name])

if __name__=='__main__':unittest.main()
