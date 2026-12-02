import math
import unittest
from itertools import product
from compact_nested_shoulder import compliance,bernstein_abs_upper
from nested_shoulder import response
from coaxial_shoulder_screen import ann
from envelope import ROOT
from transmission_evidence_ledger import read_json

class CompactTests(unittest.TestCase):
    def test_beam(self):
        a=ann('a','J2',15.,20.,-96.5,19.,2810.)
        b=ann('b','J2',15.,20.,-96.5,4.,2810.)
        c=ann('c','J2',15.,20.,4.,19.,2810.)
        for x,at in product((-65.,0.,12.),(-90.,-65.,-36.75,0.,12.,19.)):
            self.assertAlmostEqual(compliance([b,c],(-90.,-36.75),x,at,70000.),response(a,(-90.,-36.75),x,at,70000.))
            self.assertAlmostEqual(compliance([b,c],(-90.,-36.75),x,at,70000.),compliance([b,c],(-90.,-36.75),at,x,70000.))
        self.assertGreaterEqual(bernstein_abs_upper(lambda x:x*(1-x),0.,1.),.25)
    def test_report(self):
        r=read_json(ROOT/'results/cad_compact_nested_shoulder.json')
        self.assertEqual((r['case_count'],r['demand_count']),(24,960))
        self.assertEqual(len(r['cases']),24)
        self.assertEqual({(x['outer_bearing'],x['J1_primary_z_mm'],x['shaft_bore_radius_mm'],x['sleeve_long_bore_radius_mm']) for x in r['cases']},set(product(('61808-2RS1','61908-2RS1'),(-140.,-125.,-115.),(6.,7.),(15.,17.))))
        root=read_json(ROOT/'results/cad_shoulder_root_lightweight.json')
        by={(x['architecture'],x['case_id']):x for x in root['cases'] if x['variant']=='combined'}
        counts={k:0 for k in (1.,2.,3.)};passes=0
        for c in r['cases']:
            lane=c['J1_primary_z_mm'];lo=lane-24;ri=c['shaft_bore_radius_mm'];bore=c['sleeve_long_bore_radius_mm']
            self.assertEqual(c['shaft_length_mm'],25-(lo-3.5))
            self.assertAlmostEqual(c['J1_shaft_mass_kg'],math.pi*(8.5**2-ri**2)*c['shaft_length_mm']*7850e-9)
            self.assertAlmostEqual(c['J2_sleeve_mass_kg'],math.pi*((400-bore**2)*100.5+(400-225)*15)*2810e-9)
            self.assertEqual(len(c['demands']),40)
            self.assertEqual({(x['architecture'],x['case_id'],x['primary_reaction_reference_N']) for x in c['demands']},{(*k,P) for k in by for P in (300.,600.,900.,1200.,1500.)})
            for d in c['demands']:
                p=by[d['architecture'],d['case_id']];F=max(x['planar_moving_mass_force_triangle_N'] for x in p['normal_root_loads']+[v['root_load'] for v in p['stops']]);P=d['primary_reaction_reference_N']
                T=(24*P+(25-lo)*F)/(12-lo)
                self.assertAlmostEqual(d['nested_transfer_triangle_N'],T)
                self.assertAlmostEqual(d['J1']['radial_reaction_triangle_N'][1],T)
                for i,other in enumerate((-36.75,-90.)):
                    self.assertAlmostEqual(d['J2_radial_reactions_N'][i],sum(abs(other-x)*v/53.25 for x,v in ((-65.,P),(0.,800.),(12.,T))))
                self.assertAlmostEqual(d['J2_full_torque_twist_rad'],sum(x['full_torque_twist_rad'] for x in d['J2_local_sections']))
                self.assertEqual(len(d['J2_local_sections']),2)
                for x in d['free_overlap_intervals']:
                    self.assertAlmostEqual(x['model_gap_less_hull_mm'],x['nominal_free_radial_gap_mm']-x['model_relative_displacement_hull_mm'])
                    self.assertGreaterEqual(x['model_relative_displacement_hull_mm'],0.)
                for k in counts:counts[k]+=min(d['J1']['minimum_C0_radial_reference_ratio'],d['J2_reference_ratio'])>k
                self.assertIsNone(d['actual_clearance_mm'])
            self.assertEqual(len(c['proxy_screens']),2)
            self.assertTrue(all(len(x['drive_pair_bounds'])==85 for x in c['proxy_screens']))
            self.assertEqual(len(c['attachment_box_screens']),27)
            ok=all(not a['drive_below_4mm'] and not a['shaft_below_4mm'] for a in c['proxy_screens']);passes+=ok
            self.assertEqual(ok,lane==-140. and c['outer_bearing']=='61808-2RS1')
            for a in c['proxy_screens']:
                gap=next(x['lower_bound_mm'] for x in a['drive_pair_bounds'] if x['pair']=='motor2 / primary1_output')
                if lane!=-140.:self.assertAlmostEqual(gap,-5. if lane==-125. else -15.)
            self.assertFalse(c['actual_qualified'])
        self.assertEqual(counts,{1.:960,2.:512,3.:288});self.assertEqual(passes,4)
        self.assertEqual(r['actual_qualified_ids'],[])

if __name__=='__main__':unittest.main()
