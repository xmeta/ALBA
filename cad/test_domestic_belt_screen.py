import copy
from collections import Counter
import json
import math
import tempfile
import unittest
from pathlib import Path
from domestic_belt_screen import ROOT,report,geometry,listing_status,digest,check_observation_baseline,BASELINE_SHA256

class DomesticTests(unittest.TestCase):
    def test_population_and_geometry(self):
        r=report()
        expected={'S5M':(525,530,545,550),'G':(525,530,545,550),'EX':(525,550)}
        self.assertEqual({x['candidate_id'] for x in r['candidates']},{f'{f}-J1-{L}' for f,ls in expected.items() for L in ls})
        self.assertEqual(len(r['candidates']),10)
        self.assertEqual(len(r['source_observations']),4)
        self.assertEqual(r['reviewed_observation_baseline_sha256'],BASELINE_SHA256)
        for obs in r['source_observations']:
            self.assertIsNone(obs['original_bytes_sha256'])
            self.assertEqual(obs['normalized_observation_sha256'],digest(obs['extracted_observation']))
            self.assertTrue(obs['locator'])
            self.assertIsNone(obs['retrieved_at'])
            self.assertEqual(obs['evidence_record_sha256'],digest({k:v for k,v in obs.items() if k not in ('evidence_record_sha256','normalized_observation_sha256')}))
        self.assertEqual(len({c['quote_request']['request_id'] for c in r['candidates']}),10)
        self.assertEqual(len({v for c in r['candidates'] for line in c['quote_request']['lines'] for v in line['lot_line_ids'].values()}),180)
        nc=r['nominal_consistency']
        for k in ('remote_length_derived_center_mm','configured_remote_center_mm','arm_L1_mm'):self.assertAlmostEqual(nc[k],240.)
        self.assertEqual(nc['primary_ratios'],{'j1':{'teeth_ratio':3.,'configured_ratio':3.},'j2_primary':{'teeth_ratio':2.5,'configured_ratio':2.5}})
        self.assertAlmostEqual(r['nominal_geometry']['j1']['center_mm'],106.61844359814907)
        known={525:100.98677844833895,530:103.81286909732918,545:112.17613188624557,550:114.93159327812924}
        for c in r['candidates']:
            self.assertFalse(c['supplier_approved']);self.assertEqual(c['physical_gates'],'OPEN')
            self.assertTrue(all(v is None for v in c['unknowns'].values()))
            quote=c['quote_request'];lines=quote['lines']
            self.assertFalse(quote['actual_quote_received'])
            self.assertEqual(quote['observation_baseline_sha256'],BASELINE_SHA256)
            identity={k:quote[k] for k in ('candidate_id','family','config_sha256','nominal_file_sha256','observation_baseline_sha256','request_schema')}
            identity['arm_counts']=[1,10];identity['lines']=[{k:v for k,v in line.items() if k!='lot_line_ids'} for line in lines]
            self.assertEqual(quote['request_id'],digest(identity))
            self.assertEqual(len(lines),9)
            self.assertEqual(len({x['line_id'] for x in lines}),9)
            self.assertEqual(Counter(x['pulley_teeth'] for x in lines if x['part_kind']=='pulley'),{30:2,44:2,75:1,90:1})
            self.assertEqual(Counter(x['stage'] for x in lines),{'j1':3,'j2_primary':3,'j2_remote':3})
            for line in lines:
                self.assertEqual(line['quantities_by_arm_count'],{'1':1,'10':10})
                self.assertIsNone(line['actual_sku']);self.assertIsNone(line['unit_price_jpy']);self.assertIsNone(line['actual_drawing'])
                if line['part_kind']=='belt':self.assertEqual(line['length_mm'],c['stages'][line['stage']]['length_mm'])
            for n,lot in zip((1,10),quote['lot_conditions']):
                self.assertEqual((lot['arm_count'],lot['belt_count'],lot['pulley_count']),(n,3*n,6*n))
                self.assertIsNone(lot['total_jpy']);self.assertIsNone(lot['tooling_jpy'])
            for key,g in c['stages'].items():
                z1,z2=g['pulley_teeth'];R1=5*z1/(2*math.pi);R2=5*z2/(2*math.pi);C=g['center_mm']
                alpha=math.asin((R2-R1)/C)
                L=2*C*math.cos(alpha)+(math.pi-2*alpha)*R1+(math.pi+2*alpha)*R2
                self.assertAlmostEqual(L,g['length_mm'],places=9)
                self.assertAlmostEqual(g['small_wrap_deg'],180-2*math.degrees(alpha))
                self.assertAlmostEqual(g['ideal_small_teeth_in_wrap'],z1*g['small_wrap_deg']/360)
                self.assertAlmostEqual(g['pitch_circle_gap_mm'],C-R1-R2)
                self.assertIsNone(g['actual_clearance']);self.assertIsNone(g['actual_mesh_capacity'])
                self.assertIsNone(g['actual_pulley_geometry']);self.assertIsNone(g['price_jpy'])
                if key=='j1':self.assertAlmostEqual(C,known[g['length_mm']])
                elif key=='j2_primary':self.assertAlmostEqual(C,113.028379627,places=8)
                else:self.assertAlmostEqual(C,240.);self.assertIsNone(g['pitch_gap_screen'])
                if key!='j2_remote':
                    self.assertAlmostEqual(g['pitch_circle_gap_margin_mm'],C-R1-R2-5)
                    self.assertEqual(g['pitch_gap_screen'],C-R1-R2>=5)
                self.assertEqual(g['ideal_mesh_screen'],g['ideal_small_teeth_in_wrap']>=10)
                mount=g['mounting_requirements'];delta=C-r['nominal_geometry'][key]['center_mm']
                self.assertAlmostEqual(mount['ideal_center_change_mm'],delta)
                self.assertAlmostEqual(mount['ideal_center_change_magnitude_mm'],abs(delta))
                self.assertEqual(mount['nominal_center_change_needed'],key=='j1')
                self.assertIsNone(mount['actual_mount_adjustment_range_mm']);self.assertIsNone(mount['actual_tensioning_travel_mm'])
                self.assertFalse(mount['actual_mount_clearance_verified'])
                for listing in g['pulley_tooth_listing']:
                    status='NOT_CHECKED'
                    if c['candidate_id'].startswith('G-'):
                        status='LISTED_REFERENCE_NOT_CONFIRMED_ORDERABLE' if listing['teeth'] in (30,44) else 'NOT_LISTED_CONFIRM_CUSTOM'
                    self.assertEqual(listing['status'],status)
        self.assertIsNone(r['actual_selected_candidate_id'])
    def test_config_contract(self):
        cfg=json.loads((ROOT/'config/domestic_belt_candidates.json').read_text())
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'candidate.json'
            for change in (
                lambda x:x.update(width_mm=True),
                lambda x:x.update(pitch_mm='5'),
                lambda x:x.update(nominal_comparison_only=False),
                lambda x:x.update(observation_date='2026-99-01'),
                lambda x:x['unknowns'].update(price_jpy=0),
                lambda x:x['families']['G']['j1_lengths_mm'].append(530),
                lambda x:x['families']['G']['j1_lengths_mm'].append(535),
                lambda x:x['families']['G']['observed_lengths_mm'].append(531),
                lambda x:x['families']['G']['pulley_reference']['not_listed_required_teeth'].append(30),
                lambda x:x['families']['G']['pulley_reference']['listed_required_teeth'].append(44),
                lambda x:x['families']['G']['pulley_reference'].update(made_to_order=1),
                lambda x:x['families']['G']['pulley_reference']['reference_44T'].update(outer_diameter_mm=float('nan')),
                lambda x:x['families']['EX'].update(url='https://example.com/fake'),
                lambda x:x['families']['S5M'].update(url=x['families']['EX']['url']),
                lambda x:x['families']['G']['pulley_reference'].update(url=x['families']['G']['url']),
                lambda x:x['families']['G']['pulley_reference']['reference_44T'].update(pitch_diameter_mm=70.50),
                lambda x:x['families'].update(extra={})):
                bad=copy.deepcopy(cfg);change(bad);path.write_text(json.dumps(bad))
                with self.assertRaises(ValueError):report(path)
            path.write_text(json.dumps(cfg).replace('"width_mm": 25','"width_mm": 25, "width_mm": 25'))
            with self.assertRaisesRegex(ValueError,'duplicate JSON key'):report(path)
            # Unobserved is not the same as explicitly not listed.
            ref=cfg['families']['G']['pulley_reference']
            self.assertEqual(listing_status(ref,91),'NOT_CHECKED')
            self.assertEqual(listing_status(ref,90),'NOT_LISTED_CONFIRM_CUSTOM')
            ref['not_listed_required_teeth'].remove(90)
            path.write_text(json.dumps(cfg))
            with self.assertRaisesRegex(ValueError,'reviewed baseline'):report(path)
            self.assertEqual(listing_status(ref,90),'NOT_CHECKED')
            bad=json.loads((ROOT/'config/domestic_belt_candidates.json').read_text())
            bad['families']['G']['observed_lengths_mm'].append(535);bad['families']['G']['j1_lengths_mm'].append(535)
            path.write_text(json.dumps(bad))
            with self.assertRaisesRegex(ValueError,'reviewed baseline'):report(path)

    def test_nominal_consistency_rejects_drift(self):
        nominal=(ROOT/'config/nominal.toml').read_text()
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'nominal.toml'
            for old,new in (('remote_center = 0.240','remote_center = 0.241'),
                            ('L1 = 0.24','L1 = 0.241'),
                            ('remote_length = 0.700','remote_length = 0.705'),
                            ('N1 = 3.0','N1 = 3.1'),
                            ('N2 = 2.5','N2 = 2.4'),
                            ('primary_width = 0.025','primary_width = true'),
                            ('primary_pitch_circle_clearance_min = 0.005','primary_pitch_circle_clearance_min = true'),
                            ('minimum_teeth_in_mesh = 10.0','minimum_teeth_in_mesh = true')):
                self.assertIn(old,nominal)
                path.write_text(nominal.replace(old,new,1))
                with self.assertRaises(ValueError):report(nominal_path=path)

    def test_baseline_pin(self):
        r=report();baseline=json.loads((ROOT/'config/domestic_belt_observation_baseline.json').read_text())
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'baseline.json'
            for field,value in (('reviewed_pr',47),('reviewed_head','0'*40),('observations',[])):
                bad=copy.deepcopy(baseline);bad[field]=value;p.write_text(json.dumps(bad))
                with self.assertRaisesRegex(ValueError,'baseline pin'):check_observation_baseline(r['source_observations'],p)

    def test_invalid_geometry(self):
        for L in (450,451,0,float('nan')):
            with self.assertRaises(ValueError):geometry(5,30,90,L,5,10)

if __name__=='__main__':unittest.main()
