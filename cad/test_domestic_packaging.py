import itertools
import math
import unittest
from envelope import ROOT,load_model,clearance,PAIRS,unit,sub,dot,length
from refine_layout import CANDIDATES,candidate_parts,pair_lower_bounds
from domestic_packaging import report,parts_for,LAYOUT
from domestic_belt_screen import report as catalogue_report

class DomesticPackagingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m=load_model(ROOT/'config/nominal.toml')
        cls.layout=CANDIDATES[LAYOUT]
        cls.parent=catalogue_report()
        cls.r=report()

    def test_nominal_unchanged(self):
        c=self.r['legacy_approximate_center_mm']
        d=60*5/(2*math.pi)
        self.assertAlmostEqual(c,(235+math.sqrt(235**2-8*d*d))/4)
        self.assertAlmostEqual(self.r['exact_nominal_center_mm'],self.parent['nominal_geometry']['j1']['center_mm'])
        self.assertAlmostEqual(self.r['exact_minus_legacy_center_mm'],self.r['exact_nominal_center_mm']-c)
        self.assertNotAlmostEqual(c,self.r['exact_nominal_center_mm'],places=3)
        original=candidate_parts(self.m,31.,-87.,self.layout)
        revised=parts_for(self.m,31.,-87.,self.layout,c,16.5)
        self.assertEqual([p.name for p in original],[p.name for p in revised])
        for a,b in zip(original,revised):
            for xy,uv in ((a.a,b.a),(a.b,b.b)):
                for x,y in zip(xy,uv):self.assertAlmostEqual(x,y,places=7)
            self.assertEqual((a.group,a.r,a.z,a.half),(b.group,b.r,b.z,b.half))
        old={x['pair']:x['lower_bound_mm'] for x in pair_lower_bounds(self.m,self.layout)}
        new={x['pair']:x['lower_bound_mm'] for x in self.r['legacy_approximate_center_baseline']['pair_bounds']}
        self.assertEqual(set(old),set(new))
        for k,v in old.items():self.assertAlmostEqual(new[k],v,places=7)

    def test_population_and_bounds(self):
        r=self.r
        self.assertEqual(len(r['candidates']),10)
        self.assertAlmostEqual(r['ideal_common_radial_mount_center_span_mm'],13.94481482979022)
        self.assertEqual(r['remote_end_half_width_hypotheses_mm'],[16.5,22.,25.])
        self.assertFalse(r['hardware_motion_authorized'])
        self.assertEqual({c['candidate_id'] for c in r['candidates']},{c['candidate_id'] for c in self.parent['candidates']})
        for c in r['candidates']:
            self.assertIsNone(c['actual_mass_kg']);self.assertIsNone(c['actual_manufacturing_cost_jpy'])
            for case,h in zip(c['cases'],(16.5,22.,25.)):
                self.assertEqual(case['represented_pair_count'],85)
                bounds={p['pair']:p['lower_bound_mm'] for p in case['pair_bounds']}
                self.assertEqual(len(bounds),85)
                self.assertAlmostEqual(case['after_hypothetical_debit_mm'],min(bounds.values())-1)
                self.assertEqual(case['meets_proxy_target_with_debit'],min(bounds.values())-1>=3)
                self.assertIsNone(case['actual_clearance'])
                for q1,q2 in ((-119.3,-149.7),(0.,0.),(12.6,69.8),(119.8,149.9)):
                    parts=parts_for(self.m,q1,q2,self.layout,c['center_mm'],h)
                    actual={' / '.join(sorted((a.name,b.name))):clearance(a,b) for a,b in itertools.combinations(parts,2) if frozenset((a.group,b.group)) in PAIRS}
                    self.assertEqual(set(bounds),set(actual))
                    for k,v in actual.items():self.assertGreaterEqual(v+1e-8,bounds[k],k)
                by={p.name:p for p in parts}
                M=by['motor1'].a;self.assertAlmostEqual(length(M),c['center_mm'])
                self.assertEqual(M,by['primary1_input'].a)
                for sign in (-1,1):
                    span=by['primary1_span'+str(sign)]
                    r1=90*5/(2*math.pi);r2=30*5/(2*math.pi)
                    self.assertAlmostEqual(length(span.a),r1)
                    self.assertAlmostEqual(length(sub(span.b,M)),r2)
                    v=sub(span.b,span.a)
                    self.assertAlmostEqual(dot(v,span.a),0.,places=7)
                    self.assertAlmostEqual(dot(v,sub(span.b,M)),0.,places=7)
                    self.assertAlmostEqual(length(v),math.sqrt(c['center_mm']**2-(r1-r2)**2))
                for p in parts:
                    if p.group=='remote_end':self.assertEqual(p.half,h)
            # widening an extruded envelope cannot improve the same pair's gap.
            a,b,d=[{p['pair']:p['lower_bound_mm'] for p in x['pair_bounds']} for x in c['cases']]
            for k in a:self.assertGreaterEqual(a[k]+1e-9,b[k]);self.assertGreaterEqual(b[k]+1e-9,d[k])

    def test_invalid(self):
        for C,h in ((0,16.5),(90,16.5),(100,float('nan'))):
            with self.assertRaises(ValueError):parts_for(self.m,0.,0.,self.layout,C,h)

if __name__=='__main__':unittest.main()
