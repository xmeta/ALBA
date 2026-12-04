import copy
import json
import os
from pathlib import Path
import unittest

from assembly_retention import assess_retention

ROOT=Path(__file__).resolve().parents[1]
EVIDENCE=Path(os.environ.get('ALBA_RETENTION_EVIDENCE_DIR',str(ROOT/'results')))


class RetentionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packages=json.loads((EVIDENCE/'cad_assembly_packages.json').read_text(encoding='utf-8'))['packages']

    def test_real_candidates(self):
        self.assertEqual({p['architecture'] for p in self.packages},{'belt','cable','direct','spur'})
        for p in self.packages:
            with self.subTest(architecture=p['architecture']):
                r=assess_retention(p)
                self.assertEqual(r['candidate_id'],p['candidate_id'])
                self.assertEqual(r['issue4_status'],'OPEN')
                self.assertFalse(r['proof_test_authorized'])
                self.assertFalse(r['hardware_motion_authorized'])
                self.assertFalse(r['procurement_authorized'])
                self.assertEqual(len(r['modeled_requirements']),2)
                self.assertTrue(all(x['status']=='OPEN' and not x['authorized'] for x in r['staged_fixture_plan']))
                self.assertTrue(all(not x['quote_request_sent'] for x in r['proposed_components']))
                for row in r['modeled_requirements']:
                    g1,g2=row['static_absolute_axis_hold_Nm']
                    self.assertAlmostEqual(row['static_relative_shoulder_hold_Nm'],g1+g2)
                    self.assertAlmostEqual(row['static_relative_elbow_hold_Nm'],g2)
                    A,B,H=(row['absolute_axis_inertia_coefficients_kgm2'][k] for k in ('A','B','H'))
                    w=row['speed_box_absolute_rad_s'][0]
                    self.assertAlmostEqual(row['whole_moving_body_kinetic_energy_upper_J'],.5*(A+B+2*abs(H))*w*w)
                    self.assertAlmostEqual(row['fixed_shoulder_elbow_kinetic_energy_upper_J'],.5*B*w*w)
                    self.assertAlmostEqual(row['whole_gravity_potential_drop_upper_J'],2*(g1+g2))
                    self.assertIsNone(row['actual_stop_time_s'])
                    self.assertIsNone(row['actual_required_rated_torque_Nm'])
                for item in r['proposed_components']:
                    self.assertEqual(set(item['lots']),{'1','10','100'})
                    self.assertTrue(all(x['quote_JPY'] is None for x in item['lots'].values()))
                json.dumps(r,allow_nan=False)

    def test_reject_corrupt_evidence(self):
        for edit in (
            lambda p:p.update(candidate_id='other'),
            lambda p:p['assessment']['static_loads']['cases'][0]['absolute_axis_torque_Nm'].__setitem__(0,0),
            lambda p:p['assessment']['static_loads']['cases'][0]['absolute_axis_inertia_coefficients_kgm2'].update(A=0),
            lambda p:p['assessment']['static_loads']['cases'].pop(),
            lambda p:p['assessment'].update(hardware_motion_authorized=True),
            lambda p:next(g for g in p['assessment']['physical_tests'] if g['id']=='joint_safety').update(status='PASS'),
            lambda p:p['modeled_metrics'].update(max_stop_moving_force_triangle_N=-1)):
            p=copy.deepcopy(self.packages[0])
            edit(p)
            with self.assertRaises(ValueError):
                assess_retention(p)

    def test_distinct_architecture_faults(self):
        results=[assess_retention(p) for p in self.packages]
        self.assertEqual(len({r['fault_paths'][1]['fault'] for r in results}),4)
        for r in results:
            self.assertIn('independent elbow-local',r['fault_paths'][1]['required'])
            self.assertTrue(all(x['actual_result'] is None for x in r['staged_fixture_plan']))


class LoadSideCatalogueTests(unittest.TestCase):
    """Actual generated report, not a synthetic brake selection fixture."""
    @classmethod
    def setUpClass(cls):
        import assembly_load_side_catalogue as screen
        cls.screen=screen
        cls.report,cls.sha=screen.load_json(EVIDENCE/'cad_assembly_packages.json')
        cls.leads,_=screen.load_json(screen.LEADS)

    def test_actual_catalogue_arithmetic_and_scope(self):
        r=self.screen.derive(self.report,self.leads,self.sha)
        self.assertEqual(r['source_report_sha256'],self.sha)
        self.assertEqual(r['summary']['static_arithmetic_rows'],84)
        self.assertEqual(r['summary']['stock_scenarios'],7)
        self.assertEqual(r['summary']['fault_obligations'],35)
        self.assertEqual(r['summary']['payload_rows'],14)
        self.assertEqual(r['summary']['new_finite_observations'],0)
        self.assertEqual(r['summary']['actual_qualified_count'],0)
        self.assertEqual(r['summary']['dimension_arithmetic_rows'],18)
        self.assertEqual(r['summary']['core_axes_without_reference'],2)
        self.assertEqual(r['summary']['catalogue_axial_over_core_count'],18)
        models={x['model']:x for x in self.leads['records']}
        self.assertEqual({m:x['static_Nm'] for m,x in models.items()},
                         {'86 61110P00-0004':32,'86 62111H00-0045':40,'BFK557-12 H':32})
        self.assertIsNone(models['86 61110P00-0004']['mass_kg'])
        self.assertEqual(models['86 62111H00-0045']['mass_kg'],1.4)
        self.assertEqual(models['BFK557-12 H']['mass_kg'],3.77)
        for d in r['designs']+r['cable_diagnostics']:
            self.assertEqual(d['actual_feasibility'],'unknown')
            self.assertEqual(d['physical_gates'],'OPEN')
            self.assertTrue(all(d[k] is False for k in self.screen.AUTH))
            self.assertEqual(len(d['fault_obligations']),5)
            for p in d['fault_obligations']:
                self.assertIsNone(p['actual_independent_path'])
                self.assertIsNone(p['actual_test_result'])
                self.assertFalse(p['authorized'])
            for row in d['stock_payload_rows']:
                for axis in ('shoulder','elbow'):
                    self.assertEqual(len(row[axis]),3)
                    demand=row['nominal_'+axis+'_Nm']
                    for a in row[axis]:
                        rating=models[a['model']]['static_Nm']
                        self.assertAlmostEqual(a['static_M4_minus_nominal_reference_Nm'],rating-demand)
                        self.assertAlmostEqual(a['static_M4_div_nominal_reference'],rating/demand)
                        self.assertEqual(a['below_nominal_reference'],rating<demand)
                        self.assertIsNone(a['actual_safety_factor'])
                        self.assertIsNone(a['actual_dynamic_capacity_J'])
                        self.assertIsNone(a['actual_installed_mass_delta_kg'])
                        self.assertIsNone(a['actual_installation_fit'])
                        self.assertFalse(a['selection_authorized'])
        self.assertEqual(len(r['designs']),4)
        self.assertEqual(len(r['cable_diagnostics']),3)
        self.assertTrue(all(not x['stock_payload_rows'] for x in r['cable_diagnostics']))
        self.assertEqual(sum(r['summary']['five_kg_shoulder_nominal_below_by_model'].values()),0)

    def test_core_reference_not_free_space(self):
        r=self.screen.derive(self.report,self.leads,self.sha)
        dimensions=[(d['family'],axis,a['nominal_core_outer_mm'],a['nominal_core_axial_span_mm'])
                    for d in r['designs'] for axis,a in d['core_envelopes'].items()]
        self.assertEqual(dimensions,[('spur','shoulder',80.,11.5),('spur','elbow',52.,13.),
            ('ilm','shoulder',None,None),('ilm','elbow',146.,12.),
            ('ilm','shoulder',None,None),('ilm','elbow',156.,12.),
            ('belt','shoulder',80.,11.5),('belt','elbow',100.,15.)])
        products={p['model']:p for p in self.leads['records']}
        for d in r['designs']:
            for a in d['core_envelopes'].values():
                self.assertIsNone(a['actual_available_space'])
                self.assertIsNone(a['actual_installation_fit'])
                for v in a['dimension_comparisons']:
                    self.assertIsNone(v['actual_installation_fit'])
                    p=products[v['model']]
                    self.assertAlmostEqual(v['catalogue_outer_minus_core_mm'],p['outer_mm']-a['nominal_core_outer_mm'])
                    self.assertAlmostEqual(v['catalogue_axial_minus_core_mm'],p['axial_mm']-a['nominal_core_axial_span_mm'])
        with self.assertRaises(ValueError):
            row=self.report['joint_studies']['spur']['layouts'][0]
            geometry=dict(row['geometry'],components=row['geometry']['components']+[row['geometry']['components'][0]])
            self.screen.core_envelopes(dict(row,geometry=geometry),'spur',self.leads['records'])

    def test_reject_bad_catalogue(self):
        for key,value in [('static_Nm',True),('static_Nm',float('nan')),
                          ('static_Nm',33),('coil_W',25),
                          ('mass_kg',-1),('observed_price_JPY',0),
                          ('url','https://www.kendrion.com/en/productfinder/group/product/brakes/bfk557-12-h'),
                          ('torque_definition','dynamic'),('emergency_stop_count',1.5)]:
            bad=copy.deepcopy(self.leads)
            bad['records'][0][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):
                self.screen.catalogue(bad)

    def test_reject_altered_source_bindings(self):
        s=self.report['joint_studies']
        row=s['spur']['layouts'][0]
        e=s['evidence_contract']['records'][row['candidate_id']]
        for target,key,value in [(e,'source_digest','0'*64),(e,'release_authority',True),
                                 (e,'physical_gate_ids',['joint_safety']*14),
                                 (s['comparison'],'observation_count',842)]:
            previous=target[key]
            try:
                target[key]=value
                with self.subTest(key=key),self.assertRaises(ValueError):
                    self.screen.derive(self.report,self.leads,self.sha)
            finally:
                target[key]=previous

    def test_reject_bad_arithmetic_input(self):
        lead=self.leads['records'][0]
        for demand in (0,-1,True,float('inf'),float('nan'),5e-324):
            with self.subTest(demand=demand),self.assertRaises(ValueError):
                self.screen.compare(lead,demand)
        self.assertTrue(self.screen.compare(lead,33)['below_nominal_reference'])
        self.assertFalse(self.screen.compare(lead,32)['below_nominal_reference'])


if __name__=='__main__':
    unittest.main()
