import math
import unittest
from elbow_web_relocation import ROOT,report,manifest,reachable
from evidence_contract import digest

class WebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.r=report(ROOT/'results')

    def test_graph(self):
        self.assertEqual(reachable([('a','b'),('c','b'),('d','e')],'a'),{'a','b','c'})

    def test_population_and_independent_geometry(self):
        cases=self.r['cases']
        self.assertEqual(len(cases),24)
        self.assertEqual(len({x['case_id'] for x in cases}),24)
        self.assertEqual({(x['bearing'],x['adapter_mode'],x['design_key']['mode'],x['design_key']['side_gap_mm']) for x in cases},
            {(b,a,m,g) for b in ('61903-2RS1','61804-2RS1') for a in ('through_bore','local_counterbore') for m in ('centered','positive','negative') for g in (0.,.75)})
        p=110/math.pi
        for c in cases:
            mode=c['design_key']['mode'];g=c['design_key']['side_gap_mm'];s={x['name']:x for x in c['stations']}
            self.assertEqual(c['physical_gates'],'OPEN')
            self.assertEqual(len(c['external_checks']),88)
            self.assertEqual(len({tuple(x['pair']) for x in c['external_checks']}),88)
            self.assertEqual(len(c['solid_interfaces']),len(s)*(len(s)-1)//2)
            self.assertEqual(len(c['wrap_vs_solids']),len(s))
            self.assertEqual((s['rim']['z0'],s['rim']['z1']),(-12.5-g,12.5+g))
            self.assertEqual((s['web']['z0'],s['web']['z1']),{'centered':(-1.25,1.25),'positive':(16.,18.5),'negative':(-18.5,-16.)}[mode])
            d=p-3.6-31
            expected=d if mode=='centered' else math.hypot(d,3.5)
            for x in c['web_span_gaps']:self.assertAlmostEqual(x['distance_mm'],expected)
            self.assertAlmostEqual(c['web_wrap_gap_mm'],expected)
            for x in c['belt_side_gaps']:
                self.assertEqual(x['axial_gap_mm'],g)
                self.assertEqual(x['residual_mm'],g-.25)
                self.assertEqual(x['ideal_distance_mm'],g)
            expected_mass=math.pi*((34.5**2-31**2)*2*g+((p+3.6)**2-31**2)*8)*2810e-9
            self.assertAlmostEqual(c['added_rim_and_flange_stock_kg'],expected_mass,places=12)
            self.assertEqual(c['local_filters']['side_gap'],g==.75)
            self.assertEqual(c['local_filters']['web_span_gap'],mode!='centered')
            self.assertEqual(c['local_filters']['web_wrap_gap'],mode!='centered')
            # Centered web directly joins hub/rim; relocated positive web
            # connects to the positive adapter and, only with shifted
            # flange, to rim through that flange (at g=0 also .5 mm contact).
            self.assertEqual(c['local_filters']['path_to_web'],mode!='negative' or c['bearing']=='61804-2RS1')
            self.assertEqual(c['local_filters']['path_to_rim'],c['local_filters']['path_to_web'])
            self.assertEqual(c['positive_overlap_pairs'],[])
            self.assertEqual(c['cross_owner_contact_pairs'],[])
            self.assertEqual(c['passes_local_sensitivity'],mode!='centered' and g==.75 and (mode=='positive' or c['bearing']=='61804-2RS1'))
        self.assertEqual(sum(c['passes_local_sensitivity'] for c in cases),6)
        self.assertEqual(manifest(self.r)['canonical_report_sha256'],digest(self.r))

if __name__=='__main__':unittest.main()
