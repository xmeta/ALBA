import math
import unittest
from envelope import ROOT
from transmission_evidence_ledger import read_json
from spur_support_evidence import observations,radial_reference,face_reference,procurement

class SpurSupportEvidenceTests(unittest.TestCase):
    def test_catalogue(self):
        src=read_json(ROOT/'bom/spur_support_catalogue.json')
        o,r=observations(src)
        self.assertEqual(o['dimensions_mm'],[12,28,8])
        self.assertEqual((o['basic_dynamic_radial_rating_N'],o['basic_static_radial_rating_N'],o['mass_kg']),(5600,2370,.022))
        self.assertEqual((r['listed_dynamic_radial_rating_N'],r['listed_static_radial_rating_N']),(5100,2390))
        x=radial_reference(1000.,o,300.)
        self.assertAlmostEqual(x['static_rating_to_radial_load_ratio'],2.37)
        self.assertAlmostEqual(x['hypothetical_constant_radial_L10_million_revolutions'],5.6**3)
        self.assertEqual(x['grease_limiting_speed_to_stop_triangle_ratio'],60.)
        self.assertIsNone(x['actual_life_hours'])
        self.assertIsNone(x['actual_capacity'])
        for v in (0.,-1.,float('nan'),True):
            with self.assertRaises(ValueError):radial_reference(v,o,300.)
        p=procurement(o,r)
        self.assertEqual([(a['required_bearings'],a['retailer_reported_suggested_subtotal_JPY_ex_tax'],a['unavailable_retail_hypothetical_quantity'],a['unavailable_retail_hypothetical_subtotal_JPY_tax_included']) for a in p],[(2,1800,3,1257),(20,18000,20,8380)])
        self.assertTrue(all(a['actual_orderable_quote_JPY'] is None for a in p))

    def test_report(self):
        load=lambda n:read_json(ROOT/'results'/n)
        r=load('cad_spur_support_evidence.json');offset=load('cad_positive_offset_spur.json')
        p=load('cad_evidence_mass_tip.json');src=read_json(ROOT/'bom/spur_support_catalogue.json')
        self.assertEqual((r['geometry_count'],r['case_count']),(576,1728))
        self.assertEqual((len(r['layouts']),len(r['cases'])),(576,1728))
        self.assertEqual(r['physical_gates'],'OPEN')
        self.assertFalse(r['hardware_motion_authorized']);self.assertFalse(r['mass_reference_is_exclusion'])
        self.assertEqual(r['actual_qualified_ids'],[])
        self.assertEqual(r['observations'],src)
        old={tuple(x['source_identity']):x for x in offset['layouts']}
        cases={tuple(x['source_identity']):x for x in offset['cases']}
        pp={(x['case_id'],x['design_id']):x for x in p['cases'] if x['scenario']=='G_tip_compact'}
        layouts={tuple(x['source_identity']):x for x in r['layouts']}
        self.assertEqual(set(layouts),{(*k,OD) for k in old for OD in (32.,36.)})
        self.assertEqual({tuple(x['source_identity']) for x in r['cases']},{(*k,OD) for k in cases for OD in (32.,36.)})
        for k,x in layouts.items():
            parent=old[k[:-1]];c=x['cartridge'];screen=x['screen']
            near,far=parent['placement']['pieces'][3:5]
            z0,z1=near['z_mm'];z2,z3=far['z_mm'];OD=k[-1]
            self.assertEqual(c['outer_diameter_mm'],OD)
            self.assertEqual(c['central_gap_mm'],z2-z1)
            self.assertEqual(c['bearing_quantity'],2)
            self.assertAlmostEqual(c['bearing_catalogue_pair_mass_kg'],.044)
            self.assertTrue(c['abutment_diameter_reference_met'])
            expected=[('cartridge_outer_sleeve',14.,OD/2,z0,z3,2810.),
                      ('cartridge_outer_spacer',13.,14.,z1,z2,2810.),
                      ('shaft_inner_spacer',6.,7.25,z1,z2,7850.)]
            M=.044
            for s,(name,ri,ro,a,b,rho) in zip(c['stock_parts'],expected):
                v=s['envelope'];self.assertEqual(v['name'],name)
                self.assertEqual((v['ri_mm'],v['ro_mm'],v['z_mm']),(ri,ro,[a,b]))
                self.assertEqual(v['xy'],near['xy'])
                mass=math.pi*(ro**2-ri**2)*(b-a)*rho*1e-9
                self.assertAlmostEqual(s['mass_kg'],mass,places=12)
                self.assertAlmostEqual(s['polar_inertia_kgm2'],mass*(ro**2+ri**2)/2e6,places=12)
                M+=mass
            self.assertEqual(len(c['stock_parts']),3)
            self.assertAlmostEqual(c['represented_new_stock_mass_kg'],M,places=12)
            self.assertEqual(screen['negative_pairs'],[v for v in screen['checks'] if v['signed_gap_mm']<-1e-9])
            self.assertEqual(screen['contact_pairs'],[v for v in screen['checks'] if abs(v['signed_gap_mm'])<=1e-9])
            self.assertEqual(screen['nonnegative_represented_envelopes'],parent['screen']['nonnegative_represented_envelopes'] and not screen['negative_pairs'])
            self.assertIsNone(screen['actual_full_clearance'])
            for f in ('actual_abutment_fillet','actual_bearing_ring_mass_split','actual_preload','actual_mount','actual_axial_retention'):
                self.assertIsNone(c[f])
        self.assertEqual(r['nonnegative_local_geometry_count'],576)
        fixed={(32.,22.):.054827722919,(32.,30.):.064239573226,(36.,22.):.065633042356,(36.,30.):.079847256857}
        for k,x in layouts.items():
            self.assertAlmostEqual(x['cartridge']['represented_new_stock_mass_kg'],fixed[k[-1],k[-2]],places=10)
        self.assertEqual(r['nonnegative_local_geometry_count'],sum(x['screen']['nonnegative_represented_envelopes'] for x in layouts.values()))
        for x in r['cases']:
            k=tuple(x['source_identity']);parent=cases[k[:-1]];lk=(*parent['layout_identity'],k[-1]);l=layouts[lk]
            self.assertEqual(tuple(x['layout_identity']),lk)
            self.assertEqual(x['parent_candidate_id'],parent['id'])
            self.assertEqual(x['parent_scalar_reference_met'],parent['scalar_reference_met'])
            M=l['cartridge']['represented_new_stock_mass_kg']
            self.assertAlmostEqual(x['added_support_stock_reference_kg'],M)
            self.assertAlmostEqual(x['arithmetic_partial_mass_kg'],parent['metrics']['moving_allocation_kg']+M,places=12)
            w=x['stop_speed_witness']
            v=max(sum(s['bounds']['absolute_speed_box_rad_s']) for s in pp[k[:2]]['stops'])
            self.assertAlmostEqual(sum(w['V']),v)
            rpm=k[3]*v*30/math.pi
            for name,field in (('near','near_signed_reaction_N'),('far','far_signed_reaction_N')):
                a=x['bearing_references'][name];P=abs(parent['support_reference'][field])
                self.assertAlmostEqual(a['assumed_pure_radial_constant_load_N'],P)
                self.assertAlmostEqual(a['static_rating_to_radial_load_ratio'],2370/P)
                self.assertAlmostEqual(a['hypothetical_constant_radial_L10_million_revolutions'],(5600/P)**3)
                self.assertAlmostEqual(a['stop_relative_speed_triangle_rpm'],rpm)
                self.assertAlmostEqual(a['grease_limiting_speed_to_stop_triangle_ratio'],18000/rpm)
                for f in ('actual_equivalent_load','actual_static_safety_factor','actual_life_hours','actual_oscillation_life','actual_capacity'):self.assertIsNone(a[f])
            e=old[lk[:-1]]['extension']['envelope'];ri=e['ri_mm'];ro=e['ro_mm']
            face=x['face_reference'];T=parent['mesh_reference']['output_torque_triangle_Nm']
            A=math.pi*(ro**2-ri**2)
            Z=2*math.pi*(ro**3-ri**3)/3
            self.assertAlmostEqual(face['output_torque_triangle_Nm'],T)
            self.assertAlmostEqual(face['annular_area_mm2'],A)
            self.assertAlmostEqual(face['effective_radius_uniform_pressure_mm'],Z/A)
            self.assertAlmostEqual(face['necessary_peak_tangential_traction_lower_bound_MPa'],1000*T/Z)
            self.assertEqual([v['assumed_mu'] for v in face['assumed_uniform_pressure_friction_cases']],[.1,.2,.3])
            for v in face['assumed_uniform_pressure_friction_cases']:
                pressure=1000*T/(v['assumed_mu']*Z)
                self.assertAlmostEqual(v['uniform_pressure_MPa'],pressure)
                self.assertAlmostEqual(v['clamp_force_per_face_N'],pressure*A)
            self.assertFalse(x['actual_mass_ownership_reconciled']);self.assertFalse(x['actual_qualified'])
            self.assertIsNone(x['actual_complete_cost_JPY']);self.assertIsNone(x['actual_installed_mass_kg']);self.assertIsNone(x['actual_complete_BOM'])

if __name__=='__main__':unittest.main()
