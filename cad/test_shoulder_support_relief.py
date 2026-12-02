import math
import unittest
from itertools import product
from envelope import ROOT,load_model
from shoulder_support_relief import dominates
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
        self.assertEqual(len(r['layouts']),128)
        eligible=[x for x in r['layouts'] if x['represented_screen_met']]
        self.assertEqual(r['passing_layout_count'],96)
        self.assertEqual(len(eligible),96)
        model=load_model(ROOT/'config/nominal.toml')
        for x in r['layouts']:
            sku,z,_,_=x['stock_key'];B=7 if sku=='61808-2RS1' else 12
            stock=by[tuple(x['stock_key'])]
            self.assertEqual(len(x['screens']),2)
            self.assertEqual({s['candidate_id'] for s in x['screens']},{'G-J1-530','G-J1-545'})
            for s in x['screens']:
                h=next(v for v in s['shaft_proxy_pairs'] if v['pair']==['J2_lower_bearing','primary2_output'])
                self.assertAlmostEqual(h['lower_mm'],-81.5-(z+B/2))
                drive=s['drive_pair_bounds'];shaft=[v for v in s['shaft_proxy_pairs'] if v['relation']=='SEPARATION_REQUIRED']
                box=[v for v in stock['attachment_box_screens'] if v['relation']=='SEPARATION_REQUIRED']
                self.assertEqual(s['drive_below_4mm'],[v['pair'] for v in drive if v['lower_bound_mm']<4.])
                self.assertEqual(s['shaft_below_4mm'],[v['pair'] for v in shaft if v['lower_mm']<4.])
                self.assertEqual(s['box_below_4mm'],[v['pair'] for v in box if v['lower_mm']<4.])
                gap=min([v['lower_bound_mm'] for v in drive]+[v['lower_mm'] for v in shaft+box])
                self.assertAlmostEqual(s['minimum_external_proxy_clearance_mm'],gap)
                self.assertEqual(s['represented_screen_met'],gap>=4. and
                    not any(v['positive_volume_overlap'] for v in stock['internal_pairs']) and
                    s['geometry']['small_teeth_in_mesh']>=model.belts.minimum_teeth_in_mesh and
                    s['geometry']['pitch_circle_gap_mm']>=1000*model.geometry.primary_pitch_circle_clearance_min)
                size=s['footprint']['xy_size_mm'];self.assertAlmostEqual(s['footprint']['xy_bounding_area_mm2'],size[0]*size[1])
            self.assertEqual(x['represented_screen_met'],all(s['represented_screen_met'] for s in x['screens']))
            self.assertEqual(x['represented_screen_met'],not(sku=='61908-2RS1' and z==-90.))
            high=[d for d in stock['demands'] if d['primary_reaction_reference_N']==1500.]
            j1=min(d['J1']['minimum_C0_radial_reference_ratio'] for d in high)
            j2=min(d['J2_reference_ratio'] for d in high)
            mass=stock['summary']['rotating_stock_kg']+stock['summary']['bearing_catalogue_kg']+stock['summary']['fixed_local_seats_kg']
            tail=[max(d['J1_terminal_deflection_mm'] for d in high),max(d['J1_primary_deflection_mm'] for d in high),
                  max(d['J1']['full_length_pure_torsion_rotation_rad'] for d in high),max(d['J2_full_torque_twist_rad'] for d in high),
                  max(s['footprint']['xy_bounding_area_mm2'] for s in x['screens'])]
            gap=min(s['minimum_external_proxy_clearance_mm'] for s in x['screens'])
            self.assertAlmostEqual(x['minimum_external_proxy_clearance_mm'],gap)
            self.assertEqual(x['minimize_metrics'],[mass,-min(j1,j2),*tail])
            self.assertEqual(x['expanded_minimize_metrics'],[mass,-j1,-j2,*tail,-gap])
            self.assertEqual([v['debit_mm'] for v in x['clearance_debit_sensitivity']],[0.,.02,.1,.5])
            for v in x['clearance_debit_sensitivity']:
                self.assertAlmostEqual(v['remaining_proxy_lower_mm'],gap-v['debit_mm'])
                self.assertEqual(v['represented_screen_met'],x['represented_screen_met'] and gap-v['debit_mm']>=4.)
            if x['represented_screen_met']:
                q=x['expanded_minimize_metrics']
                count=sum(all(a<=b for a,b in zip(y['expanded_minimize_metrics'],q)) and any(a<b for a,b in zip(y['expanded_minimize_metrics'],q)) for y in eligible)
                self.assertEqual(x['expanded_dominator_count'],count)
                self.assertEqual(x['expanded_partial_front'],count==0)
            else:
                self.assertIsNone(x['expanded_dominator_count'])
                self.assertFalse(x['expanded_partial_front'])
            if x['represented_screen_met']:
                q=x['minimize_metrics'];count=sum(all(a<=b for a,b in zip(y['minimize_metrics'],q)) and any(a<b for a,b in zip(y['minimize_metrics'],q)) for y in eligible)
                self.assertEqual(x['dominator_count'],count)
                self.assertEqual(x['represented_partial_front'],count==0)
            else:self.assertIsNone(x['dominator_count']);self.assertFalse(x['represented_partial_front'])
            self.assertIsNone(x['actual_full_BOM_JPY'])
        self.assertEqual(r['partial_front_count'],8)
        self.assertEqual({(tuple(x['stock_key']),x['belt_length_mm'],x['motor_azimuth_deg']) for x in r['layouts'] if x['represented_partial_front']},
            {((sku,z,ri,b),545,-90.) for (sku,z),ri,b in product((('61808-2RS1',-90.),('61908-2RS1',-92.)),(6.,7.),(15.,17.))})
        self.assertEqual(r['expanded_partial_front_count'],12)
        self.assertEqual({(tuple(x['stock_key']),x['belt_length_mm'],x['motor_azimuth_deg']) for x in r['layouts'] if x['expanded_partial_front']},
            {((sku,z,ri,b),545,-90.) for (sku,z),ri,b in product((('61808-2RS1',-90.),('61908-2RS1',-92.),('61908-2RS1',-94.)),(6.,7.),(15.,17.))})
        self.assertEqual([v['debit_mm'] for v in r['clearance_debit_population']],[0.,.02,.1,.5])
        counts=[v['passing_layout_count'] for v in r['clearance_debit_population']]
        self.assertEqual(counts,[sum(x['clearance_debit_sensitivity'][i]['represented_screen_met'] for x in r['layouts']) for i in range(4)])
        self.assertEqual(counts,[96,0,0,0])
        self.assertEqual(counts,sorted(counts,reverse=True))
        sensitivity=r['j1_reaction_sensitivity']
        rows=sensitivity['rows'];offsets=(24.,26.,28.,30.,32.)
        self.assertEqual(len(rows),200)
        self.assertEqual([sum(x['J1_C0_reference_ratio']>t for x in rows) for t in (1,2,3)],[200,192,120])
        self.assertEqual({(x['offset_mm'],x['architecture'],x['case_id'],x['primary_reference_N']) for x in rows},
            {(o,*p,P) for o in offsets for p in parents for P in (300.,600.,900.,1200.,1500.)})
        for x in rows:
            p=parents[x['architecture'],x['case_id']]
            F=max(v['planar_moving_mass_force_triangle_N'] for v in p['normal_root_loads']+[v['root_load'] for v in p['stops']])
            P=x['primary_reference_N'];lo=-125.-x['offset_mm'];span=12.-lo
            self.assertEqual(x['lower_z_mm'],lo);self.assertEqual(x['terminal_force_reference_N'],F)
            a=(137*P+13*F)/span
            b=P*(1-137/span)+F*(1+13/span)
            self.assertAlmostEqual(x['lower_reaction_triangle_N'],a)
            self.assertAlmostEqual(x['nested_transfer_triangle_N'],b)
            self.assertAlmostEqual(x['J1_C0_reference_ratio'],2550/max(a,b))
            self.assertIsNone(x['actual_geometry_met']);self.assertFalse(x['actual_qualified'])
        self.assertEqual([s['offset_mm'] for s in sensitivity['summaries']],list(offsets))
        for s,ratio,transfer in zip(sensitivity['summaries'],(1.985014916,2.009673487,2.034332057,2.058990627,2.083649198),(333.725638,349.286005,364.469151,379.288629,393.757350)):
            self.assertAlmostEqual(s['min_J1_C0_reference_ratio'],ratio,places=7)
            self.assertAlmostEqual(s['max_nested_transfer_triangle_N'],transfer,places=5)
            high=[x for x in rows if x['offset_mm']==s['offset_mm'] and x['primary_reference_N']==1500.]
            self.assertEqual(s['min_J1_C0_reference_ratio'],min(x['J1_C0_reference_ratio'] for x in high))
            self.assertEqual(s['max_nested_transfer_triangle_N'],max(x['nested_transfer_triangle_N'] for x in high))
        self.assertIsNone(sensitivity['actual_operating_limit_N'])
        self.assertEqual(r['physical_gates'],'OPEN');self.assertFalse(r['hardware_motion_authorized'])

    def test_invalid_objectives(self):
        for a,b in (([],[]),([1],[1,2]),([float('nan')],[1]),([1],[float('inf')]),([True],[1]),(['1'],[1])):
            with self.subTest(a=a,b=b),self.assertRaises(ValueError):dominates(a,b)
        self.assertFalse(dominates([1,2],[1,2]))
        self.assertFalse(dominates([1,3],[2,2]))
        self.assertTrue(dominates([1,2],[2,2]))

if __name__=='__main__':unittest.main()
