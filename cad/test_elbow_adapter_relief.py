import math
import unittest
from elbow_adapter_relief import ROOT,Annulus,gap,report,manifest,MODES
from evidence_contract import digest

class ReliefTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=report(ROOT/'results')
    def test_gap(self):
        a=Annulus('a','upper',1,2,0,1,1)
        b=Annulus('b','fore',2.75,4,1.75,3,1)
        x=gap(a,b)
        self.assertAlmostEqual(x['raw_gap_mm'],math.hypot(.75,.75))
        self.assertAlmostEqual(x['residual_gap_mm'],math.hypot(.5,.5))
        self.assertAlmostEqual(gap(b,a)['residual_gap_mm'],x['residual_gap_mm'])
        self.assertEqual(gap(a,Annulus('c','fore',2,3,0,1,1))['residual_gap_mm'],0.)
    def test_modes(self):
        cases=self.r['cases']
        self.assertEqual(len(cases),8)
        self.assertEqual(len({c['relief_id'] for c in cases}),8)
        self.assertEqual({(c['bearing'],c['mode']) for c in cases},{(b,m) for b in ('61903-2RS1','61804-2RS1') for m in MODES})
        for b,ri,ro,da,L in (('61903-2RS1',9.5,18,19.15,15),('61804-2RS1',11,19,22.8,13)):
            by={c['mode']:c for c in cases if c['bearing']==b}
            original,full,local,setback=[by[m] for m in MODES]
            self.assertEqual(original['raw_min_gap_mm'],0.)
            self.assertFalse(original['passes_local_sensitivity'])
            self.assertEqual(len(original['cross_owner_contacts']),1)
            self.assertFalse(setback['axial_envelope_path_continuous'])
            self.assertFalse(setback['passes_local_sensitivity'])
            self.assertIsNone(setback['torsional_compliance_ratio'])
            for c in (full,local):
                self.assertEqual(c['physical_gates'],'OPEN')
                self.assertEqual(c['cross_owner_contacts'],[])
                self.assertEqual(c['positive_overlaps'],[])
                self.assertAlmostEqual(c['residual_min_gap_mm'],.5)
                self.assertTrue(c['passes_local_sensitivity'])
                self.assertTrue(c['axial_envelope_path_continuous'])
            relief=da/2+.75
            ratio=(ro**4-relief**4)/(ro**4-ri**4)
            self.assertAlmostEqual(full['polar_J_ratio'],ratio)
            self.assertAlmostEqual(local['polar_J_ratio'],ratio)
            self.assertAlmostEqual(full['area_ratio'],(ro**2-relief**2)/(ro**2-ri**2))
            dm=math.pi*(relief**2-ri**2)*2810e-9
            self.assertAlmostEqual(full['adapter_removed_stock_kg'],dm*L)
            self.assertAlmostEqual(local['adapter_removed_stock_kg'],dm*.75)
            self.assertAlmostEqual(full['torsional_compliance_ratio'],1/ratio)
            self.assertAlmostEqual(local['torsional_compliance_ratio'],(.75/ratio+L-.75)/L)
            self.assertGreater(full['torsional_compliance_ratio'],local['torsional_compliance_ratio'])
        self.assertEqual(manifest(self.r)['canonical_report_sha256'],digest(self.r))

if __name__=='__main__':unittest.main()
