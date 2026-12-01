import math
from itertools import combinations
import unittest
from elbow_web_relocation import ROOT,report,manifest,reachable
from evidence_contract import digest

class WebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.r=report(ROOT/'results')

    def test_graph(self):
        self.assertEqual(reachable([('a','b'),('c','b'),('d','e')],'a'),{'a','b','c'})

    def test_population_and_independent_geometry(self):
        cases=self.r['cases']
        self.assertEqual(len(cases),24)
        self.assertEqual(len({x['case_id'] for x in cases}),24)
        self.assertEqual({(x['bearing'],x['adapter_mode'],x['design_key']['mode'],x['design_key']['side_gap_mm']) for x in cases},
            {(b,a,m,g) for b in ('61903-2RS1','61804-2RS1') for a in ('through_bore','local_counterbore') for m in ('centered','positive','negative') for g in (0.,.75)})
        p=110/math.pi
        for c in cases:
            mode=c['design_key']['mode'];g=c['design_key']['side_gap_mm'];s={x['name']:x for x in c['stations']}
            self.assertEqual(c['physical_gates'],'OPEN')
            self.assertEqual(len(c['external_checks']),88)
            self.assertEqual(len({tuple(x['pair']) for x in c['external_checks']}),88)
            self.assertEqual(len(c['solid_interfaces']),len(s)*(len(s)-1)//2)
            self.assertEqual(len(c['wrap_vs_solids']),len(s))
            self.assertEqual((s['rim']['z0'],s['rim']['z1']),(-12.5-g,12.5+g))
            self.assertEqual((s['web']['z0'],s['web']['z1']),{'centered':(-1.25,1.25),'positive':(16.,18.5),'negative':(-18.5,-16.)}[mode])
            d=p-3.6-31
            expected=d if mode=='centered' else math.hypot(d,3.5)
            for x in c['web_span_gaps']:self.assertAlmostEqual(x['distance_mm'],expected)
            self.assertAlmostEqual(c['web_wrap_gap_mm'],expected)
            for x in c['belt_side_gaps']:
                self.assertEqual(x['axial_gap_mm'],g)
                self.assertEqual(x['residual_mm'],g-.25)
                self.assertEqual(x['ideal_distance_mm'],g)
            expected_mass=math.pi*((34.5**2-31**2)*2*g+((p+3.6)**2-31**2)*8)*2810e-9
            self.assertAlmostEqual(c['added_rim_and_flange_stock_kg'],expected_mass,places=12)
            self.assertEqual(c['local_filters']['side_gap'],g==.75)
            self.assertEqual(c['local_filters']['web_span_gap'],mode!='centered')
            self.assertEqual(c['local_filters']['web_wrap_gap'],mode!='centered')
            # Centered web directly joins hub/rim; relocated positive web
            # connects to the positive adapter and, only with shifted
            # flange, to rim through that flange (at g=0 also .5 mm contact).
            self.assertEqual(c['local_filters']['path_to_web'],mode!='negative' or c['bearing']=='61804-2RS1')
            self.assertEqual(c['local_filters']['path_to_rim'],c['local_filters']['path_to_web'])
            self.assertEqual(c['positive_overlap_pairs'],[])
            self.assertEqual(c['cross_owner_contact_pairs'],[])
            self.assertEqual(c['passes_local_sensitivity'],mode!='centered' and g==.75 and (mode=='positive' or c['bearing']=='61804-2RS1'))
        self.assertEqual(sum(c['passes_local_sensitivity'] for c in cases),6)
        self.assertEqual(manifest(self.r)['canonical_report_sha256'],digest(self.r))

    def test_exact_stations_edges_and_entry(self):
        p=110/math.pi
        external={f'primary{i}_{s}' for i in (1,2) for s in ('input','output','span-1','span1')}|{'motor1','motor2','remote_shoulder_flange','remote_elbow_flange','remote_span-1','remote_span1','upper-1','upper1','fore-1','fore1','upper_bridge','fore_bridge','upper_post_-1','upper_post_1'}
        for c in self.r['cases']:
            b=c['bearing'];mode=c['design_key']['mode'];g=c['design_key']['side_gap_mm'];local=c['adapter_mode']=='local_counterbore'
            r,R,da,Da,s,hf,root,end={
                '61903-2RS1':(8.5,15,19.15,27.9,10,15,-22,15.5),
                '61804-2RS1':(10,16,22.8,29.9,12,17,-24,17.5)}[b]
            h=R+3;relief=da/2+.75
            wz={'centered':(-1.25,1.25),'positive':(16.,18.5),'negative':(-18.5,-16.)}[mode]
            expected={'shaft':('upper',6,r,root,end),'hub':('fore',R,h,-hf,hf),
                'rim':('fore',31,34.5,-12.5-g,12.5+g),'web':('fore',h,31,*wz),
                'inner_spacer':('upper',r,da/2,-s+3.5,s-3.5),
                'outer_spacer':('fore',Da/2,R,-s+3.5,s-3.5),
                'flange_negative':('fore',31,p+3.6,-16.5-g,-12.5-g),
                'flange_positive':('fore',31,p+3.6,12.5+g,16.5+g)}
            for side,lo,hi,a,z in (('negative',-s-3.5,-s+3.5,-s-5,-s-3.5),('positive',s-3.5,s+3.5,s+3.5,s+5)):
                expected['bearing_'+side]=('bearing',r,R,lo,hi)
                expected['inner_collar_'+side]=('upper',r,da/2,a,z)
                expected['outer_lip_'+side]=('fore',Da/2,R,a,z)
            if local:
                expected['adapter_relief']=('fore',relief,h,hf,hf+.75)
                expected['adapter_body']=('fore',r+1,h,hf+.75,30)
            else:expected['adapter']=('fore',relief,h,hf,30)
            self.assertEqual({a['name']:tuple(a[k] for k in ('owner','ri','ro','z0','z1')) for a in c['stations']},expected)
            self.assertEqual({frozenset(x['pair']) for x in c['solid_interfaces']},{frozenset(x) for x in combinations(expected,2)})
            self.assertEqual({x['station'] for x in c['wrap_vs_solids']},set(expected))
            self.assertEqual({tuple(x['pair']) for x in c['external_checks']},{(a,b) for a in ('web','rim','flange_negative','flange_positive') for b in external})
            first='adapter_relief' if local else 'adapter'
            last='adapter_body' if local else 'adapter'
            edges={frozenset(('hub',first)),frozenset(('rim','flange_negative')),frozenset(('rim','flange_positive'))}
            if local:edges.add(frozenset((first,last)))
            if mode=='centered':
                edges|={frozenset(('hub','web')),frozenset(('rim','web'))}
            else:
                edges.add(frozenset(('web','flange_'+mode)))
                if mode=='positive':
                    edges.add(frozenset(('web',last)))
                    if b=='61804-2RS1':
                        edges.add(frozenset(('web','hub')))
                        if local:edges.add(frozenset(('web',first)))
                elif b=='61804-2RS1':edges.add(frozenset(('web','hub')))
            self.assertEqual({frozenset(x) for x in c['structural_edges']},edges)
            by={frozenset(x['pair']):x for x in c['solid_interfaces']}
            for side in ('negative','positive'):
                x=by[frozenset(('rim','flange_'+side))]
                self.assertAlmostEqual(x['axial_face_area_mm2'],math.pi*(34.5**2-31**2))
            if mode!='centered':
                x=by[frozenset(('web','flange_'+mode))]
                self.assertEqual(x['status'],'RADIAL_SURFACE_CONTACT')
                self.assertAlmostEqual(2*math.pi*31*x['axial_interval_overlap_mm'],2*math.pi*31*(.5+g))
            self.assertEqual({tuple(x['pair']) for x in c['belt_entry_interfaces']},{(a,b) for a in ('flange_negative','flange_positive') for b in ('remote_span-1','remote_span1')})
            for x in c['belt_entry_interfaces']:
                self.assertEqual(x['status'],'BELT_ENTRY_INTERFACE_OPEN')
                self.assertEqual(x['distance_mm'],g)
                self.assertEqual(x['external_target_margin_mm'],g-3.)
                self.assertEqual(x['hypothetical_side_target_margin_mm'],g-.75)
            for x in c['belt_side_gaps']:self.assertEqual(x['target_margin_mm'],g-.75)
            self.assertFalse(c['local_pass_includes_external_clearance'])
            self.assertTrue(all('bearing' not in a and 'wrap' not in a for e in edges for a in e))

if __name__=='__main__':unittest.main()
