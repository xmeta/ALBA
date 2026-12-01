import math
import unittest
from elbow_drive_interfaces import ROOT,report,manifest,distance,box_interval,span_interval
from envelope import Part
from evidence_contract import digest

class DriveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.r=report(ROOT/'results')

    def test_radial_interval_oracles(self):
        a=dict(ri=2.,ro=4.,z0=0.,z1=2.)
        b=dict(ri=5.,ro=6.,z0=4.,z1=6.)
        self.assertAlmostEqual(distance(a,b)['distance_mm'],math.sqrt(5))
        self.assertEqual(distance(a,b),distance(b,a))
        self.assertEqual(distance(a,dict(ri=3.,ro=5.,z0=1.,z1=3.))['distance_mm'],0.)
        self.assertEqual(distance(a,dict(ri=0.,ro=1.,z0=0.,z1=2.))['distance_mm'],1.)
        box=dict(owner='upper',box_mm=[236.,244.,-3.,5.,1.,2.])
        x=box_interval(box,240.)
        self.assertEqual(x['ri'],0.);self.assertAlmostEqual(x['ro'],math.sqrt(41))
        p=Part('p','remote_span',(0.,35.),(240.,35.),3.,0.,12.5)
        x=span_interval(p,240.)
        self.assertEqual(x['ri'],32.);self.assertAlmostEqual(x['ro'],math.hypot(240,35)+3)
        self.assertEqual((x['z0'],x['z1']),(-12.5,12.5))

    def test_refinement_coverage_and_independent_distances(self):
        self.assertEqual(len(self.r['cases']),4)
        self.assertEqual(sum(c['original_unresolved_count'] for c in self.r['cases']),78)
        for c in self.r['cases']:
            rows=c['refinements'];n=13 if c['mode']=='through_bore' else 14
            self.assertEqual(len(rows),n+6)
            self.assertEqual(len({tuple(x['prior_pair']) for x in rows}),n+6)
            self.assertEqual(sum(len(x['comparisons']) for x in rows),3*n+6)
            self.assertEqual(len(c['new_vs_external']),63)
            self.assertEqual(len({tuple(x['pair']) for x in c['new_vs_external']}),63)
            self.assertEqual(c['physical_gates'],'OPEN')
            by={tuple(x['prior_pair']):x for x in rows}
            pitch=110/math.pi
            for side in ('remote_span-1','remote_span1'):
                web=by[('web',side)]['comparisons'][0]
                self.assertAlmostEqual(web['distance_mm'],pitch-3.6-31)
                self.assertEqual(web['status'],'IDEAL_GAP_BELOW_3MM_OPEN')
                rim=by[('rim',side)]['comparisons'][0]
                self.assertEqual(rim['distance_mm'],0.)
                self.assertEqual(rim['status'],'DRIVE_INTERFACE_OPEN')
            for a,b in (('shaft','upper_bridge'),('adapter' if n==13 else 'adapter_body','fore_bridge')):
                p=by[(a,b)]['comparisons'][0]
                self.assertEqual(p['distance_mm'],0.)
                self.assertEqual(p['status'],'STRUCTURAL_INTERFACE_OPEN')
            for x in rows:
                if x['prior_pair'][1]=='remote_elbow_flange':
                    self.assertEqual(x['coverage'],'REPLACEMENT_HYPOTHESIS_NOT_EQUIVALENT')
                    self.assertEqual({q['target'] for q in x['comparisons']},{'wrap_band','flange_negative','flange_positive'})
        self.assertEqual(manifest(self.r)['canonical_report_sha256'],digest(self.r))

    def test_exact_coverage_and_internal(self):
        pitch=110/math.pi
        drive={'wrap_band':('belt',pitch-3.6,pitch+3.6,-12.5,12.5),
               'flange_negative':('fore',31.,pitch+3.6,-16.5,-12.5),
               'flange_positive':('fore',31.,pitch+3.6,12.5,16.5)}
        fixed={f'primary{i}_{s}' for i in (1,2) for s in ('input','output','span-1','span1')}|{'motor1','motor2'}
        boxes={'upper_bridge','fore_bridge','upper_post_-1','upper_post_1'}
        moving={'remote_shoulder_flange','remote_span-1','remote_span1','upper-1','upper1','fore-1','fore1'}
        for c in self.r['cases']:
            self.assertEqual({a['name']:tuple(a[k] for k in ('owner','ri','ro','z0','z1')) for a in c['new_drive_hypotheses']},drive)
            self.assertEqual({tuple(x['pair']) for x in c['new_vs_external']},{(a,b) for a in drive for b in fixed|boxes|moving})
            for x in c['new_vs_external']:
                a,b=x['pair'];method='axial_only' if b in fixed else 'rectangular_interval' if b in boxes else 'radial_interval'
                self.assertEqual(x['method'],method)
                relation='possible_drive_engagement' if a=='wrap_band' and b.startswith('remote_span') else 'separation_required'
                self.assertEqual(x['relation'],relation)
                if b in fixed:
                    self.assertEqual(x['distance_semantics'],'nonnegative_axial_lower_bound')
                    self.assertNotIn('distance_mm',x);d=x['distance_lower_mm']
                else:
                    self.assertEqual(x['distance_semantics'],'ideal_nonnegative_distance')
                    self.assertNotIn('distance_lower_mm',x);d=x['distance_mm']
                self.assertEqual(x['status'],'DRIVE_INTERFACE_OPEN' if relation=='possible_drive_engagement' else
                    'IDEAL_GAP_AT_LEAST_3MM' if d>=3 else 'IDEAL_GAP_BELOW_3MM_OPEN')
            names={'shaft','hub','rim','web','inner_spacer','outer_spacer'}|{f'{a}_{b}' for a in ('bearing','inner_collar','outer_lip') for b in ('negative','positive')}
            names|={'adapter'} if c['mode']=='through_bore' else {'adapter_relief','adapter_body'}
            expected={(a,'remote_elbow_flange') for a in names}|{(a,b) for a in ('rim','web') for b in ('remote_span-1','remote_span1')}|{('shaft','upper_bridge'),('adapter' if c['mode']=='through_bore' else 'adapter_body','fore_bridge')}
            self.assertEqual({tuple(x['prior_pair']) for x in c['refinements']},expected)
            for row in c['refinements']:
                a,b=row['prior_pair']
                targets=set(drive) if b=='remote_elbow_flange' else {b}
                self.assertEqual({q['target'] for q in row['comparisons']},targets)
                for q in row['comparisons']:
                    t=q['target']
                    relation=('possible_drive_engagement' if a=='rim' and (t=='wrap_band' or t.startswith('remote_span')) else
                              'possible_structural_join' if (a=='rim' and t.startswith('flange_')) or b in boxes else 'separation_required')
                    self.assertEqual(q['relation'],relation)
                    self.assertEqual(q['status'],{'possible_drive_engagement':'DRIVE_INTERFACE_OPEN','possible_structural_join':'STRUCTURAL_INTERFACE_OPEN'}.get(relation,'IDEAL_GAP_AT_LEAST_3MM' if q['distance_mm']>=3 else 'IDEAL_GAP_BELOW_3MM_OPEN'))
            internal={tuple(x['pair']):x for x in c['new_internal_pairs']}
            self.assertEqual(set(internal),{('wrap_band','flange_negative'),('wrap_band','flange_positive'),('flange_negative','flange_positive')})
            for side in ('negative','positive'):
                x=internal[('wrap_band','flange_'+side)]
                self.assertEqual(x['status'],'BELT_SIDE_GUIDE_OPEN')
                self.assertEqual(x['contact_status'],'AXIAL_FACE_CONTACT')
                self.assertEqual(x['distance_mm'],0.)
                self.assertAlmostEqual(x['axial_face_area_mm2'],1584.)
                self.assertEqual(x['intersection_volume_mm3'],0.)
                # Geometric classification retained separately from interface disposition.
                self.assertGreater(x['axial_face_area_mm2'],0.)
            self.assertEqual(internal[('flange_negative','flange_positive')]['distance_mm'],25.)

if __name__=='__main__':unittest.main()
