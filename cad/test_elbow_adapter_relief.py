import math
import unittest
from elbow_adapter_relief import ROOT,Annulus,gap,report,manifest,MODES,evaluate
from elbow_abutment import report as abutment_report
from evidence_contract import digest

class ReliefTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=report(ROOT/'results')
    def test_gap(self):
        a=Annulus('a','upper',1,2,0,1,1)
        b=Annulus('b','fore',2.75,4,1.75,3,1)
        x=gap(a,b)
        self.assertAlmostEqual(x['raw_gap_mm'],math.hypot(.75,.75))
        self.assertAlmostEqual(x['residual_gap_mm'],math.hypot(.5,.5))
        self.assertAlmostEqual(gap(b,a)['residual_gap_mm'],x['residual_gap_mm'])
        self.assertEqual(gap(a,Annulus('c','fore',2,3,0,1,1))['residual_gap_mm'],0.)
    def test_modes(self):
        cases=self.r['cases']
        self.assertEqual(len(cases),8)
        self.assertEqual(len({c['relief_id'] for c in cases}),8)
        self.assertEqual({(c['bearing'],c['mode']) for c in cases},{(b,m) for b in ('61903-2RS1','61804-2RS1') for m in MODES})
        for b,ri,ro,da,L in (('61903-2RS1',9.5,18,19.15,15),('61804-2RS1',11,19,22.8,13)):
            by={c['mode']:c for c in cases if c['bearing']==b}
            original,full,local,setback=[by[m] for m in MODES]
            self.assertEqual(original['raw_min_gap_mm'],0.)
            self.assertFalse(original['passes_local_sensitivity'])
            self.assertEqual(len(original['cross_owner_contacts']),1)
            self.assertFalse(setback['axial_envelope_path_continuous'])
            self.assertFalse(setback['passes_local_sensitivity'])
            self.assertIsNone(setback['torsional_compliance_ratio'])
            for c in (full,local):
                self.assertEqual(c['physical_gates'],'OPEN')
                self.assertEqual(c['cross_owner_contacts'],[])
                self.assertEqual(c['positive_overlaps'],[])
                self.assertAlmostEqual(c['residual_min_gap_mm'],.5)
                self.assertTrue(c['passes_local_sensitivity'])
                self.assertTrue(c['axial_envelope_path_continuous'])
            relief=da/2+.75
            ratio=(ro**4-relief**4)/(ro**4-ri**4)
            self.assertAlmostEqual(full['polar_J_ratio'],ratio)
            self.assertAlmostEqual(local['polar_J_ratio'],ratio)
            self.assertAlmostEqual(full['area_ratio'],(ro**2-relief**2)/(ro**2-ri**2))
            dm=math.pi*(relief**2-ri**2)*2810e-9
            self.assertAlmostEqual(full['adapter_removed_stock_kg'],dm*L)
            self.assertAlmostEqual(local['adapter_removed_stock_kg'],dm*.75)
            self.assertAlmostEqual(full['torsional_compliance_ratio'],1/ratio)
            self.assertAlmostEqual(local['torsional_compliance_ratio'],(.75/ratio+L-.75)/L)
            self.assertGreater(full['torsional_compliance_ratio'],local['torsional_compliance_ratio'])
        self.assertEqual(manifest(self.r)['canonical_report_sha256'],digest(self.r))

    def test_exact_stations_and_limiting_pairs(self):
        for c in self.r['cases']:
            b=c['bearing'];mode=c['mode']
            r,R,da,Da,s,half,root,end={
                '61903-2RS1':(8.5,15,19.15,27.9,10,15,-22,15.5),
                '61804-2RS1':(10,16,22.8,29.9,12,17,-24,17.5)}[b]
            h=R+3;ri=r+1;relieved=da/2+.75
            expected={'shaft':('upper',6,r,root,end),'hub':('fore',R,h,-half,half),
                      'rim':('fore',31,34.5,-12.5,12.5),'web':('fore',h,31,-1.25,1.25),
                      'inner_spacer':('upper',r,da/2,-s+3.5,s-3.5),
                      'outer_spacer':('fore',Da/2,R,-s+3.5,s-3.5)}
            for side,lo,hi,a,z in (('negative',-s-3.5,-s+3.5,-s-5,-s-3.5),
                                    ('positive',s-3.5,s+3.5,s+3.5,s+5)):
                expected['bearing_'+side]=('bearing',r,R,lo,hi)
                expected['inner_collar_'+side]=('upper',r,da/2,a,z)
                expected['outer_lip_'+side]=('fore',Da/2,R,a,z)
            if mode=='local_counterbore':
                expected['adapter_relief']=('fore',relieved,h,half,half+.75)
                expected['adapter_body']=('fore',ri,h,half+.75,30)
                limiting={'adapter_relief','adapter_body'}
            else:
                expected['adapter']=('fore',relieved if mode=='through_bore' else ri,h,half+.75 if mode=='axial_setback' else half,30)
                limiting={'adapter'}
            self.assertEqual({a['name']:tuple(a[k] for k in ('owner','ri','ro','z0','z1')) for a in c['stations']},expected)
            pairs={frozenset((a,b)) for a,x in expected.items() for b,y in expected.items() if x[0]=='upper' and y[0]=='fore'}
            self.assertEqual({frozenset(x['pair']) for x in c['cross_owner_pairs']},pairs)
            self.assertEqual(len(c['cross_owner_pairs']),len(pairs))
            self.assertEqual({frozenset(x) for x in c['limiting_pairs']},
                             {frozenset((a,'inner_collar_positive')) for a in limiting})
            faces=c['hub_and_segment_interfaces']
            if mode=='axial_setback':
                self.assertEqual(faces[0]['axial_face_area_mm2'],0.)
            else:
                self.assertEqual(faces[0]['pair'],['hub','adapter_relief' if mode=='local_counterbore' else 'adapter'])
                self.assertAlmostEqual(faces[0]['axial_face_area_mm2'],math.pi*(h*h-R*R))
                if mode=='local_counterbore':
                    self.assertEqual(faces[1]['pair'],['adapter_relief','adapter_body'])
                    self.assertAlmostEqual(faces[1]['axial_face_area_mm2'],math.pi*(h*h-relieved*relieved))
            if c['passes_local_sensitivity']:self.assertAlmostEqual(c['residual_target_margin_mm'],0.)

    def test_boundary_sensitivity(self):
        for parent in abutment_report(ROOT/'results')['candidates']:
            for mode in ('through_bore','local_counterbore'):
                self.assertTrue(evaluate(parent,mode,relief=.75)['passes_local_sensitivity'])
                self.assertFalse(evaluate(parent,mode,relief=.749)['passes_local_sensitivity'])
                self.assertTrue(evaluate(parent,mode,relief=.751)['passes_local_sensitivity'])
                self.assertFalse(evaluate(parent,mode,radial_debit=.251)['passes_local_sensitivity'])
            self.assertFalse(evaluate(parent,'local_counterbore',axial_debit=.251)['passes_local_sensitivity'])
        a=Annulus('a','upper',1,2,0,1,1)
        b=Annulus('b','fore',2.75,4,1.75,3,1)
        for invalid in (-.1,float('nan'),float('inf')):
            with self.assertRaises(ValueError):gap(a,b,invalid,.25)

if __name__=='__main__':unittest.main()
