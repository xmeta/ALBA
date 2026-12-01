import math
import unittest
from itertools import product
from shoulder_preform_trade import preform,root_attachment
from envelope import ROOT
from transmission_evidence_ledger import read_json

class ShoulderPreformTests(unittest.TestCase):
    def test_preform(self):
        a=preform(dict(name='x',owner='upper',solid_blank_OD_mm=22.,solid_blank_length_mm=12.,finished_envelope_OD_mm=20.,finished_envelope_length_mm=10.,finished_envelope_ID_mm=12.,nominal_annular_volume_mm3=640*math.pi,density_hypothesis_kg_m3=7850.),10)
        self.assertAlmostEqual(a['batch_length_mm'],138.)
        self.assertAlmostEqual(a['ideal_material_saving_kg'],25*math.pi*138*7850e-9)
    def test_report(self):
        r=read_json(ROOT/'results/cad_shoulder_preform_trade.json');parent=read_json(ROOT/'results/cad_stock_elastic_handoff.json')
        by={(x['architecture'],x['case_id'],x['variant']):x for x in parent['cases']}
        self.assertEqual((r['preform_case_count'],r['attachment_geometry_count'],r['attachment_mass_case_count']),(56,12,336))
        self.assertEqual(len(r['preform_cases']),56);self.assertEqual(len(r['attachment_cases']),12)
        self.assertEqual({(x['architecture'],x['case_id'],x['variant'],x['lot']) for x in r['preform_cases']},{(*k,lot) for k in by for lot in (1,10)})
        self.assertEqual(sum(len(x['parts']) for x in r['preform_cases']),680)
        for x in r['preform_cases']:
            p=by[x['architecture'],x['case_id'],x['variant']];bs={b['name']:b for b in p['annular_stock']}
            self.assertEqual({a['name'] for a in x['parts']},set(bs))
            for a in x['parts']:
                b=bs[a['name']];lot=x['lot'];L=lot*(b['finished_envelope_length_mm']+2)+2*(lot-1)
                D=b['finished_envelope_OD_mm']+2;di=max(0,b['finished_envelope_ID_mm']-2);rho=b['density_hypothesis_kg_m3']
                self.assertAlmostEqual(a['preform_gross_mass_kg'],math.pi*(D*D-di*di)*L*rho/4*1e-9)
                self.assertAlmostEqual(a['solid_route_gross_volume_mm3'],math.pi*D*D*L/4)
                self.assertAlmostEqual(a['net_volume_mm3'],lot*math.pi*(b['finished_envelope_OD_mm']**2-b['finished_envelope_ID_mm']**2)*b['finished_envelope_length_mm']/4)
                self.assertAlmostEqual(a['batch_length_mm'],L)
                self.assertAlmostEqual(a['ideal_material_saving_kg'],math.pi*di*di*L*rho/4*1e-9)
                self.assertAlmostEqual(a['preform_arithmetic_removed_mm3'],a['preform_gross_volume_mm3']-a['net_volume_mm3'])
                self.assertGreaterEqual(a['preform_arithmetic_removed_mm3'],0.)
                self.assertIsNone(a['actual_stock_sku'])
            self.assertAlmostEqual(x['ideal_material_saving_kg'],sum(a['ideal_material_saving_kg'] for a in x['parts']))
        self.assertEqual({(x['bridge_bottom_z_mm'],x['bridge_width_mm'],x['plug_bore_radius_mm']) for x in r['attachment_cases']},set(product((22.,25.,28.),(44.,52.),(0.,6.))))
        for x in r['attachment_cases']:
            z,W,b=x['bridge_bottom_z_mm'],x['bridge_width_mm'],x['plug_bore_radius_mm']
            kg=(58*W*6+2*8*18*(z+15)+2*math.pi*(8.8**2*40-b*b*35))*2810e-9+2*math.pi*(9**2-8.8**2)*40*1200e-9
            self.assertAlmostEqual(x['attachment_mass_kg'],kg);self.assertAlmostEqual(x['delta_from_45g_root_allocation_kg'],kg-.045)
            self.assertEqual(len(x['proxy_checks']),2);self.assertEqual(len(x['case_sensitivities']),28)
            self.assertEqual({(c['architecture'],c['case_id'],c['variant']) for c in x['case_sensitivities']},set(by))
            for a in x['proxy_checks']:
                self.assertEqual(len(a['checks']),54);self.assertEqual(len({tuple(b['pair']) for b in a['checks']}),54)
                self.assertEqual(sum(b['relation']=='TUBE_JOIN_OPEN' for b in a['checks']),2)
                self.assertEqual(a['unresolved_separation_pairs'],[])
                self.assertEqual(len(a['unresolved_after_1mm_debit']),1 if z==22 else 0)
            for c in x['case_sensitivities']:
                p=by[c['architecture'],c['case_id'],c['variant']]
                self.assertAlmostEqual(c['revised_allocation_kg'],p['total_allocated_mass_kg']-.045+kg)
                self.assertAlmostEqual(c['gap_to_target_kg'],c['revised_allocation_kg']-.55)
                self.assertIsNone(c['actual_dynamics'])
            self.assertFalse(x['actual_qualified'])
        self.assertEqual(r['actual_qualified_ids'],[])

if __name__=='__main__':unittest.main()
