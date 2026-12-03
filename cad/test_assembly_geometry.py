import math
import itertools
import tempfile
import unittest
from pathlib import Path

from assembly_geometry import build, obj_text, scad_text, validate_mesh, write_cad


def fixture(a, kind, tail):
    return dict(id='fixture-'+kind, architecture=a, kind=kind,
                source_identity=['fixture-case', 'balanced', *tail],
                modeled_link_mass_com_inertia=[[.2,.12,.001],[.3,.1,.002]])


class AssemblyGeometryTests(unittest.TestCase):
    def test_source_geometry(self):
        c = fixture('spur','webbed-spur',['ro80-lite',2,6.,2.])
        s = dict(case_id='fixture-case',design_id='balanced',chord_mm=16.,trim_mm=52.,fore_z_mm=33.,
                 geometry=dict(revised_elbow_annular_stations=[
                     dict(name='web',ri=23.,ro=31.,z0=-1.,z1=1.),
                     dict(name='ring_catalogue',ri=15.,ro=20.5,z0=-5.,z1=5.)]),
                 mass_ledger=[dict(name='fore_bridge',owner='fore',box_mm=[-23.,48.,-23.,23.,33.,39.])])
        g = dict(source_identity=c['source_identity'],geometry=dict(motor_axis_upper_x_m=.195,
                 pinion=dict(outer_radius_mm=16.5,face_width_mm=6.,bore_radius_mm=6.)),
                 wheel_stock=dict(annuli=[dict(ri_mm=ri,ro_mm=ro,thickness_mm=t) for ri,ro,t in
                                         [(23.,25.,6.),(25.,25.125,2.),(25.125,31.5,6.)]]))
        sources = dict(integrated=dict(cases=[s]),spur=dict(cases=[g]))
        a = build(c,sources)
        parts = {p['id']:p for p in a['components']}
        self.assertEqual(parts['elbow_bearing']['dimensions_mm'],[20.5,10.,15.])
        self.assertNotIn('elbow_web',parts)
        self.assertEqual(parts['spur_wheel_web']['dimensions_mm'],[25.125,2.,25.])
        self.assertEqual(parts['link_fore_bridge']['center_mm'],[252.5,0.,36.])
        self.assertTrue(a['source_geometry_matches']['drive'])
        validate_mesh(obj_text(a))
        with self.assertRaises(ValueError):
            build(c,dict(integrated=dict(cases=[s,s])))

    def test_all_source_identity_variants(self):
        # Source populations from the four-architecture report, including both
        # catalogue residual owners and the full-width spur controls.
        tails = [('belt','belt',[v]) for v in ('control','S5M_reference','G_reference','EX_reference','G_tip_compact','G_tip_long')]
        tails += [('cable','cable',list(v)) for v in itertools.product((2.,3.,4.,5.),(2.,3.))]
        tails += [('direct','direct',list(v)) for v in itertools.product((.15,.25,.4),(.25,.5),(35.,45.))]
        tails += [('direct','catalogue-ro',[m,o]) for m,o in [('ro80-lite','upper'),('ro100-lite','upper'),('ro100-standard','upper'),('ro100-standard','fore')]]
        tails += [('spur','webbed-spur',[m,r,w,t]) for m,r,w in itertools.product(('ro80-lite','ro100-lite'),(2,3,5),(6.,10.)) for t in (2.,4.,w)]
        self.assertEqual(len(tails),66)
        for a,k,tail in tails:
            for design in ('balanced','light','section'):
                c=fixture(a,k,tail); c['source_identity'][1]=design
                result=build(c)
                self.assertEqual(result['source_identity'],c['source_identity'])
                if a=='spur':
                    rings=[p['dimensions_mm'] for p in result['components'] if p['id'].startswith('spur_wheel_')]
                    self.assertEqual(rings[0][0],rings[1][2])
                    self.assertEqual(rings[1][0],rings[2][2])
                    self.assertTrue(all(r[0]>r[2] for r in rings))

    def test_all_architectures(self):
        cases = [fixture('belt','belt',['G_tip_compact']),
                 fixture('cable','cable',[2.,2.]),
                 fixture('direct','direct',[.3,.5,45.]),
                 fixture('direct','catalogue-ro',['ro80-lite','upper']),
                 fixture('spur','webbed-spur',['ro80-lite',3,6.,2.])]
        for c in cases:
            with self.subTest(kind=c['kind']):
                a = build(c)
                self.assertEqual(a['candidate_id'],c['id'])
                self.assertEqual(a['source_identity'],c['source_identity'])
                self.assertEqual(a['modeled_link_mass_com_inertia'],c['modeled_link_mass_com_inertia'])
                self.assertEqual(a['physical_gates'],'OPEN')
                self.assertFalse(a['hardware_motion_authorized'])
                self.assertIsNone(a['actual_complete_CAD'])
                parts = {p['id']:p for p in a['components']}
                self.assertEqual(len(parts),len(a['components']))
                self.assertTrue({'base','upper_link','fore_link','shoulder','remote_drive','balancer','guard','tool','safety'} <= {p['role'] for p in parts.values()})
                self.assertTrue(all(p['missing_geometry'] and not p['actual_geometry_verified'] for p in parts.values()))
                mesh = obj_text(a)
                stats = validate_mesh(mesh)
                self.assertEqual(set(stats),set(parts))
                self.assertEqual(mesh,obj_text(build(c)))
                self.assertEqual(scad_text(a),scad_text(build(c)))
                for name, p in parts.items():
                    d = p['dimensions_mm']
                    if p['shape']=='box':
                        volume = math.prod(d)
                        extent = d
                    else:
                        ro,h,ri = d
                        volume = 32*math.sin(2*math.pi/64)*(ro*ro-ri*ri)*h
                        extent = [2*ro]*3
                        extent['xyz'.index(p['axis'])]=h
                    self.assertAlmostEqual(stats[name]['volume_mm3']/volume,1.,places=8)
                    for axis,(lo,hi) in enumerate(stats[name]['bounds_mm']):
                        self.assertAlmostEqual(hi-lo,extent[axis],places=8)
                        self.assertAlmostEqual((hi+lo)/2,p['center_mm'][axis],places=8)
                with tempfile.TemporaryDirectory() as directory:
                    paths = write_cad(a,Path(directory))
                    self.assertEqual(paths['obj'].read_bytes(),mesh.encode())
                    self.assertEqual(paths['scad'].read_bytes(),scad_text(a).encode())

    def test_mesh_negative(self):
        mesh = obj_text(build(fixture('belt','belt',['G_tip_compact'])))
        lines = mesh.splitlines()
        idx = next(i for i,line in enumerate(lines) if line.startswith('f '))
        for bad in (lines[:idx]+lines[idx+1:],lines[:idx]+['f 1 1 2']+lines[idx+1:],
                    lines[:idx]+['f 999999 2 3']+lines[idx+1:]):
            with self.assertRaises(ValueError):
                validate_mesh('\n'.join(bad))

    def test_source_dimensions(self):
        a = build(fixture('spur','webbed-spur',['ro80-lite',3,10.,4.]))
        parts = {p['id']:p for p in a['components']}
        self.assertEqual(parts['spur_pinion']['center_mm'][0],180.)
        self.assertEqual(parts['spur_wheel_web']['dimensions_mm'][1],4.)
        self.assertEqual(parts['spur_wheel_rim']['dimensions_mm'][0],46.5)
        self.assertEqual(parts['upper_tube_left']['dimensions_mm'],[10.,136.,9.])
        self.assertEqual(parts['fore_tube_left']['center_mm'],[358.,-15.,33.])


if __name__=='__main__':
    unittest.main()
