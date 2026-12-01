import math
import unittest
from dataclasses import replace
from envelope import ROOT,load_model,clearance,unit
from refine_layout import CANDIDATES,candidate_parts
from fork_elbow import fork_parts,local_pairs
from adaptive_gap import certify
from moment_elbow import RINGS,equivalent_radial,report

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
        def g(a):return 3.1-0.5*math.exp(-((a-37.5)/45)**2)
        self.assertEqual(certify(g,1.,0.)['status'],'VIOLATION_SAMPLE')
    def test_catalogue_and_sweep(self):
        self.assertEqual([(b.dp,b.C0_N) for b in RINGS],[(29,3100),(34,3830),(43.5,8360),(48.5,9120),(53.5,10600)])
        r=self.r;self.assertEqual((r['case_count'],r['compatible_count'],r['passing_count']),(20,12,0))
        self.assertTrue(all(not x['filters']['mass_with_reserve'] for x in r['cases'] if 'filters' in x))
        for x in r['cases']:
            if 'filters' not in x:continue
            b=next(b for b in RINGS if b.name==x['bearing'])
            self.assertAlmostEqual(x['equivalent_radial_N'],x['radial_force_screen_N']+2000*x['tilting_moment_screen_Nm']/b.dp)
            self.assertAlmostEqual(x['subtotal_kg'],sum(x['components_kg'].values()))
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
