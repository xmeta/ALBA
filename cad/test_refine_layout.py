import itertools
import math
import unittest
from dataclasses import replace
import numpy as np
from envelope import ROOT, load_model, clearance, PAIRS
from refine_layout import (CANDIDATES, candidate_parts, pair_lower_bounds,
                           spar_bending, support_reactions, forearm_resultants, elbow_load_screen, report, Layout)

class RefineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.m=load_model(ROOT/'config/nominal.toml')
    def test_bounds_and_target(self):
        r=report(self.m); self.assertEqual(r['status'],'CONCEPT_SCREEN_ONLY_OPEN')
        a,b,c=r['variants']
        self.assertAlmostEqual(a['continuous_proxy_lower_bound_mm'],2.6499,places=4)
        self.assertAlmostEqual(b['continuous_proxy_lower_bound_mm'],3.4141,places=4)
        self.assertAlmostEqual(c['continuous_proxy_lower_bound_mm'],4.4141,places=4)
        self.assertEqual([v['meets_proxy_target_with_debit'] for v in (a,b,c)],[False,False,True])
    def test_bound_coverage_and_off_grid(self):
        for l in CANDIDATES.values():
            bounds={r['pair']:r['lower_bound_mm'] for r in pair_lower_bounds(self.m,l)}
            self.assertEqual(len(bounds),85)
            for q1,q2 in itertools.product([-119.3,-33.1,0.,12.6,119.8],[-149.7,-85.3,0.,69.8,149.9]):
                parts=candidate_parts(self.m,q1,q2,l)
                actual={' / '.join(sorted((a.name,b.name))):clearance(a,b) for a,b in itertools.combinations(parts,2) if frozenset((a.group,b.group)) in PAIRS}
                self.assertEqual(set(bounds),set(actual))
                for k,g in actual.items(): self.assertGreaterEqual(g+1e-8,bounds[k],k)
    def test_invalid_layout(self):
        for l in [Layout(0,51,30),Layout(17,121,30),Layout(17,51,-1),Layout(float('nan'),51,30)]:
            with self.assertRaises(ValueError): pair_lower_bounds(self.m,l)
        m=replace(self.m,arm=replace(self.m.arm,L1=.25))
        with self.assertRaises(ValueError): pair_lower_bounds(m,Layout())
    def test_support_equilibrium_overhang(self):
        f=np.array([100.,-200.]); a,b,z=-.015,.015,.03
        ra,rb=support_reactions(f,z,a,b)
        np.testing.assert_allclose(ra+rb+f,0,atol=1e-10)
        np.testing.assert_allclose(a*ra+b*rb+z*f,0,atol=1e-10)
        np.testing.assert_allclose(ra,.5*f); np.testing.assert_allclose(rb,-1.5*f)
        with self.assertRaises(ValueError): support_reactions(f,z,a,a)
    def test_forearm_force_independent_oracles(self):
        # 5 kg + 0.15 tool + 0.24 link; stationary gravity independent of angle.
        m=self.m
        f=forearm_resultants(m,5.,[0.,1.],[0.,0.],[0.,0.])
        np.testing.assert_allclose(f,[[0.,-5.39*9.81]]*2)
        # At q=0, centrifugal acceleration along -x; tangential along +y.
        # Distal first moment: 0.24*0.34 + 5.15*0.44 = 2.3476 kg*m.
        f=forearm_resultants(m,5.,[0.],[2.],[3.])
        np.testing.assert_allclose(f,[[4*2.3476,-5.39*9.81-3*2.3476]])
    def test_elbow_screen_independent_oracles(self):
        m=self.m
        zero=elbow_load_screen(m,Layout(17,51,0))
        for row in zero:
            f=row['sampled_fore_resultant_peak_N']
            self.assertEqual(row['sampled_offset_moment_peak_Nm'],0)
            np.testing.assert_allclose(row['independent_proof_plus_sampled_bound_N'],[1000+f/2]*2)
        rows=elbow_load_screen(m,Layout(17,51,30))[-3:]
        for row in rows:
            f=row['sampled_fore_resultant_peak_N']; s=row['bearing_spacing_mm']
            self.assertAlmostEqual(row['sampled_offset_moment_peak_Nm'],.03*f)
            self.assertAlmostEqual(row['static_offset_moment_Nm'],5.39*9.81*.03)
            np.testing.assert_allclose(row['independent_proof_plus_sampled_bound_N'],
                                       [1000+f*abs(.5-30/s),1000+f*(.5+30/s)])
        self.assertGreater(rows[0]['independent_proof_plus_sampled_bound_N'][1],rows[-1]['independent_proof_plus_sampled_bound_N'][1])
    def test_bending_tradeoff(self):
        v=spar_bending(self.m,CANDIDATES['reduced_chord_and_offset'])
        self.assertGreater(v['relative_to_nominal'],.90)
        self.assertLess(v['relative_to_nominal'],1.)
        self.assertEqual(v['proxy_centerline_span_mm'],138.)

if __name__=='__main__': unittest.main()
