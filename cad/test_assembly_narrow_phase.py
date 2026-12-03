import json
import unittest

from assembly_geometry import ROOT,build
from assembly_narrow_phase import diagnose,primitive_pair,SEPARATED,POSITIVE,UNKNOWN
from test_assembly_geometry import fixture


def box(x,y,z=0.,angle=0.,dims=(10.,2.,2.)):
    return dict(shape='box',axis='z',center_mm=[x,y,z],rotation_z_deg=angle,dimensions_mm=list(dims))


def ring(x,y,z=0.,ro=10.,ri=8.,h=2.,axis='z',angle=0.):
    return dict(shape='ring',axis=axis,center_mm=[x,y,z],rotation_z_deg=angle,dimensions_mm=[ro,h,ri])


class NarrowPhaseTests(unittest.TestCase):
    def test_obb_false_broad_overlap(self):
        a=box(0,0,angle=45)
        self.assertEqual(primitive_pair(a,box(0,4,angle=45)),SEPARATED)
        self.assertEqual(primitive_pair(a,box(0,1,angle=45)),POSITIVE)
        self.assertEqual(primitive_pair(a,box(0,0,z=2,angle=45)),UNKNOWN)
        self.assertEqual(primitive_pair(a,box(0,0,z=2+1e-8,angle=45)),UNKNOWN)

    def test_annuli(self):
        a=ring(0,0)
        self.assertEqual(primitive_pair(a,ring(0,0,ro=7,ri=0)),SEPARATED)
        self.assertEqual(primitive_pair(a,ring(0,0,ro=8,ri=0)),UNKNOWN)
        self.assertEqual(primitive_pair(a,ring(1,0,ro=8,ri=0)),POSITIVE)
        self.assertEqual(primitive_pair(a,ring(20,0)),UNKNOWN)
        self.assertEqual(primitive_pair(a,ring(19,0)),POSITIVE)
        self.assertEqual(primitive_pair(a,ring(0,0,z=3)),SEPARATED)
        self.assertEqual(primitive_pair(ring(0,0,axis='x',angle=30),ring(0,0,axis='x',angle=30,ro=7,ri=0)),SEPARATED)
        self.assertEqual(primitive_pair(ring(0,0,axis='x'),ring(0,0,axis='x',angle=1)),UNKNOWN)
        self.assertEqual(primitive_pair(a,box(9,0)),UNKNOWN)

    def test_adaptive_budget_and_intended(self):
        a=build(fixture('spur','webbed-spur',['ro80-lite',2,6.,2.]))
        p=dict(candidate_id=a['candidate_id'],geometry=a,nominal_interfaces=dict(checks=[dict(male_id='spur_pinion',female_id='spur_wheel_rim')]))
        r=diagnose(p,13)
        self.assertEqual(r,diagnose(p,13))
        self.assertEqual(r['pose_count'],13)
        self.assertEqual(len(set(map(tuple,r['sampled_poses_deg']))),13)
        self.assertEqual(sum(r['status_counts'].values()),13*r['pair_count'])
        self.assertIsNone(r['actual_collision_free'])
        rec=next(x for x in r['observed_pairs'] if set(x['pair'])=={'spur_pinion','spur_wheel_rim'})
        self.assertTrue(rec['nominal_interface'])
        self.assertGreater(rec['counts'].get(POSITIVE,0),0)
        self.assertTrue(all(sum(x['counts'].values())==13 for x in r['observed_pairs']))
        self.assertEqual(r['physical_gates'],'OPEN')

    def test_real_packages(self):
        path=ROOT/'results'
        if not (path/'cad_assembly_packages.json').is_file():
            path=path/'.integration-repro/results'
        report=json.loads((path/'cad_assembly_packages.json').read_text(encoding='utf-8'))
        self.assertEqual(len(report['packages']),4)
        for p in report['packages']:
            with self.subTest(architecture=p['architecture']):
                r=diagnose(p,13)
                self.assertEqual(r['candidate_id'],p['candidate_id'])
                self.assertEqual(r['pose_count'],13)
                self.assertEqual(sum(r['status_counts'].values()),r['pose_count']*r['pair_count'])
                self.assertTrue(any(x['nominal_interface'] for x in r['observed_pairs']))
                self.assertTrue(any(not x['nominal_interface'] and x['counts'].get(POSITIVE,0)>0 for x in r['observed_pairs']))


if __name__=='__main__': unittest.main()
