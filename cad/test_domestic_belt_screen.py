import math
import unittest
from domestic_belt_screen import report,geometry

class DomesticTests(unittest.TestCase):
    def test_population_and_geometry(self):
        r=report()
        expected={'S5M':(525,530,545,550),'G':(525,530,545,550),'EX':(525,550)}
        self.assertEqual({x['candidate_id'] for x in r['candidates']},{f'{f}-J1-{L}' for f,ls in expected.items() for L in ls})
        self.assertEqual(len(r['candidates']),10)
        self.assertAlmostEqual(r['nominal_geometry']['j1']['center_mm'],106.61844359814907)
        known={525:100.98677844833895,530:103.81286909732918,545:112.17613188624557,550:114.93159327812924}
        for c in r['candidates']:
            self.assertFalse(c['supplier_approved']);self.assertEqual(c['physical_gates'],'OPEN')
            self.assertTrue(all(v is None for v in c['unknowns'].values()))
            for key,g in c['stages'].items():
                z1,z2=g['pulley_teeth'];R1=5*z1/(2*math.pi);R2=5*z2/(2*math.pi);C=g['center_mm']
                alpha=math.asin((R2-R1)/C)
                L=2*C*math.cos(alpha)+(math.pi-2*alpha)*R1+(math.pi+2*alpha)*R2
                self.assertAlmostEqual(L,g['length_mm'],places=9)
                self.assertAlmostEqual(g['small_wrap_deg'],180-2*math.degrees(alpha))
                self.assertAlmostEqual(g['ideal_small_teeth_in_wrap'],z1*g['small_wrap_deg']/360)
                self.assertAlmostEqual(g['pitch_circle_gap_mm'],C-R1-R2)
                self.assertIsNone(g['actual_clearance']);self.assertIsNone(g['actual_mesh_capacity'])
                self.assertIsNone(g['actual_pulley_geometry']);self.assertIsNone(g['price_jpy'])
                if key=='j1':self.assertAlmostEqual(C,known[g['length_mm']])
                elif key=='j2_primary':self.assertAlmostEqual(C,113.028379627,places=8)
                else:self.assertAlmostEqual(C,240.);self.assertIsNone(g['pitch_gap_screen'])
                if key!='j2_remote':
                    self.assertAlmostEqual(g['pitch_circle_gap_margin_mm'],C-R1-R2-5)
                    self.assertEqual(g['pitch_gap_screen'],C-R1-R2>=5)
                self.assertEqual(g['ideal_mesh_screen'],g['ideal_small_teeth_in_wrap']>=10)
                for listing in g['pulley_tooth_listing']:
                    status='NOT_CHECKED'
                    if c['candidate_id'].startswith('G-'):
                        status='LISTED_REFERENCE_NOT_CONFIRMED_ORDERABLE' if listing['teeth'] in (30,44) else 'NOT_LISTED_CONFIRM_CUSTOM'
                    self.assertEqual(listing['status'],status)
        self.assertIsNone(r['actual_selected_candidate_id'])
    def test_invalid_geometry(self):
        for L in (450,451,0,float('nan')):
            with self.assertRaises(ValueError):geometry(5,30,90,L,5,10)

if __name__=='__main__':unittest.main()
