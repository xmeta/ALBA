import math
import unittest
from elbow_retention import ROOT,Annulus,interface,report

class RetentionTests(unittest.TestCase):
    def test_intersection_oracles(self):
        a=Annulus('a','upper',2.,4.,0.,3.,1000.)
        b=Annulus('b','fore',3.,5.,1.,4.,1000.)
        x=interface(a,b)
        self.assertEqual(x['status'],'POSITIVE_VOLUME_OVERLAP')
        self.assertAlmostEqual(x['intersection_volume_mm3'],14*math.pi)
        self.assertEqual(interface(a,Annulus('c','fore',4.,5.,0.,3.,1000.))['status'],'RADIAL_SURFACE_CONTACT')
        x=interface(a,Annulus('d','fore',3.,5.,3.,4.,1000.))
        self.assertEqual(x['status'],'AXIAL_FACE_CONTACT')
        self.assertAlmostEqual(x['axial_face_area_mm2'],7*math.pi)
        self.assertEqual(interface(a,Annulus('e','fore',4.,5.,3.,4.,1000.))['status'],'EDGE_CONTACT')
        self.assertEqual(interface(a,Annulus('f','fore',4.1,5.,0.,3.,1000.))['status'],'DISJOINT')
        with self.assertRaises(ValueError):Annulus('bad','upper',4.,3.,0.,3.,1000.)
        with self.assertRaises(ValueError):Annulus('bad','upper',0.,3.,0.,3.,float('nan'))

    def test_three_seeds(self):
        r=report(ROOT/'results')
        self.assertEqual(r['status'],'AXIAL_STACK_CONCEPT_ONLY_OPEN')
        for c in r['candidates']:
            n=len(c['stations']);self.assertEqual(c['pair_count'],n*(n-1)//2)
            self.assertEqual(len({tuple(x['pair']) for x in c['interfaces']}),c['pair_count'])
            self.assertEqual(c['positive_overlap_pairs'],[])
            self.assertEqual(c['physical_gates'],'OPEN')
            self.assertEqual(len(c['proposed_capture_faces']),4)
            for f in c['proposed_capture_faces']:
                self.assertEqual(f['contact'],'AXIAL_FACE_CONTACT')
                self.assertGreater(f['envelope_face_area_mm2'],0.)
            if c['bearing']=='RE 3010':
                self.assertEqual(c['added_retention_stock_kg'],0.)
                self.assertEqual(c['missing_inward_stops'],[])
                self.assertEqual(n,10)
                # Annular face intersections of the catalogue envelope.
                a=math.pi*(18.75**2-15**2);b=math.pi*(27.5**2-24.25**2)
                self.assertEqual(len(c['proposed_capture_faces']),4)
                for f,e in zip(c['proposed_capture_faces'],(a,a,b,b)):
                    self.assertAlmostEqual(f['envelope_face_area_mm2'],e)
            else:
                self.assertEqual(n,11)
                self.assertEqual(len(c['missing_inward_stops']),4)
                d,D=(17.,30.) if c['bearing']=='61903-2RS1' else (20.,32.)
                inner=math.pi*(d+1);outer=math.pi*(D-1)
                self.assertAlmostEqual(c['added_retention_stock_kg'],2*1.5e-9*(inner*7850+outer*2810))
                for f,e in zip(c['proposed_capture_faces'],(inner,outer,inner,outer)):
                    self.assertAlmostEqual(f['envelope_face_area_mm2'],e)
if __name__=='__main__':unittest.main()
