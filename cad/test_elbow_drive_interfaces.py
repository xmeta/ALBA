import math
import unittest
from elbow_drive_interfaces import ROOT,report,manifest,distance,box_interval,span_interval
from envelope import Part
from evidence_contract import digest

class DriveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.r=report(ROOT/'results')

    def test_radial_interval_oracles(self):
        a=dict(ri=2.,ro=4.,z0=0.,z1=2.)
        b=dict(ri=5.,ro=6.,z0=4.,z1=6.)
        self.assertAlmostEqual(distance(a,b)['distance_mm'],math.sqrt(5))
        self.assertEqual(distance(a,b),distance(b,a))
        self.assertEqual(distance(a,dict(ri=3.,ro=5.,z0=1.,z1=3.))['distance_mm'],0.)
        self.assertEqual(distance(a,dict(ri=0.,ro=1.,z0=0.,z1=2.))['distance_mm'],1.)
        box=dict(owner='upper',box_mm=[236.,244.,-3.,5.,1.,2.])
        x=box_interval(box,240.)
        self.assertEqual(x['ri'],0.);self.assertAlmostEqual(x['ro'],math.sqrt(41))
        p=Part('p','remote_span',(0.,35.),(240.,35.),3.,0.,12.5)
        x=span_interval(p,240.)
        self.assertEqual(x['ri'],32.);self.assertAlmostEqual(x['ro'],math.hypot(240,35)+3)
        self.assertEqual((x['z0'],x['z1']),(-12.5,12.5))

    def test_refinement_coverage_and_independent_distances(self):
        self.assertEqual(len(self.r['cases']),4)
        self.assertEqual(sum(c['original_unresolved_count'] for c in self.r['cases']),78)
        for c in self.r['cases']:
            rows=c['refinements'];n=13 if c['mode']=='through_bore' else 14
            self.assertEqual(len(rows),n+6)
            self.assertEqual(len({tuple(x['prior_pair']) for x in rows}),n+6)
            self.assertEqual(sum(len(x['comparisons']) for x in rows),3*n+6)
            self.assertEqual(len(c['new_vs_external']),63)
            self.assertEqual(len({tuple(x['pair']) for x in c['new_vs_external']}),63)
            self.assertEqual(c['physical_gates'],'OPEN')
            by={tuple(x['prior_pair']):x for x in rows}
            pitch=110/math.pi
            for side in ('remote_span-1','remote_span1'):
                web=by[('web',side)]['comparisons'][0]
                self.assertAlmostEqual(web['distance_mm'],pitch-3.6-31)
                self.assertEqual(web['status'],'IDEAL_GAP_BELOW_3MM_OPEN')
                rim=by[('rim',side)]['comparisons'][0]
                self.assertEqual(rim['distance_mm'],0.)
                self.assertEqual(rim['status'],'DRIVE_INTERFACE_OPEN')
            for a,b in (('shaft','upper_bridge'),('adapter' if n==13 else 'adapter_body','fore_bridge')):
                p=by[(a,b)]['comparisons'][0]
                self.assertEqual(p['distance_mm'],0.)
                self.assertEqual(p['status'],'STRUCTURAL_INTERFACE_OPEN')
            for x in rows:
                if x['prior_pair'][1]=='remote_elbow_flange':
                    self.assertEqual(x['coverage'],'REPLACEMENT_HYPOTHESIS_NOT_EQUIVALENT')
                    self.assertEqual({q['target'] for q in x['comparisons']},{'wrap_band','flange_negative','flange_positive'})
        self.assertEqual(manifest(self.r)['canonical_report_sha256'],digest(self.r))

if __name__=='__main__':unittest.main()
