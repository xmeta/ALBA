import itertools
import math
import unittest
from envelope import ROOT,load_model,clearance,PAIRS
from domestic_axial_trade import geometry_report,stack_parts,bounds,project

class AxialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m=load_model(ROOT/'config/nominal.toml');cls.r=geometry_report()

    def test_centered_oracles(self):
        r=self.r
        self.assertEqual(len(r['cases']),270)
        for width,count,lo,hi in ((33,60,30,31.5),(44,0,31,37),(50,0,34,40)):
            rows=[c for c in r['cases'] if c['remote_end_full_width_mm']==width]
            self.assertEqual(len(rows),90)
            self.assertEqual(sum(c['initial']['meets_proxy_target'] for c in rows),count)
            self.assertEqual(min(c['adjusted']['fore_z_mm'] for c in rows),lo)
            self.assertEqual(max(c['adjusted']['fore_z_mm'] for c in rows),hi)
        self.assertAlmostEqual(r['j2_primary_legacy_proxy_center_mm'],113.079911412,places=8)
        self.assertAlmostEqual(r['j2_primary_exact_pitch_center_mm'],113.028379627,places=8)
        e=math.hypot(48,15)-(110/math.pi+3.6+9)
        s=240-math.hypot(188,15)-(110/math.pi+3.6+9)
        for c in r['cases']:
            if c['shoulder_proxy_center_z_mm'] or c['elbow_proxy_center_z_mm']:continue
            width=c['remote_end_full_width_mm'];h=width/2
            self.assertAlmostEqual(c['sufficient_fore_z_mm'],max(30,h+9+math.sqrt(16-e*e)))
            for p in c['initial']['pair_bounds']:
                if p['method'].startswith('elbow shared'):self.assertAlmostEqual(p['planar_lower_bound_mm'],e)
                if p['method'].startswith('shoulder reverse'):self.assertAlmostEqual(p['planar_lower_bound_mm'],s)
            self.assertAlmostEqual(c['initial']['continuous_lower_bound_mm'],4.414087480216972 if width==33 else e)
            self.assertTrue(c['adjusted']['meets_proxy_target'])

    def test_off_grid_bounds_and_asymmetry(self):
        for c in self.r['cases']:
            C=c['j1_center_mm'];h=c['remote_end_full_width_mm']/2
            sz=c['shoulder_proxy_center_z_mm'];ez=c['elbow_proxy_center_z_mm']
            for result in (c['initial'],c['adjusted']):
                rows=result['pair_bounds'];self.assertEqual(len(rows),85)
                self.assertEqual(len({x['pair'] for x in rows}),85)
                self.assertLessEqual(result['continuous_lower_bound_mm'],result['concrete_zero_pose_witness']['gap_mm']+1e-9)
                for q1,q2 in ((-117.3,-149.7),(12.6,69.8),(119.8,149.9)):
                    parts=stack_parts(self.m,q1,q2,C,h,sz,ez,result['fore_z_mm'])
                    actual={' / '.join(sorted((a.name,b.name))):clearance(a,b) for a,b in itertools.combinations(parts,2) if frozenset((a.group,b.group)) in PAIRS}
                    self.assertEqual(set(actual),{p['pair'] for p in rows})
                    for p in rows:self.assertGreaterEqual(actual[p['pair']]+1e-8,p['lower_bound_mm'],p['pair'])
            self.assertGreaterEqual(c['adjusted']['fore_z_mm'],c['sufficient_fore_z_mm'])
            self.assertTrue(c['adjusted']['meets_proxy_target'])
        # Independent end positions must affect different constraints.
        cs=[c for c in self.r['cases'] if c['candidate_id']=='G-J1-530' and c['remote_end_full_width_mm']==44]
        find=lambda s,e:next(c for c in cs if c['shoulder_proxy_center_z_mm']==s and c['elbow_proxy_center_z_mm']==e)
        self.assertLess(find(0,-3)['sufficient_fore_z_mm'],find(0,3)['sufficient_fore_z_mm'])
        self.assertFalse(self.r['hardware_motion_authorized'])

    def test_load_projection(self):
        for s,root,ro in ((10,-22,8.5),(12,-24,10)):
            c=dict(support_z_mm=[-s,s],root_z_mm=root,shaft_radii_mm=[ro,6])
            for R,F in itertools.product((800,2000),(100,150)):
                base=project(c,F,R,30);new=project(c,F,R,37)
                self.assertAlmostEqual(new['right_radial_triangle_bound_N'],R/2+F*(.5+37/(2*s)))
                self.assertAlmostEqual(new['left_radial_triangle_bound_N'],R/2+F*(37/(2*s)-.5))
                self.assertAlmostEqual(new['root_bending_triangle_bound_Nm']-base['root_bending_triangle_bound_Nm'],F*.007)
                section=math.pi*(ro**4-6**4)/(4*ro)
                self.assertAlmostEqual(new['unnotched_root_bending_triangle_bound_MPa'],new['root_bending_triangle_bound_Nm']*1000/section)

if __name__=='__main__':unittest.main()
