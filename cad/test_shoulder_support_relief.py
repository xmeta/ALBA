import math
import unittest
from itertools import product
from envelope import ROOT
from transmission_evidence_ledger import read_json

class ReliefTests(unittest.TestCase):
    def test_report(self):
        r=read_json(ROOT/'results/cad_shoulder_support_relief.json')
        self.assertEqual((r['stock_count'],r['demand_count'],r['layout_count'],r['geometry_screen_count']),(16,640,128,256))
        self.assertEqual(r['actual_qualified_ids'],[])
        keys={(sku,z,ri,b) for (sku,z),ri,b in product((('61808-2RS1',-90.),('61908-2RS1',-90.),('61908-2RS1',-92.),('61908-2RS1',-94.)),(6.,7.),(15.,17.))}
        by={tuple(x['stock_key']):x for x in r['stock_cases']}
        self.assertEqual(set(by),keys);self.assertEqual(len(r['stock_cases']),16)
        root=read_json(ROOT/'results/cad_shoulder_root_lightweight.json')
        parents={(p['architecture'],p['case_id']):p for p in root['cases'] if p['variant']=='combined'}
        for k,c in by.items():
            sku,z,ri,b=k;B=7 if sku=='61808-2RS1' else 12;start=-96.5 if z==-90. else z-B/2-1
            self.assertEqual(c['sleeve_lower_z_mm'],start)
            self.assertEqual(c['J2_support_z_mm'],[z,-36.75])
            self.assertFalse(any(x['positive_volume_overlap'] for x in c['internal_pairs']))
            a=next(x for x in c['conservative_annular_envelopes'] if x['name']=='J2_lower_bearing')
            self.assertEqual((a['z0'],a['z1']),(z-B/2,z+B/2))
            mass=math.pi*((400-b*b)*(4-start)+175*15)*2810e-9
            shaft=math.pi*(8.5**2-ri**2)*177.5*7850e-9
            self.assertAlmostEqual(c['summary']['rotating_stock_kg'],mass+shaft)
            self.assertEqual(len(c['demands']),40)
            self.assertEqual({(x['architecture'],x['case_id'],x['primary_reaction_reference_N']) for x in c['demands']},{(*p,P) for p in parents for P in (300.,600.,900.,1200.,1500.)})
            for d in c['demands']:
                p=parents[d['architecture'],d['case_id']]
                F=max(x['planar_moving_mass_force_triangle_N'] for x in p['normal_root_loads']+[v['root_load'] for v in p['stops']]);P=d['primary_reaction_reference_N']
                T=(24*P+174*F)/161
                self.assertAlmostEqual(d['nested_transfer_triangle_N'],T)
                reactions=[sum(abs(other-x)*f/(-36.75-z) for x,f in ((-65.,P),(0.,800.),(12.,T))) for other in (-36.75,z)]
                for x,y in zip(d['J2_radial_reactions_N'],reactions):self.assertAlmostEqual(x,y)
                self.assertAlmostEqual(d['J2_reference_ratio'],(3650 if sku=='61808-2RS1' else 10000)/max(reactions))
        self.assertEqual({(tuple(x['stock_key']),x['belt_length_mm'],x['motor_azimuth_deg']) for x in r['layouts']},{(k,L,a) for k in keys for L in (545,550) for a in (-90.,-30.,30.,90.)})
        eligible=[x for x in r['layouts'] if x['represented_screen_met']]
        self.assertEqual(r['passing_layout_count'],len(eligible))
        for x in r['layouts']:
            sku,z,_,_=x['stock_key'];B=7 if sku=='61808-2RS1' else 12
            self.assertEqual(len(x['screens']),2)
            for s in x['screens']:
                h=next(v for v in s['shaft_proxy_pairs'] if v['pair']==['J2_lower_bearing','primary2_output'])
                self.assertAlmostEqual(h['lower_mm'],-81.5-(z+B/2))
                self.assertEqual(s['represented_screen_met'],not(s['drive_below_4mm'] or s['shaft_below_4mm'] or s['box_below_4mm']))
                size=s['footprint']['xy_size_mm'];self.assertAlmostEqual(s['footprint']['xy_bounding_area_mm2'],size[0]*size[1])
            self.assertEqual(x['represented_screen_met'],all(s['represented_screen_met'] for s in x['screens']))
            if sku=='61908-2RS1' and z==-90.:self.assertFalse(x['represented_screen_met'])
            if x['represented_screen_met']:
                q=x['minimize_metrics'];count=sum(all(a<=b for a,b in zip(y['minimize_metrics'],q)) and any(a<b for a,b in zip(y['minimize_metrics'],q)) for y in eligible)
                self.assertEqual(x['dominator_count'],count)
                self.assertEqual(x['represented_partial_front'],count==0)
            else:self.assertIsNone(x['dominator_count']);self.assertFalse(x['represented_partial_front'])
            self.assertIsNone(x['actual_full_BOM_JPY'])
        self.assertEqual(r['partial_front_count'],sum(x['represented_partial_front'] for x in r['layouts']))

if __name__=='__main__':unittest.main()
