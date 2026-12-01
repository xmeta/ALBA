import math
import unittest
from envelope import ROOT,load_model
from fork_elbow import pin_reactions,section_moment,rotor_to_shaft,report

class ForkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.r=report(load_model(ROOT/'config/nominal.toml'))
    def test_midpoint_point_load(self):
        loads=[(5,100)]
        self.assertEqual(pin_reactions(loads,0,10),(-50,-50))
        self.assertEqual(section_moment(loads,0,10,0),0)
        self.assertEqual(section_moment(loads,0,10,10),0)
        self.assertEqual(section_moment(loads,0,10,5),-250)
    def test_overhang_transfer(self):
        loads=rotor_to_shaft(100,30,20)
        self.assertEqual(loads,[(-10,-100),(10,200)])
        self.assertEqual(sum(f for _,f in loads),100)
        self.assertEqual(sum(z*f for z,f in loads),3000)
        ra,rb=pin_reactions(loads,-20,40)
        self.assertAlmostEqual(ra,-100/6)
        self.assertAlmostEqual(rb,-500/6)
        self.assertAlmostEqual(section_moment(loads,-20,40,40),0)
    def test_bad_input(self):
        for loads,a,b in [([(0,1)],0,0),([(11,1)],0,10),([(5,float('nan'))],0,10)]:
            with self.assertRaises(ValueError):pin_reactions(loads,a,b)
    def test_reference_and_sweep(self):
        r=self.r; self.assertEqual(r['case_count'],24);self.assertEqual(r['passing_count'],0)
        self.assertEqual(r['reference']['bearing'],'61903-2RS1')
        self.assertAlmostEqual(r['reference_reduction_required_kg'],.03606112368428045)
        self.assertAlmostEqual(min(x['subtotal_kg'] for x in r['cases']),.2834146310148816)
        for x in r['cases']:
            self.assertAlmostEqual(x['subtotal_kg'],sum(x['components_kg'].values()))
            self.assertGreater(x['extra_mass_vs_cantilever_kg'],0)
            self.assertLess(x['unnotched_shaft_stress_MPa'],r['reference']['unnotched_stress_MPa'])
            self.assertLessEqual(x['local_proxy_gap_lower_mm'],x['local_sampled_min_gap_mm']+1e-8)
            self.assertFalse(x['exploratory_filters']['mass_with_reserve'])
    def test_independent_minimum_case_oracles(self):
        r=self.r; x=min(r['cases'],key=lambda x:x['subtotal_kg'])
        self.assertEqual(x['support_z_mm'],[-22.,44.])
        # Same independently bounded forces as previous study; use external
        # load statics for pin reactions, and closed-form section at z=-10.
        f=(r['reference']['radial_reactions_N'][1]-1000)/2
        ra=2000*44/66+f*14/66;rb=2000*22/66+f*52/66
        self.assertAlmostEqual(x['support_reaction_screen_N'][0],ra)
        self.assertAlmostEqual(x['support_reaction_screen_N'][1],rb)
        M=max(ra*12/1000,rb*34/1000)
        # At -10 and +10, independent influence sums are different due to
        # the signed overhung rotor loads: at +10 the right reaction applies.
        self.assertAlmostEqual(x['shaft_moment_screen_Nm'],M)
        self.assertAlmostEqual(x['unnotched_shaft_stress_MPa'],32*M*.017/(math.pi*(.017**4-.012**4))/1e6)
        self.assertAlmostEqual(x['isolated_rail_stress_MPa'],6*max(ra,rb)*60/(4*12**2))

if __name__=='__main__':unittest.main()
