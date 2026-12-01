import math
import unittest
from stock_elastic_handoff import blank,short_shaft
from envelope import ROOT
from transmission_evidence_ledger import read_json

class StockElasticTests(unittest.TestCase):
    def test_blank(self):
        x=blank(dict(name='example',owner='fore',ri=6.,ro=10.,z0=0.,z1=10.,density=2810.))
        self.assertAlmostEqual(x['nominal_annular_volume_mm3'],640*math.pi)
        self.assertAlmostEqual(x['blank_volume_mm3'],1452*math.pi)
        with self.assertRaises(ValueError):blank(dict(name='invalid',owner='fore',ri=10.,ro=10.,z0=0.,z1=10.,density=2810.))
    def test_report(self):
        r=read_json(ROOT/'results/cad_stock_elastic_handoff.json')
        a=read_json(ROOT/'results/cad_bearing_architecture_handoff.json')
        c=read_json(ROOT/'results/cad_common_bearing_tension.json')
        by={(x['architecture'],x['case_id'],x['variant']):x for x in a['cases']}
        co={(x['architecture'],x['case_id'],x['variant']):x for x in c['cases']}
        self.assertEqual((r['case_count'],r['shear_condition_count']),(28,168))
        self.assertEqual(len(r['cases']),28);self.assertEqual(r['actual_qualified_ids'],[])
        self.assertEqual({(x['architecture'],x['case_id'],x['variant']) for x in r['cases']},set(by))
        cross=read_json(ROOT/'results/cad_cross_roller_handoff.json');light=read_json(ROOT/'results/cad_lightweight_subset.json')
        source={('cross',x['case_id'],'cross'):x for x in cross['cases']};source.update({('paired',x['parent_case_id'],x['variant']):x for x in light['cases'] if x['variant'] in ('control','pockets_shaft')})
        self.assertEqual(sum(len(x['annular_stock']) for x in r['cases']),340)
        for x in r['cases']:
            key=x['architecture'],x['case_id'],x['variant'];p=by[key];F=co[key]['worst_distal_force_N'];s=p['root_segment']
            self.assertEqual(len(x['local_shear_sensitivities']),6)
            self.assertEqual({(y['poisson_ratio_hypothesis'],y['shear_factor_hypothesis']) for y in x['local_shear_sensitivities']},{(n,k) for n in (.27,.30) for k in (.5,.75,1.)})
            for y in x['local_shear_sensitivities']:
                nu,k=y['poisson_ratio_hypothesis'],y['shear_factor_hypothesis']
                shear=(800+F)*s['length_mm']*2*(1+nu)/(200000*k*s['section_area_mm2'])
                self.assertAlmostEqual(y['section_shear_end_deflection_mm'],shear)
                self.assertAlmostEqual(y['rigid_continuation_to_z31_mm'],s['segment_end_deflection_upper_mm']+shear+(31-s['end_z_mm'])*s['segment_rotation_upper_rad'])
                self.assertAlmostEqual(y['hypothetical_bending_plus_axial_normal_MPa'],s['root_bending_MPa']+100/s['section_area_mm2'])
                self.assertIsNone(y['actual_joint_stiffness'])
            parent=source[key];stations=parent['annular_stations'] if key[0]=='cross' else parent['geometry']['active_annular_stations']
            expected={a['name']:a for a in stations if a['density'] is not None}
            self.assertEqual(len(x['annular_stock']),11 if key[0]=='cross' else 13)
            self.assertEqual({b['name'] for b in x['annular_stock']},set(expected))
            self.assertEqual(x['total_allocated_mass_kg'],p['total_allocated_mass_kg']);self.assertEqual(x['partial_purchase_JPY'],p['partial_purchase_JPY']);self.assertEqual(x['common_point_met'],p['common_point_met'])
            self.assertEqual({(b['owner'],b['name']) for b in x['shoulder_allocation_rows']},{('upper','upper shoulder carrier and bearings'),('upper','root block/insert')})
            for b in x['annular_stock']:
                a=expected[b['name']];self.assertEqual(b['owner'],a['owner']);self.assertEqual(b['density_hypothesis_kg_m3'],a['density']);self.assertEqual(b['finished_envelope_OD_mm'],2*a['ro']);self.assertEqual(b['finished_envelope_ID_mm'],2*a['ri']);self.assertEqual(b['finished_envelope_length_mm'],a['z1']-a['z0'])
                D,d,L=b['finished_envelope_OD_mm'],b['finished_envelope_ID_mm'],b['finished_envelope_length_mm']
                net=math.pi/4*(D*D-d*d)*L;gross=math.pi/4*(D+2)**2*(L+2)
                self.assertAlmostEqual(b['nominal_annular_volume_mm3'],net);self.assertAlmostEqual(b['arithmetic_removed_volume_mm3'],gross-net)
                self.assertAlmostEqual(b['blank_mass_kg'],gross*b['density_hypothesis_kg_m3']*1e-9)
                self.assertIsNone(b['actual_stock_sku'])
            self.assertAlmostEqual(x['nominal_annular_stock_mass_kg'],sum(b['nominal_annular_mass_kg'] for b in x['annular_stock']))
            self.assertAlmostEqual(x['hypothetical_removed_volume_mm3'],sum(b['arithmetic_removed_volume_mm3'] for b in x['annular_stock']))
            self.assertAlmostEqual(x['hypothetical_solid_blank_mass_kg'],sum(b['blank_mass_kg'] for b in x['annular_stock']))
            self.assertAlmostEqual(x['shoulder_allocation_kg'],.095)
            self.assertAlmostEqual(x['arithmetic_gap_even_if_entire_shoulder_removed_kg'],p['mass_gap_kg']-.095)
            self.assertIsNone(x['actual_complete_BOM_cost_JPY']);self.assertFalse(x['actual_qualified'])

if __name__=='__main__':unittest.main()
