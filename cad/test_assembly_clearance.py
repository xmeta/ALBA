import json
import math
import tempfile
import unittest
from pathlib import Path

from assembly_geometry import ROOT, build, obj_text, pose_assembly, scad_text, validate_mesh
from assembly_clearance import bounds, pair_diagnostic, sweep, write_pose_examples
from test_assembly_geometry import fixture


class ClearanceTests(unittest.TestCase):
    def test_pose_kinematics_and_exports(self):
        a=build(fixture('spur','webbed-spur',['ro80-lite',2,6.,2.]))
        p=pose_assembly(a,90.,-90.)
        parts={c['id']:c for c in p['components']}
        self.assertEqual(parts['base']['center_mm'],[-0.,-100.,-100.])
        self.assertAlmostEqual(parts['upper_tube_left']['center_mm'][1],120.)
        self.assertAlmostEqual(parts['fore_tube_left']['center_mm'][0],118.)
        self.assertAlmostEqual(parts['fore_tube_left']['center_mm'][1],225.)
        self.assertAlmostEqual(parts['spur_motor']['center_mm'][1],195.)
        self.assertAlmostEqual(parts['spur_wheel_hub']['center_mm'][1],240.)
        self.assertEqual(p,pose_assembly(p,90.,-90.))
        self.assertEqual(a,pose_assembly(p,0.,0.))
        with self.assertRaises(ValueError): pose_assembly(a,0.,151.)
        v=validate_mesh(obj_text(p)); original=validate_mesh(obj_text(a))
        for c in p['components']:
            k=c['id']
            self.assertAlmostEqual(v[k]['volume_mm3']/original[k]['volume_mm3'],1.,places=8)
            for (lo,hi),(l,h) in zip(v[k]['bounds_mm'],bounds(c)):
                self.assertGreaterEqual(lo+1e-7,l)
                self.assertLessEqual(hi-1e-7,h)
        with tempfile.TemporaryDirectory() as d:
            paths=write_pose_examples(a,d)
            self.assertNotEqual(paths['extended']['obj'].read_bytes(),paths['folded']['obj'].read_bytes())
            self.assertEqual(paths['folded']['scad'].read_text(),scad_text(pose_assembly(a,30.,-150.)))
            validate_mesh(paths['folded']['obj'].read_text())

    def test_pair_diagnostics(self):
        a=dict(id='a',shape='ring',axis='z',center_mm=[0.,0.,0.],dimensions_mm=[10.,4.,8.])
        b=dict(a,id='b',dimensions_mm=[7.,4.,0.])
        self.assertEqual(pair_diagnostic(a,b),('SEPARATED_ENVELOPES',1.))
        b['dimensions_mm'][0]=8.
        self.assertEqual(pair_diagnostic(a,b),('ENVELOPE_CONTACT_POSSIBLE',0.))
        b['dimensions_mm'][0]=9.
        self.assertEqual(pair_diagnostic(a,b)[0],'ENVELOPE_OVERLAP_POSSIBLE')

    def test_sample_coverage(self):
        a=build(fixture('spur','webbed-spur',['ro80-lite',2,6.,2.]))
        r=sweep(a,[0.,30.],[0.,-150.])
        self.assertEqual(r['pose_count'],4)
        self.assertEqual(r['pair_count'],math.comb(len(a['components']),2))
        self.assertIsNone(r['actual_collision_free'])
        for p in r['pairs']:
            self.assertEqual(sum(p[k] for k in ('separated_samples','contact_possible_samples','overlap_possible_samples')),4)
        gear=next(p for p in r['pairs'] if set(p['pair'])=={'spur_pinion','spur_wheel_rim'})
        self.assertEqual(gear['relation'],'INTENDED_MESH_UNVERIFIED')

    def test_real_packages(self):
        path=ROOT/'results'
        if not (path/'cad_assembly_packages.json').is_file():
            path=path/'.integration-repro/results'
        load=lambda name:json.loads((path/name).read_text(encoding='utf-8'))
        report=load('cad_assembly_packages.json')
        intake=load('cad_integrated_design_intake.json')
        sources={k:load('cad_'+v+'.json') for k,v in dict(integrated='integrated_link_allocations',belt='evidence_mass_tip',cable='tendon_drive_concept',direct='direct_drive_reference',catalogue='motor_catalogue_reference',spur='webbed_spur_reference',shoulder='coupled_support_lanes').items()}
        by={c['id']:c for c in intake['candidates']}
        for p in report['packages']:
            a=build(by[p['candidate_id']],sources)
            with self.subTest(architecture=a['architecture']):
                self.assertEqual(a['candidate_id'],p['candidate_id'])
                parts={c['id']:c for c in a['components']}
                for name,dimensions in [('J1_lower_bearing',[15.,7.,8.5]),('J1_nested_bearing',[15.,7.,8.5]),('J2_lower_bearing',[31.,12.,20.]),('J2_upper_bearing',[31.,12.,20.])]:
                    self.assertEqual(parts[name]['dimensions_mm'],dimensions)
                    self.assertIn('unresolved',parts[name]['attachment_basis'])
                self.assertIn('fore_web_upper',parts)
                self.assertEqual(parts['fore_web_upper']['attachment_group'],'fore')
                self.assertEqual(set(parts),{c['id'] for c in p['geometry']['components']})
                r=sweep(a,[30.],[0.,-150.])
                self.assertEqual(r['pose_count'],2)
                self.assertEqual(r['pair_count'],math.comb(len(parts),2))
                with tempfile.TemporaryDirectory() as d:
                    write_pose_examples(a,d)


if __name__=='__main__': unittest.main()
