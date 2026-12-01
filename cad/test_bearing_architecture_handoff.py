import math
import unittest
from bearing_architecture_handoff import root_segment,cross_prices
import copy
from envelope import ROOT
from transmission_evidence_ledger import read_json

class ArchitectureTests(unittest.TestCase):
    def test_tip_force(self):
        # Pure belt load at z=0, root -10, end 0: classical cantilever.
        r=root_segment(50.,0.,-10.,0.,10.,6.)
        EI=200000*math.pi*(10**4-6**4)/4
        self.assertAlmostEqual(r['segment_rotation_upper_rad'],100*10**2/(2*EI))
        self.assertAlmostEqual(r['segment_end_deflection_upper_mm'],100*10**3/(3*EI))
        with self.assertRaises(ValueError):root_segment(50.,0.,-10.,1.,10.,6.)
    def test_price_negative(self):
        leads=read_json(ROOT/'bom/cross_roller_price_leads.json')
        cross_prices(leads)
        for k,v in [('d_mm',True),('private_home_delivery',True),('seller_item','wrong'),('package_qty',0)]:
            b=copy.deepcopy(leads);b['observations'][0][k]=v
            with self.assertRaises(ValueError):cross_prices(b)

    def test_report(self):
        r=read_json(ROOT/'results/cad_bearing_architecture_handoff.json')
        c=read_json(ROOT/'results/cad_common_bearing_tension.json')
        by={(x['architecture'],x['case_id'],x['variant']):x for x in c['cases']}
        self.assertEqual((r['case_count'],r['passing_count']),(28,22))
        self.assertEqual({(x['architecture'],x['case_id'],x['variant']) for x in r['cases']},set(by))
        self.assertEqual(r['actual_qualified_ids'],[])
        cross=read_json(ROOT/'results/cad_cross_roller_handoff.json');light=read_json(ROOT/'results/cad_lightweight_subset.json');insert=read_json(ROOT/'results/cad_fore_insert_trade.json')
        source={('cross',x['case_id'],'cross'):x for x in cross['cases']}
        source.update({('paired',x['parent_case_id'],x['variant']):x for x in light['cases'] if x['variant'] in ('control','pockets_shaft')})
        ins={x['case_id']:x for x in insert['cases']}
        for x in r['cases']:
            p=by[x['architecture'],x['case_id'],x['variant']];F=p['worst_distal_force_N'];Q=p['worst_remote_torque_Nm']
            a=next(y for y in p['rows'] if (y['span_reserve_N'],y['assumed_axial_N'],y['strict_ratio_reference'])==(100.,100.,3.))
            b=next(y for y in a['fixed_points'] if y['mean_N']==400.)
            self.assertEqual(x['common_point_met'],b['strict_interval_met'])
            self.assertAlmostEqual(x['bearing_reference_ratio'],b['conditional_demand']['reference_C0_over_screen'])
            parent=source[x['architecture'],x['case_id'],x['variant']]
            self.assertEqual(x['total_allocated_mass_kg'],parent['total_allocated_mass_kg'])
            if x['architecture']=='paired':
                small=x['bearing']=='61903-2RS1';root,end,ro=(-22.,-13.5,8.5) if small else (-24.,-15.5,10.)
                ri=6. if x['variant']=='control' else 7.
                K=parent['geometry']['cut_minimum_moment_mm3'];bore=ins[x['case_id']]['design_key']['bore_radius_mm']
            else:
                cat=parent['catalogue'];root=parent['geometry']['root_z_mm'];end=min(0.,parent['design_key']['ring_z_mm']-cat['B']/2)
                ro=cat['d']/2;ri=ro-3;K=parent['geometry']['minimum_cut_K_mm3'];bore=parent['design_key']['bore_radius_mm']
            s=x['root_segment'];L=end-root;I=math.pi*(ro**4-ri**4)/4
            self.assertEqual((s['root_z_mm'],s['end_z_mm'],s['length_mm'],s['assumed_E_MPa']),(root,end,L,200000.))
            self.assertAlmostEqual(s['section_I_mm4'],I);self.assertAlmostEqual(s['section_area_mm2'],math.pi*(ro**2-ri**2))
            self.assertAlmostEqual(x['conditional_cut_MPa'],Q*1000/K)
            self.assertAlmostEqual(x['conditional_insert']['conditional_plug_axial_normal_stress_MPa'],(F/2+(Q+.048*F)*1000/30)/(math.pi*(7.8**2-bore**2)))
            # Exact integration via Simpson on linear moment and quadratic
            # displacement integrand, independent from production formula.
            M=lambda z:800*abs(z)+F*abs(31-z)
            vals=[M(root),M((root+end)/2),M(end)]
            self.assertAlmostEqual(s['segment_rotation_upper_rad'],L*(vals[0]+4*vals[1]+vals[2])/(6*200000*I))
            self.assertAlmostEqual(s['segment_end_deflection_upper_mm'],L*(L*vals[0]+2*L*vals[1])/(6*200000*I))
            self.assertAlmostEqual(s['root_bending_MPa'],b['conditional_demand']['unnotched_root_bending_MPa'])
            self.assertAlmostEqual(x['conditional_insert']['conditional_uniform_axial_bond_shear_MPa'],(F/2+(Q+.048*F)*1000/30)/(2*math.pi*7.8*30))
            self.assertEqual(x['partial_purchase_JPY'],{'61903-2RS1':6256,'61804-2RS1':6106,'RE 2008':14364,'RE 2508':14364,'RE 3010':15166}[x['bearing']])
            self.assertIsNone(x['full_machine_cost_JPY']);self.assertIsNone(s['actual_full_joint_stiffness_Nm_rad']);self.assertFalse(x['actual_qualified'])

if __name__=='__main__':unittest.main()
