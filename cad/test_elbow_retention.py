import json
import math
import shutil
import tempfile
import unittest
from itertools import combinations
from pathlib import Path
from elbow_retention import ROOT,Annulus,interface,report,manifest,STUDY_VERSION
from evidence_contract import SOURCES,VERSION,digest

class RetentionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=report(ROOT/'results')

    def test_intersection_oracles(self):
        a=Annulus('a','upper',2.,4.,0.,3.,1000.)
        b=Annulus('b','fore',3.,5.,1.,4.,1000.)
        x=interface(a,b)
        self.assertEqual(x['status'],'POSITIVE_VOLUME_OVERLAP')
        self.assertAlmostEqual(x['intersection_volume_mm3'],14*math.pi)
        self.assertEqual(interface(a,Annulus('c','fore',4.,5.,0.,3.,1000.))['status'],'RADIAL_SURFACE_CONTACT')
        x=interface(a,Annulus('d','fore',3.,5.,3.,4.,1000.))
        self.assertEqual(x['status'],'AXIAL_FACE_CONTACT')
        self.assertAlmostEqual(x['axial_face_area_mm2'],7*math.pi)
        self.assertEqual(interface(a,Annulus('e','fore',4.,5.,3.,4.,1000.))['status'],'EDGE_CONTACT')
        self.assertEqual(interface(a,Annulus('f','fore',4.1,5.,0.,3.,1000.))['status'],'DISJOINT')
        for other in (b,Annulus('c','fore',4.,5.,0.,3.,1000.),
                      Annulus('d','fore',3.,5.,3.,4.,1000.),
                      Annulus('e','fore',4.,5.,3.,4.,1000.),
                      Annulus('f','fore',4.1,5.,0.,3.,1000.),
                      Annulus('g','fore',3.,5.,4.,5.,1000.)):
            left=interface(a,other);right=interface(other,a)
            self.assertEqual(left.pop('pair'),list(reversed(right.pop('pair'))))
            self.assertEqual(left,right)
        gap=interface(a,Annulus('g','fore',3.,5.,4.,5.,1000.))
        self.assertEqual(gap['status'],'DISJOINT')
        self.assertEqual(gap['axial_interval_overlap_mm'],-1.)
        self.assertEqual(gap['intersection_volume_mm3'],0.)
        self.assertEqual(gap['axial_face_area_mm2'],0.)
        with self.assertRaises(ValueError):Annulus('bad','upper',4.,3.,0.,3.,1000.)
        with self.assertRaises(ValueError):Annulus('bad','upper',0.,3.,0.,3.,float('nan'))

    def test_three_seeds(self):
        r=self.r
        self.assertEqual(r['status'],'AXIAL_STACK_CONCEPT_ONLY_OPEN')
        for c in r['candidates']:
            n=len(c['stations']);self.assertEqual(c['pair_count'],n*(n-1)//2)
            self.assertEqual(len({tuple(x['pair']) for x in c['interfaces']}),c['pair_count'])
            self.assertEqual(c['positive_overlap_pairs'],[])
            self.assertEqual(c['physical_gates'],'OPEN')
            self.assertEqual(len(c['proposed_capture_faces']),4)
            for f in c['proposed_capture_faces']:
                self.assertEqual(f['contact'],'AXIAL_FACE_CONTACT')
                self.assertGreater(f['envelope_face_area_mm2'],0.)
            if c['bearing']=='RE 3010':
                self.assertEqual(c['added_retention_stock_kg'],0.)
                self.assertEqual(c['missing_inward_stops'],[])
                self.assertEqual(n,10)
                # Annular face intersections of the catalogue envelope.
                a=math.pi*(18.75**2-15**2);b=math.pi*(27.5**2-24.25**2)
                self.assertEqual(len(c['proposed_capture_faces']),4)
                for f,e in zip(c['proposed_capture_faces'],(a,a,b,b)):
                    self.assertAlmostEqual(f['envelope_face_area_mm2'],e)
            else:
                self.assertEqual(n,11)
                self.assertEqual(len(c['missing_inward_stops']),4)
                d,D=(17.,30.) if c['bearing']=='61903-2RS1' else (20.,32.)
                inner=math.pi*(d+1);outer=math.pi*(D-1)
                self.assertAlmostEqual(c['added_retention_stock_kg'],2*1.5e-9*(inner*7850+outer*2810))
                for f,e in zip(c['proposed_capture_faces'],(inner,outer,inner,outer)):
                    self.assertAlmostEqual(f['envelope_face_area_mm2'],e)
    def test_exact_stations_and_connections(self):
        for c in self.r['candidates']:
            # Independent explicit endpoint table (owner, ri, ro, z0, z1).
            if c['bearing']=='RE 3010':
                expected={
                    'steel_stub':('upper',12,15,-19.5,7),
                    'ring_catalogue':('bearing',15,27.5,-5,5),
                    'outer_seat':('fore',27.5,30,-5,5),
                    'inner_clamp_negative':('upper',15,18.75,-7,-5),
                    'outer_clamp_negative':('fore',24.25,30,-7,-5),
                    'inner_clamp_positive':('upper',15,18.75,5,7),
                    'outer_clamp_positive':('fore',24.25,30,5,7),
                    'rotor_extension':('fore',27.5,30,7,30),
                    'rim':('fore',31,34.5,-12.5,12.5),
                    'web':('fore',30,31,-1.25,1.25)}
                radial=[('steel_stub','ring_catalogue'),('ring_catalogue','outer_seat'),
                        ('steel_stub','inner_clamp_negative'),('steel_stub','inner_clamp_positive'),
                        ('outer_seat','web'),('web','rim')]
                faces=[('ring_catalogue',f'{ring}_clamp_{side}') for ring in ('inner','outer') for side in ('negative','positive')]
            else:
                r,R,s,half,root,end={
                    '61903-2RS1':(8.5,15,10,15,-22,15.5),
                    '61804-2RS1':(10,16,12,17,-24,17.5)}[c['bearing']]
                expected={'shaft':('upper',6,r,root,end),'hub':('fore',R,R+3,-half,half),
                          'adapter':('fore',r+1,R+3,half,30),
                          'rim':('fore',31,34.5,-12.5,12.5),'web':('fore',R+3,31,-1.25,1.25)}
                for side,lo,hi,a,b in (('negative',-s-3.5,-s+3.5,-s-5,-s-3.5),
                                        ('positive',s-3.5,s+3.5,s+3.5,s+5)):
                    expected['bearing_'+side]=('bearing',r,R,lo,hi)
                    expected['inner_collar_'+side]=('upper',r,r+1,a,b)
                    expected['outer_lip_'+side]=('fore',R-1,R,a,b)
                radial=[('shaft','bearing_'+side) for side in ('negative','positive')]
                radial += [('hub','bearing_'+side) for side in ('negative','positive')]
                radial += [('shaft','inner_collar_'+side) for side in ('negative','positive')]
                radial += [('hub','outer_lip_'+side) for side in ('negative','positive')]
                radial += [('hub','web'),('web','rim')]
                faces=[('bearing_'+side,f'{ring}_{kind}_{side}') for side in ('negative','positive') for ring,kind in (('inner','collar'),('outer','lip'))]
            actual={a['name']:tuple(a[k] for k in ('owner','ri','ro','z0','z1')) for a in c['stations']}
            self.assertEqual(actual,expected)
            states={frozenset(x['pair']):x['status'] for x in c['interfaces']}
            self.assertEqual(set(states),{frozenset(x) for x in combinations(expected,2)})
            for pair in radial:self.assertEqual(states[frozenset(pair)],'RADIAL_SURFACE_CONTACT',pair)
            self.assertEqual({(x['bearing'],x['retention']) for x in c['proposed_capture_faces']},set(faces))
            for pair in faces:self.assertEqual(states[frozenset(pair)],'AXIAL_FACE_CONTACT',pair)

    def test_parent_provenance_and_manifest(self):
        parent=json.loads((ROOT/'results/cad_integrated_elbow.json').read_text())
        self.assertEqual(self.r['study_version'],STUDY_VERSION)
        self.assertEqual(self.r['comparison_contract'],VERSION)
        self.assertEqual(self.r['integrated_parent_sha256'],digest(parent))
        for seed,c in zip(parent['candidates'],self.r['candidates']):
            self.assertEqual(c['parent_concept_id'],seed['concept_id'])
            self.assertEqual(c['parent_design_key'],seed['design_key'])
            self.assertEqual(c['parent_id'],seed['parent_id'])
            self.assertEqual(c['parent_source_sha256'],seed['parent_source_sha256'])
        self.assertEqual(manifest(self.r)['canonical_report_sha256'],digest(self.r))

    def test_reject_tampered_parent_and_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);filename='cad_integrated_elbow.json'
            for f in (*SOURCES.values(),filename):shutil.copyfile(ROOT/'results'/f,p/f)
            original=(p/filename).read_text()
            def reject(change):
                d=json.loads(original)
                change(d)
                (p/filename).write_text(json.dumps(d))
                with self.assertRaises(ValueError):report(p)
                (p/filename).write_text(original)
            reject(lambda d:d['candidates'][0].update(concept_id='forged'))
            reject(lambda d:d['candidates'][0]['design_key'].update(spacing_mm=24))
            reject(lambda d:d['candidates'][0].update(parent_source_sha256='0'*64))
            reject(lambda d:d['candidates'].append(d['candidates'][0]))
            (p/filename).write_text('{"status":"duplicate",'+original.lstrip()[1:])
            with self.assertRaises(ValueError):report(p)
            (p/filename).write_text(original)
            f=p/SOURCES['cantilever'];d=json.loads(f.read_text())
            d['catalogue'][0]['C0_N']+=100
            f.write_text(json.dumps(d))
            with self.assertRaises(ValueError):report(p)

if __name__=='__main__':unittest.main()
