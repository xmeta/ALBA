import unittest
from envelope import Part, clearance, segment_dist, assembly, screen, ROOT, load_model
from mass_budget import ledger, evaluate

class EnvelopeTests(unittest.TestCase):
    def test_crossing_segments(self):
        self.assertEqual(segment_dist((0,0),(2,2),(0,2),(2,0)),0)
    def test_parallel_segments(self):
        self.assertAlmostEqual(segment_dist((0,0),(2,0),(1,3),(3,3)),3)
    def test_axial_separation(self):
        a=Part('a','a',(0,0),(2,0),1,0,1)
        b=Part('b','b',(0,0),(2,0),1,5,1)
        self.assertAlmostEqual(clearance(a,b),3)
    def test_touch_not_clearance(self):
        a=Part('a','a',(0,0),(0,0),1,0,1)
        b=Part('b','b',(2,0),(2,0),1,0,1)
        self.assertEqual(clearance(a,b),0)
    def test_folded_regression(self):
        m=load_model(ROOT/'config/nominal.toml')
        p={x.name:x for x in assembly(m,0,-150,0)}
        self.assertLess(clearance(p['upper-1'],p['fore-1']),0)
        p={x.name:x for x in assembly(m,0,-150,35)}
        self.assertGreater(clearance(p['upper-1'],p['fore-1']),3)
    def test_mass_allocation_sensitivity(self):
        m=load_model(ROOT/'config/nominal.toml'); r=ledger()
        a,b=evaluate(m,r,1),evaluate(m,r,1.25)
        self.assertAlmostEqual(b['moving_mass_kg'],1.25*a['moving_mass_kg'])
        self.assertLess(a['moving_mass_kg'],m.arm.moving_arm_mass_target)
        self.assertGreater(b['moving_mass_kg'],m.arm.moving_arm_mass_target)

if __name__=='__main__': unittest.main()
