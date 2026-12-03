import copy
import json
import unittest

from assembly_assessment import assess, G, SHOULDER_IDS
from assembly_geometry import build
from integrated_design_intake import gate_rows
from integrated_pareto import UNKNOWN


def fixture(a='belt', kind='belt', tail=None, priced=True):
    c = dict(id='fixture-'+kind, architecture=a, kind=kind,
             source_identity=['fixture-case','balanced',*(tail or ['G_tip_compact'])],
             source_sha256='a'*64, source_report='fixture.json',
             modeled_link_mass_com_inertia=[[.2,.12,.001],[.3,.1,.002]],
             modeled_metrics={'moving_allocation_kg':.5},
             actual_metrics={k:None for k in UNKNOWN},
             release_gates=gate_rows(a), hardware_motion_authorized=False)
    lines = []
    for j,(role,sku,qty,ids,cut) in enumerate([
        ('elbow bearing','RE2008UUC0',1,[['upper','ring_catalogue_upper'],['fore','ring_catalogue_fore']],None),
        ('shoulder bearings','61903-2RS1',2,list(SHOULDER_IDS[:2]),None),
        ('shoulder bearings','61908-2RS1',2,list(SHOULDER_IDS[2:]),None),
        ('upper tube blank','CPFT2018RC',1,[['upper','two trimmed tubes']],136.),
        ('fore tube blank','CPFT1816RC',1,[['fore','two trimmed tubes']],140.)]):
        lines.append(dict(role=role,sku=sku,quantity_required=qty,package_qty=1,packages=qty,
                          package_price_JPY=100+j,purchase_reference_JPY=qty*(100+j),
                          observation_id=str(j),availability='UNKNOWN',represented_ids=ids,
                          cut_length_mm=cut,actual_procurement_verified=False,actual_installed_cost_JPY=None))
    c['cost'] = dict(status='PARTIAL_LISTINGS_ONLY' if priced else 'UNMAPPED',
                     purchase_lines=lines if priced else None,
                     listed_partial_purchase_JPY=sum(x['purchase_reference_JPY'] for x in lines) if priced else None,
                     listing_basis={'lot_robots':1} if priced else None, observed_date='fixture' if priced else None,
                     remaining_unpriced_moving_rows=[] if priced else None,
                     other_unpriced_functions=[] if priced else None)
    return c


class AssessmentTests(unittest.TestCase):
    def test_loads_and_inertia(self):
        c = fixture()
        r = assess(c,build(c))
        for row,p in zip(r['static_loads']['cases'],(3.,5.)):
            mt = p+.15
            g1 = G*(.2*.12+(.3+mt)*.24)
            g2 = G*(.3*.1+mt*.20)
            self.assertAlmostEqual(row['absolute_axis_torque_Nm'][0],g1)
            self.assertAlmostEqual(row['absolute_axis_torque_Nm'][1],g2)
            self.assertAlmostEqual(row['relative_shoulder_torque_Nm'],g1+g2)
            self.assertAlmostEqual(row['relative_axis_torque_Nm'][1],g2)
            self.assertAlmostEqual(row['base_vertical_reaction_N'],G*(.5+mt))
            self.assertAlmostEqual(row['absolute_axis_inertia_coefficients_kgm2']['A'],.001+.2*.12**2+(.3+mt)*.24**2)
            self.assertAlmostEqual(row['absolute_axis_inertia_coefficients_kgm2']['B'],.002+.3*.1**2+mt*.2**2)
            self.assertAlmostEqual(row['absolute_axis_inertia_coefficients_kgm2']['H'],.24*(.3*.1+mt*.2))
            self.assertIsNone(row['safety_pass'])
        c['modeled_link_mass_com_inertia'][0][1] = .15
        alt = assess(c,build(c))
        self.assertAlmostEqual(alt['static_loads']['cases'][0]['relative_shoulder_torque_Nm']-
                               r['static_loads']['cases'][0]['relative_shoulder_torque_Nm'],G*.2*.03)

    def test_bom_price_count_once(self):
        c = fixture()
        g = build(c)
        before = copy.deepcopy(c)
        r = assess(c,g)
        b = r['bom']
        self.assertEqual(c,before)
        self.assertEqual([x['id'] for x in b['component_rows']],[x['id'] for x in g['components']])
        self.assertEqual(b['partial_purchase_lines'],c['cost']['purchase_lines'])
        self.assertEqual(b['listed_partial_purchase_JPY'],713)
        self.assertEqual(b['purchase_line_component_refs']['CPFT2018RC'],['upper_tube_left','upper_tube_right'])
        self.assertEqual(b['purchase_line_component_refs']['RE2008UUC0'],['elbow_bearing'])
        allrows = b['component_rows']+b['functional_rows']
        self.assertEqual(len({x['id'] for x in allrows}),len(allrows))
        self.assertTrue(all(x['actual_installed_cost_JPY'] is None for x in allrows))
        self.assertEqual(set(b['lot_costs']),{'1','10','100'})
        self.assertEqual(b['lot_costs']['1']['partial_listing_reference_JPY'],713)
        for n,row in b['lot_costs'].items():
            self.assertIsNone(row['complete_cost_JPY'])
            self.assertIsNone(row['complete_unit_cost_JPY'])
            if n!='1':
                self.assertIsNone(row['partial_listing_reference_JPY'])
        json.dumps(r,allow_nan=False)

    def test_architectures_unmapped_and_gates(self):
        for a,k,tail in [('belt','belt',['G_tip_compact']),('cable','cable',[2.,2.]),
                         ('direct','direct',[.3,.5,45.]),('direct','catalogue-ro',['ro80-lite','upper']),
                         ('spur','webbed-spur',['ro80-lite',3,6.,2.])]:
            with self.subTest(kind=k):
                c = fixture(a,k,tail,False)
                r = assess(c,build(c))
                self.assertIsNone(r['bom']['partial_purchase_lines'])
                self.assertIsNone(r['bom']['listed_partial_purchase_JPY'])
                self.assertEqual(len(r['physical_tests']),14)
                self.assertTrue(all(x['status']=='OPEN' and x['evidence'] is None and x['required_test'] for x in r['physical_tests']))
                self.assertTrue(all(v is None for v in r['actual_metrics'].values()))
                self.assertFalse(r['hardware_motion_authorized'])
                self.assertFalse(r['release_authority'])
                self.assertTrue(r['load_path']['actuation'])
                self.assertTrue(r['failure_modes'])

    def test_reject_mismatched_geometry_and_duplicate(self):
        c = fixture()
        g = build(c)
        for bad in [dict(g,candidate_id='other'),dict(g,source_identity=['other']),
                    dict(g,components=g['components']+[g['components'][0]]),
                    dict(g,modeled_link_mass_com_inertia=[[1,.1,.1],[1,.1,.1]])]:
            with self.assertRaises(ValueError):
                assess(c,bad)

    def test_reject_invalid_cost_and_gate(self):
        for edit in (
            lambda c: c['cost']['purchase_lines'][1].update(sku='RE2008UUC0'),
            lambda c: c['cost']['purchase_lines'][0].update(represented_ids=['unrelated']),
            lambda c: c['cost']['purchase_lines'][1].update(purchase_reference_JPY=0),
            lambda c: c['cost'].update(listed_partial_purchase_JPY=0),
            lambda c: c['modeled_metrics'].update(moving_allocation_kg=1.),
            lambda c: c['release_gates'][0].update(status='PASS'),
            lambda c: c['actual_metrics'].update(complete_cost_JPY=100)):
            c = fixture()
            edit(c)
            with self.assertRaises(ValueError):
                assess(c,build(c))


if __name__=='__main__':
    unittest.main()
