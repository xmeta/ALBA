import copy
import json
import tempfile
import unittest
from pathlib import Path
from cost import ROOT,PRICE_PATH,load_prices,purchase_line,report

class CostTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.r=report(ROOT/'results')
    def test_front_identity_and_unknown_cost(self):
        from explore import report as explore
        g=explore(ROOT/'results')['profiles'];expected=set(g[1]['ranking']['conditional_front_ids']+g[3]['ranking']['conditional_front_ids'])
        self.assertEqual({x['candidate_id'] for x in self.r['candidates']},expected)
        self.assertEqual(self.r['candidate_count'],9)
        self.assertEqual(self.r['complete_cost_performance_front_ids'],[])
        for x in self.r['candidates']:
            self.assertIsNone(x['complete_elbow_cost_JPY']);self.assertIsNone(x['complete_machine_cost_JPY'])
            self.assertEqual(len({v['line_id'] for v in x['items']}),len(x['items']))
            self.assertGreater(x['unpriced_line_count'],0)
    def test_reference_prices(self):
        prices={'61804-2RS1':2740,'61903-2RS1':2890,'RE 3010':11800}
        for x in self.r['candidates']:
            self.assertEqual(x['listed_bearing_purchase_JPY'],prices[x['parameters']['bearing']])
            self.assertEqual(sum(v['listed_purchase_JPY'] is not None for v in x['items']),1)
            if x['parameters']['bearing']=='RE 3010':self.assertEqual(x['items'][0]['match'],'ILLUSTRATIVE_SUFFIX_NOT_SELECTED')
    def test_packages_and_missing(self):
        self.assertEqual(purchase_line(3,dict(id='p',package_qty=2,package_price_JPY=100))['listed_purchase_JPY'],200)
        self.assertIsNone(purchase_line(2,None)['listed_purchase_JPY'])
        for n in (0,-1,True,1.5):
            with self.assertRaises(ValueError):purchase_line(n,None)
    def test_invalid_quotes(self):
        d=json.loads(PRICE_PATH.read_text())
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'p.json'
            for field,v in [('package_price_JPY',0),('package_qty',True),('sku','wrong'),('url','http://example.com'),('availability','IN_STOCK')]:
                x=copy.deepcopy(d);x['observations'][0][field]=v;p.write_text(json.dumps(x))
                with self.assertRaises(ValueError):load_prices(p)
            x=copy.deepcopy(d);x['basis']['tax']='excluded';p.write_text(json.dumps(x))
            with self.assertRaises(ValueError):load_prices(p)
            x=copy.deepcopy(d);x['observations'].append(x['observations'][0]);p.write_text(json.dumps(x))
            with self.assertRaises(ValueError):load_prices(p)
    def test_strict_price_schema(self):
        d=json.loads(PRICE_PATH.read_text())
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'p.json'
            for v in (True,1.0,float('nan'),float('inf')):
                x=copy.deepcopy(d);x['basis']['lot_robots']=v;p.write_text(json.dumps(x))
                with self.assertRaises(ValueError):load_prices(p)
            for section in (None,'basis','observations'):
                x=copy.deepcopy(d);target=x if section is None else x[section] if section=='basis' else x[section][0]
                target['unexpected']=0;p.write_text(json.dumps(x))
                with self.assertRaises(ValueError):load_prices(p)
    def test_missing_observation_stays_unknown(self):
        d=json.loads(PRICE_PATH.read_text());d['observations']=[]
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'p.json';p.write_text(json.dumps(d));r=report(ROOT/'results',p)
            self.assertTrue(all(c['listed_bearing_purchase_JPY'] is None for c in r['candidates']))

if __name__=='__main__':unittest.main()
