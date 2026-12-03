import copy
import os
from pathlib import Path
import unittest

from assembly_readiness import (_lots, _source_dimensions, _unpriced, _ledger,
                                readiness, report, load_sources, read_json, digest)

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = Path(os.environ.get('ALBA_READINESS_EVIDENCE_DIR',
                              str(ROOT/'results')))


class QuantityTests(unittest.TestCase):
    def test_exact_nesting_and_package_roundup(self):
        obs = dict(dimensions_mm=[20,18,1000],package_qty=2,price_JPY=300)
        row = dict(sku='tube',cut_length_mm=136,quantity_required=1)
        lots = _lots(row,obs)
        for n,blanks,packages in [(1,1,1),(10,3,2),(100,29,15)]:
            r = lots[str(n)]
            self.assertEqual(r['required_purchase_units'],blanks)
            self.assertEqual(r['packages'],packages)
            self.assertEqual(r['fixed_listing_arithmetic_JPY'],packages*300)
            self.assertEqual(r['cut_nesting']['required_segments'],2*n)
            self.assertEqual(r['cut_nesting']['segments_per_blank'],7)
            self.assertIsNone(r['actual_quote_JPY'])
        row['cut_length_mm'] = 140
        self.assertEqual(_lots(row,obs)['100']['required_purchase_units'],34)
        row.update(cut_length_mm=None,quantity_required=2)
        self.assertEqual(_lots(row,obs)['10']['packages'],10)

    def test_both_ring_series_and_wrong_geometry(self):
        obs = {k:dict(dimensions_mm=d) for k,d in
               [('RE2008UUC0',[20,36,8]),('RE2508UUC0',[25,41,8]),
                ('CPFT2018RC',[20,18,1000]),('CPFT1816RC',[18,16,1000])]}
        for sku,ri,ro,m in [('RE2008UUC0',10,18,.02),('RE2508UUC0',12.5,20.5,.025)]:
            with self.subTest(sku=sku):
                parent = dict(geometry=dict(upper_tube_span_mm=136,
                              revised_elbow_annular_stations=[dict(name='ring_catalogue',ri=ri,ro=ro,z0=0,z1=8)]))
                parts = dict(elbow_bearing=dict(shape='ring',axis='z',geometry_status='SOURCE_MODEL_STOCK',
                                                dimensions_mm=[ro,8,ri]))
                for link,outer,inner,length in [('upper',10,9,136),('fore',9,8,140)]:
                    for side in ('left','right'):
                        parts[link+'_tube_'+side] = dict(shape='ring',axis='x',
                            geometry_status='SOURCE_MODEL_STOCK',dimensions_mm=[outer,length,inner])
                ledger = {(link,'ring_catalogue_'+link):{'mass_kg':m} for link in ('upper','fore')}
                self.assertEqual(_source_dimensions(parts,parent,obs,ledger)[0],sku)
                parts['elbow_bearing']['dimensions_mm'][2] += 1
                with self.assertRaisesRegex(ValueError,'ring CAD'):
                    _source_dimensions(parts,parent,obs,ledger)


class RealCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read_json(EVIDENCE/'cad_assembly_packages.json')
        cls.obs = read_json(ROOT/'bom'/'integrated_procurement_observations.json')
        cls.sources = load_sources(EVIDENCE)
        if 'shoulder' in cls.data['source_geometry_sha256']:
            cls.sources['shoulder'] = cls.sources['coupled']
        cls.result = report(cls.data,cls.obs,cls.sources)

    def test_real_all_four_and_coverage(self):
        self.assertEqual({x['architecture'] for x in self.result['candidates']},
                         {'belt','cable','direct','spur'})
        for p,r in zip(self.data['packages'],self.result['candidates']):
            self.assertEqual(r['candidate_id'],p['candidate_id'])
            self.assertEqual(r['priced_moving_row_count']+r['unpriced_moving_row_count'],r['ledger_row_count'])
            self.assertTrue(r['source_ledger_coverage_verified'])
            self.assertEqual(len(r['procurement_lines']),5)
            self.assertEqual(len(r['physical_tests']),14)
            self.assertTrue(all(x['status']=='OPEN' and not x['test_run'] and x['equipment'] for x in r['physical_tests']))
            self.assertTrue(all(not x['sent'] and x['received_quote'] is None for x in r['quote_requests']))
            self.assertFalse(r['hardware_motion_authorized'])
            self.assertFalse(r['procurement_authorized'])
            for n in ('1','10','100'):
                self.assertIsNone(r['lot_requirements'][n]['complete_cost_JPY'])
                self.assertEqual(r['lot_requirements'][n]['partial_fixed_listing_arithmetic_JPY'],
                                 sum(x['lots'][n]['fixed_listing_arithmetic_JPY'] for x in r['procurement_lines']))
            if p['assessment']['bom']['cost_status']=='UNMAPPED':
                self.assertEqual(r['price_lineage']['mode'],'verified_common_items_only')
            else:
                self.assertEqual(r['lot_requirements']['1']['partial_fixed_listing_arithmetic_JPY'],
                                 p['assessment']['bom']['listed_partial_purchase_JPY'])

    def test_corrupt_candidate_ledger_and_ring_reject(self):
        p = copy.deepcopy(self.data['packages'][0])
        p['assessment']['bom']['source_unpriced_moving_rows'].pop()
        with self.assertRaisesRegex(ValueError,'unpriced source ledger'):
            readiness(p,self.obs,self.sources)
        p = copy.deepcopy(self.data['packages'][0])
        next(c for c in p['geometry']['components'] if c['id']=='elbow_bearing')['dimensions_mm'][0] += 1
        with self.assertRaisesRegex(ValueError,'ring CAD'):
            readiness(p,self.obs,self.sources)

    def test_corrupt_price_line_reject(self):
        p = copy.deepcopy(self.data['packages'][0])
        p['assessment']['bom']['partial_purchase_lines'][0]['sku'] = 'RE2508UUC0'
        with self.assertRaisesRegex(ValueError,'purchase lines mismatch'):
            readiness(p,self.obs,self.sources)


if __name__=='__main__':
    unittest.main()
