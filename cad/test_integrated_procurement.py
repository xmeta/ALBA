import unittest
from envelope import ROOT
from transmission_evidence_ledger import read_json
from integrated_procurement import observations,line,report

class IntegratedProcurementTests(unittest.TestCase):
    def test_observations(self):
        p=read_json(ROOT/'bom/integrated_procurement_observations.json')
        obs=observations(p)
        self.assertEqual({k:v['price_JPY'] for k,v in obs.items()},
            {'RE2008UUC0':10998,'RE2508UUC0':10998,'61903-2RS1':1318,'61908-2RS1':6182,'CPFT2018RC':3883,'CPFT1816RC':3366})
        self.assertEqual(obs['CPFT2018RC']['status'],'OUT_OF_STOCK_LISTED')
        self.assertEqual(obs['61903-2RS1']['status'],'OUT_OF_STOCK_LISTED')
        self.assertEqual(p['observation_history'][0]['status'],'UNKNOWN')
        self.assertEqual(obs['RE2008UUC0']['status'],'DELIVERY_RESTRICTED')
        self.assertEqual(obs['RE2508UUC0']['status'],'DELIVERY_RESTRICTED')
        self.assertEqual(line({'x':dict(obs['CPFT2018RC'],package_qty=3)},'x',4,'test',[])['purchase_reference_JPY'],7766)
        with self.assertRaises(ValueError):observations(dict(p,observations=p['observations']+[p['observations'][0]]))
        with self.assertRaises(ValueError):observations(dict(p,observations=[dict(p['observations'][0],price_JPY=True)]+p['observations'][1:]))
        with self.assertRaises(ValueError):observations(dict(p,basis=dict(p['basis'],currency='USD')))

    def test_report(self):
        load=lambda n:read_json(ROOT/'results'/n)
        r=load('cad_integrated_procurement.json');f=load('cad_harmonized_mechanical_front.json')
        b=load('cad_evidence_mass_tip.json');c=load('cad_tendon_drive_concept.json');d=load('cad_direct_drive_reference.json')
        i=load('cad_integrated_link_allocations.json');s=load('cad_coupled_support_lanes.json')
        p=read_json(ROOT/'bom/integrated_procurement_observations.json')
        self.assertEqual((r['candidate_count'],r['purchase_line_count']),(312,1560))
        self.assertEqual(r['physical_gates'],'OPEN');self.assertFalse(r['hardware_motion_authorized'])
        self.assertEqual(r['actual_qualified_ids'],[]);self.assertEqual(r['full_cost_front_ids'],[])
        self.assertEqual(r['observations'],p['observations']);self.assertEqual(r['alternative_observations'],p['alternatives']);self.assertEqual(r['observation_history'],p['observation_history'])
        bp={(x['case_id'],x['design_id'],x['scenario']):x for x in b['cases']}
        cp={(x['case_id'],x['design_id'],x['diameter_mm'],x['shell_wall_mm']):x for x in c['cases']}
        dp={(x['case_id'],x['design_id'],x['package']['active_package_mass_kg'],x['package']['rotor_mass_fraction'],x['package']['outer_radius_mm']):x for x in d['cases'] if x['kind']=='relative'}
        src={'belt':bp,'cable':cp,'direct':dp}
        by={x['id']:x for x in f['candidates']}
        self.assertEqual({x['id'] for x in r['cases']},set(by));self.assertEqual(len(r['cases']),312)
        mapped={('upper','two trimmed tubes'),('fore','two trimmed tubes'),('upper','ring_catalogue_upper'),('fore','ring_catalogue_fore')}
        for x in r['cases']:
            kind=x['kind'];key=tuple(x['source_identity']);v=src[kind][key]
            rows=v['updated_mass_ledger'] if kind=='cable' else v['mass_ledger'];ledger={(z['owner'],z['name']):z for z in rows}
            self.assertEqual(x['listed_partial_purchase_JPY'],33247)
            self.assertEqual(x['priced_purchase_line_count'],5);self.assertEqual(len(x['purchase_lines']),5)
            a={z['sku']:z for z in x['purchase_lines']}
            self.assertEqual(len(a),5)
            ring='RE2008UUC0' if abs(sum(ledger[k]['mass_kg'] for k in mapped if k[1].startswith('ring_catalogue'))-.04)<1e-10 else 'RE2508UUC0'
            self.assertEqual(set(a),{ring,'61903-2RS1','61908-2RS1','CPFT2018RC','CPFT1816RC'})
            for sku,qty,cost in ((ring,1,10998),('61903-2RS1',2,2636),('61908-2RS1',2,12364),('CPFT2018RC',1,3883),('CPFT1816RC',1,3366)):
                z=a[sku];self.assertEqual(z['quantity_required'],qty);self.assertEqual(z['packages'],qty)
                self.assertEqual(z['purchase_reference_JPY'],cost);self.assertFalse(z['actual_procurement_verified']);self.assertIsNone(z['actual_installed_cost_JPY'])
            self.assertEqual(set(a['61903-2RS1']['represented_ids']),{'J1_lower_bearing','J1_nested_bearing'})
            self.assertEqual(set(a['61908-2RS1']['represented_ids']),{'J2_lower_bearing','J2_upper_bearing'})
            self.assertEqual(a['CPFT2018RC']['cut_length_mm'],134. if key[1]=='section' else 136.)
            self.assertEqual(a['CPFT1816RC']['cut_length_mm'],140.)
            self.assertEqual(a['CPFT2018RC']['availability'],'OUT_OF_STOCK_LISTED')
            self.assertEqual({(z['owner'],z['name']) for z in x['unpriced_moving_rows']},set(ledger)-mapped)
            self.assertEqual(len(x['unpriced_moving_rows']),len(ledger)-4)
            self.assertTrue(all(z['actual_price_JPY'] is None for z in x['unpriced_moving_rows']))
            self.assertAlmostEqual(x['represented_priced_moving_mass_kg'],sum(ledger[k]['mass_kg'] for k in mapped),places=12)
            self.assertAlmostEqual(x['represented_unpriced_moving_mass_kg'],sum(ledger[k]['mass_kg'] for k in set(ledger)-mapped),places=12)
            self.assertAlmostEqual(x['represented_shoulder_stock_kg'],.530415931672,places=10)
            self.assertAlmostEqual(x['represented_moving_plus_shoulder_subtotal_kg'],x['moving_allocation_kg']+x['represented_shoulder_stock_kg'],places=12)
            self.assertFalse(x['all_listed_items_available_verified']);self.assertFalse(x['actual_qualified'])
            for k in ('actual_complete_cost_JPY','actual_complete_installed_mass_kg','actual_complete_BOM'):self.assertIsNone(x[k])
        ranking=r['partial_profile']['ranking']
        self.assertEqual(ranking['candidate_count'],312);self.assertEqual(ranking['eligible_count'],312)
        # Fixed partial price is equal across all candidates; the mechanical
        # front cannot change, and no total cost conclusion follows.
        self.assertEqual(ranking['conditional_front_ids'],f['profiles'][0]['ranking']['conditional_front_ids'])
        self.assertEqual(ranking['dominated_by'],f['profiles'][0]['ranking']['dominated_by'])
        self.assertFalse(ranking['release_authority'])
        with self.assertRaises(ValueError):report(dict(f,candidates=f['candidates'][:-1]),b,c,d,i,s,p)

if __name__=='__main__':unittest.main()
