import math
import unittest
from elbow_abutment import ROOT,report,dimensions,CATALOGUE,output_manifest
from evidence_contract import digest

class AbutmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=report(ROOT/'results')
    def test_dimension_limits(self):
        c=CATALOGUE['61903-2RS1']
        self.assertFalse(dimensions(c,19,28,.2)['passes_listed_limits'])
        self.assertTrue(dimensions(c,19.15,27.9,.2)['passes_listed_limits'])
        self.assertFalse(dimensions(c,19.4,27.9,.2)['passes_listed_limits'])
        self.assertFalse(dimensions(c,19.15,28.1,.2)['passes_listed_limits'])
        self.assertFalse(dimensions(c,19.15,27.9,.3)['passes_listed_limits'])
        with self.assertRaises(ValueError):dimensions(c,float('nan'),27.9,.2)
        with self.assertRaises(ValueError):dimensions(c,19.15,18,.2)
    def test_stock_and_contacts(self):
        self.assertEqual([x['bearing'] for x in self.r['candidates']],['61903-2RS1','61804-2RS1'])
        for c,(d,D,da,Da,L) in zip(self.r['candidates'],((17,30,19.15,27.9,13),(20,32,22.8,29.9,17))):
            self.assertEqual(c['spacer_span_mm'],L)
            self.assertEqual(c['physical_gates'],'OPEN')
            self.assertFalse(c['prior_outward_diameter_screen']['passes_listed_limits'])
            self.assertTrue(c['proposed_diameter_screen']['passes_listed_limits'])
            self.assertIsNone(c['proposed_diameter_screen']['seal_clearance_mm'])
            self.assertIsNone(c['proposed_diameter_screen']['housing_min_mm'])
            mass=math.pi/4*(L+3)*1e-9*((da**2-d**2)*7850+(D**2-Da**2)*2810)
            self.assertAlmostEqual(c['proposed_stock_mass_kg'],mass,places=12)
            self.assertEqual(len(c['proposed_faces']),8)
            self.assertEqual({x['status'] for x in c['proposed_faces']},{'AXIAL_FACE_CONTACT'})
            self.assertEqual(c['positive_overlaps'],[])
            # Original rotating adapter bore is d+2, smaller than new collar OD.
            # At z=hub_half the fixed positive collar and rotating adapter touch.
            self.assertEqual({frozenset(x['pair']) for x in c['cross_owner_contacts']},
                             {frozenset(('adapter','inner_collar_positive'))})
            contact=c['cross_owner_contacts'][0]
            self.assertEqual(contact['status'],'AXIAL_FACE_CONTACT')
            self.assertAlmostEqual(contact['axial_face_area_mm2'],math.pi/4*(da**2-(d+2)**2))
            self.assertEqual(c['status'],'CROSS_OWNER_CONTACT_REDESIGN')
        self.assertEqual(output_manifest(self.r)['canonical_report_sha256'],digest(self.r))
if __name__=='__main__':unittest.main()
