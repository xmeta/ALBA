import math
import unittest
from elbow_external import ROOT,report,manifest,pair_screen,disk
from envelope import load_model,clearance
from refine_layout import CANDIDATES,candidate_parts
from integrated_elbow import box_proxy
from elbow_adapter_relief import report as relief_report
from evidence_contract import digest,_read
from dataclasses import replace

class ExternalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=report(ROOT/'results')
    def test_pair_population(self):
        external={f'primary{i}_{s}' for i in (1,2) for s in ('input','output','span-1','span1')}
        external|={'motor1','motor2','remote_shoulder_flange','remote_elbow_flange','remote_span-1','remote_span1',
                   'upper-1','upper1','fore-1','fore1','upper_bridge','fore_bridge','upper_post_-1','upper_post_1'}
        common={'shaft','hub','rim','web','inner_spacer','outer_spacer'}
        common|={f'{a}_{b}' for a in ('bearing','inner_collar','outer_lip') for b in ('negative','positive')}
        self.assertEqual(len(external),22)
        self.assertEqual(len(self.r['cases']),4)
        for c in self.r['cases']:
            names=common|({'adapter'} if c['mode']=='through_bore' else {'adapter_relief','adapter_body'})
            self.assertEqual(set(c['station_names']),names)
            self.assertEqual(set(c['external_names']),external)
            self.assertEqual({tuple(x['pair']) for x in c['pairs']},{(a,b) for a in names for b in external})
            self.assertEqual(c['pair_count'],len(names)*22)
            self.assertEqual(len(c['pairs']),c['pair_count'])
            self.assertEqual(c['physical_gates'],'OPEN')
            self.assertEqual(c['unresolved_count'],len(c['unresolved_pairs']))
            expected={(a,'remote_elbow_flange') for a in names}
            expected|={(a,b) for a in ('rim','web') for b in ('remote_span-1','remote_span1')}
            expected|={('shaft','upper_bridge'),('adapter' if c['mode']=='through_bore' else 'adapter_body','fore_bridge')}
            self.assertEqual(set(map(tuple,c['unresolved_pairs'])),expected)
            self.assertEqual(c['unresolved_count'],19 if c['mode']=='through_bore' else 20)
            fixed={x for x in external if x.startswith(('primary','motor'))}
            for p in c['pairs']:
                q=p['pair'][1]
                self.assertEqual(p['scope'],'COARSE_ELBOW_DRIVE_ENVELOPE' if q=='remote_elbow_flange' else 'EXTERNAL_PROXY')
                self.assertEqual(p['method'],'invariant_axial_only' if q in fixed else 'rotation_invariant_disk_capsule')
                self.assertEqual(p['lower_semantics'],'nonnegative_distance_lower_bound' if q in fixed else 'signed_enclosing_proxy_gap')
            self.assertEqual({tuple(x['pair']) for x in c['pairs'] if x['status']=='NOT_ESTABLISHED'},set(map(tuple,c['unresolved_pairs'])))
        self.assertEqual(manifest(self.r)['canonical_report_sha256'],digest(self.r))

    def test_off_grid_lower_bounds(self):
        m=load_model(ROOT/'config/nominal.toml');E=m.arm.L1*1000
        parent=relief_report(ROOT/'results')
        seeds={x['concept_id']:x for x in _read(ROOT/'results/cad_integrated_elbow.json')['candidates']}
        for c in self.r['cases']:
            p=next(x for x in parent['cases'] if x['relief_id']==c['relief_id'])
            seed=seeds[p['design_key']['parent_concept_id']]
            for q1,q2 in ((-113.1,-150),(39.2,-83.7),(86.5,73.1),(120,150)):
                angle=math.radians(q1)
                def rot(pt):return (pt[0]*math.cos(angle)-pt[1]*math.sin(angle),pt[0]*math.sin(angle)+pt[1]*math.cos(angle))
                parts=candidate_parts(m,q1,q2,CANDIDATES['reduced_chord_and_offset'])
                for box in seed['attachment_boxes']:
                    x=box_proxy(box,E,q2);parts.append(replace(x,a=rot(x.a),b=rot(x.b)))
                by={x.name:x for x in parts}
                for a in p['stations']:
                    x=disk(a,E);x=replace(x,a=rot(x.a),b=rot(x.b))
                    for row in c['pairs']:
                        if row['pair'][0]!=a['name']:continue
                        actual=clearance(x,by[row['pair'][1]])
                        if row['method']=='invariant_axial_only':actual=max(0.,actual)
                        self.assertGreaterEqual(actual+1e-8,row['lower_mm'],row['pair'])
                        if row['method']=='rotation_invariant_disk_capsule':self.assertAlmostEqual(actual,row['lower_mm'],places=8)

    def test_unknown_motion_group(self):
        from envelope import Part
        a=Part('a','annular_upper',(0.,0.),(0.,0.),1.,0.,1.)
        q=Part('q','new_axis',(4.,0.),(4.,0.),1.,0.,1.)
        with self.assertRaises(ValueError):pair_screen(a,q)

if __name__=='__main__':unittest.main()
