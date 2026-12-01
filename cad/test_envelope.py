import itertools
import unittest
from dataclasses import replace
from envelope import Part, clearance, segment_dist, assembly, screen, ROOT, load_model, PAIRS
from mass_budget import ledger, evaluate
from scope import NOMINAL
from verify_evidence import compare, compare_scad

class EnvelopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m=load_model(ROOT/'config/nominal.toml')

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
        p={x.name:x for x in assembly(self.m,0,-150,0)}
        self.assertLess(clearance(p['upper-1'],p['fore-1']),0)
        p={x.name:x for x in assembly(self.m,0,-150,35)}
        self.assertGreater(clearance(p['upper-1'],p['fore-1']),3)
    def test_mass_allocation_sensitivity(self):
        r=ledger(self.m)
        a,b=evaluate(self.m,r,1),evaluate(self.m,r,1.25)
        self.assertAlmostEqual(b['moving_mass_kg'],1.25*a['moving_mass_kg'])
        self.assertLess(a['moving_mass_kg'],self.m.arm.moving_arm_mass_target)
        self.assertGreater(b['moving_mass_kg'],self.m.arm.moving_arm_mass_target)
    def test_unsupported_dimensions_rejected(self):
        rows=ledger(self.m)
        for key,expected in NOMINAL.items():
            section,field=key.split('.')
            changed=replace(self.m,**{section:replace(getattr(self.m,section),**{field:expected*1.1})})
            with self.subTest(field=key):
                for op in (lambda:assembly(changed,0,0),lambda:ledger(changed),lambda:evaluate(changed,rows,1),lambda:screen(changed,0)):
                    with self.assertRaisesRegex(ValueError,'Unsupported CAD/ledger configuration'):
                        op()
    def test_stale_ledger_rejected(self):
        rows=ledger(self.m); rows[0]['mass_kg']*=2
        with self.assertRaisesRegex(ValueError,'Ledger does not match'):
            evaluate(self.m,rows,1)
    def test_wrap_envelope_contains_thickness(self):
        from math import pi
        p={x.name:x for x in assembly(self.m,0,0)}
        for name,teeth,width in [('primary1_output',90,self.m.belts.primary_width),('primary1_input',30,self.m.belts.primary_width),('primary2_output',75,self.m.belts.primary_width),('primary2_input',30,self.m.belts.primary_width),('remote_shoulder_flange',44,self.m.belts.remote_width),('remote_elbow_flange',44,self.m.belts.remote_width)]:
            with self.subTest(name=name):
                self.assertGreaterEqual(p[name].r+1e-10,1000*(teeth*self.m.belts.pitch/(2*pi)+self.m.geometry.remote_belt_radial_thickness))
                self.assertGreaterEqual(p[name].half,500*width)
    def test_evidence_comparator_rejects_drift(self):
        compare({'gap':2.6499},{'gap':2.64990000001})
        for a,b in [({'gap':2.6499},{'gap':2.65}),({'count':0},{'count':1}),({'pairs':['a']},{'pairs':[]})]:
            with self.assertRaises(AssertionError): compare(a,b)
        compare_scad('translate([0.000000,2.000000,0.000000])','translate([-0.000000,2.000001,0.000000])')
        for b in ['translate([0.000000,2.000010,0.000000])','rotate([0.000000,2.000000,0.000000])']:
            with self.assertRaises(AssertionError): compare_scad('translate([0.000000,2.000000,0.000000])',b)
    def test_full_nominal_screen(self):
        # These are regression values for the conservative proxy, not release criteria.
        for z,overlaps,below,gap in [(0,1176,2989,-19.),(35,0,2989,2.6499)]:
            with self.subTest(offset=z):
                result=screen(self.m,z)
                self.assertEqual((result['poses'],result['overlap_poses'],result['below_3mm_poses']),(2989,overlaps,below))
                self.assertAlmostEqual(result['min_gap_mm'],gap,places=4)
                self.assertEqual(result['threshold_mm'],3.)
                parts=assembly(self.m,0,0,z)
                expected={' / '.join(sorted((a.name,b.name))) for a,b in itertools.combinations(parts,2) if frozenset((a.group,b.group)) in PAIRS}
                keys=[p['pair'] for p in result['pair_minima']]
                self.assertEqual(len(keys),85)
                self.assertEqual(set(keys),expected)
                self.assertEqual(len(result['min_gap_by_q2_mm']),61)
                self.assertEqual(result['status'],'SCREEN_ONLY_OPEN')

if __name__=='__main__': unittest.main()
