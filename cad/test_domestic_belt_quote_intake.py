import copy
import hashlib
import tempfile
import unittest
from datetime import date
from pathlib import Path
from domestic_belt_screen import ROOT,report
from domestic_belt_quote_intake import VERSION,intake
from transmission_evidence_ledger import read_json

class QuoteTests(unittest.TestCase):
    def test_empty(self):
        out=intake(read_json(ROOT/'config/domestic_belt_quote_responses.json'),ROOT,date(2026,12,2))
        self.assertEqual(len(out['candidate_lots']),20)
        self.assertEqual(out['responses'],[])
        self.assertFalse(out['hardware_motion_authorized'])

    def test_synthetic_lot_and_scope(self):
        screen=report();req=screen['candidates'][0]['quote_request']
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);raw=b'SYNTHETIC NOT A SUPPLIER QUOTE';(root/'quote.txt').write_bytes(raw)
            original=dict(role='supplier_quote_original',path='quote.txt',sha256=hashlib.sha256(raw).hexdigest(),locator=dict(kind='whole',value='whole'))
            rows=[]
            for n,price in ((1,1000),(10,800)):
                lines=[dict(lot_line_id=l['lot_line_ids'][str(n)],quantity_unit='piece',quoted_quantity=n,
                    minimum_order_quantity=1,sku='synthetic-'+l['line_id'],drawing_revision='synthetic',
                    unit_price_jpy=price,source_locator='synthetic line '+l['line_id']) for l in req['lines']]
                rows.append(dict(**{k:req[k] for k in ('request_id','candidate_id','family','config_sha256','nominal_file_sha256')},
                    lot_id=req['request_id']+':'+str(n),arm_count=n,supplier='synthetic supplier',quote_number='synthetic',
                    issued_on='2026-12-01',valid_until='2026-12-31',currency='JPY',tax_basis='EXCLUSIVE_TAX_SEPARATE',
                    original=original,lines=lines,lot_costs=dict(tooling_jpy=2000,engineering_jpy=1000,tax_jpy=300,shipping_jpy=500),
                    supplier_total_jpy=9*n*price+3800))
            d=dict(schema_version=VERSION,responses=rows);now=date(2026,12,2)
            out=intake(d,root,now,screen)
            self.assertEqual([x['current_complete_transmission_quote_jpy'] for x in out['responses']],[12800,75800])
            self.assertEqual([x['current_quote_per_arm_jpy'] for x in out['responses']],[12800,7580])
            self.assertEqual(out['complete_machine_cost_front_ids'],[])
            for x in out['responses']:
                self.assertFalse(x['supplier_authenticity_verified']);self.assertIsNone(x['complete_machine_cost_jpy'])
            partial=copy.deepcopy(d);partial['responses'][0]['lines'].pop()
            self.assertIsNone(intake(partial,root,now,screen)['responses'][0]['current_complete_transmission_quote_jpy'])
            partial=copy.deepcopy(d);partial['responses'][0]['lot_costs']['shipping_jpy']=None
            self.assertIsNone(intake(partial,root,now,screen)['responses'][0]['current_complete_transmission_quote_jpy'])
            expired=intake(d,root,date(2027,1,1),screen)
            self.assertIsNone(expired['responses'][0]['current_complete_transmission_quote_jpy'])
            self.assertEqual(expired['responses'][0]['declared_historical_quote_total_jpy'],12800)
            for change in (
                lambda x:x.update(candidate_id='wrong'),
                lambda x:x.update(lot_id='wrong'),
                lambda x:x.update(currency='USD'),
                lambda x:x.update(supplier_total_jpy=0),
                lambda x:x['lines'][0].update(quoted_quantity=True),
                lambda x:x['lines'][0].update(minimum_order_quantity=2),
                lambda x:x['lines'][0].update(lot_line_id=rows[1]['lines'][0]['lot_line_id']),
                lambda x:x['lines'].append(copy.deepcopy(x['lines'][0])),
                lambda x:x['original'].update(sha256='0'*64)):
                bad=copy.deepcopy(d);change(bad['responses'][0])
                with self.assertRaises(ValueError):intake(bad,root,now,screen)
            (root/'quote.txt').write_bytes(b'tampered')
            with self.assertRaises(ValueError):intake(d,root,now,screen)

if __name__=='__main__':unittest.main()
