import json
import unittest
from pathlib import Path
import tomllib

ROOT=Path(__file__).resolve().parents[1]

class BeltCatalogueTests(unittest.TestCase):
    def test_source_specific_identity_only(self):
        c=json.loads((ROOT/'config/belt_catalogue_evidence.json').read_text())
        b=tomllib.loads((ROOT/'config/nominal.toml').read_text())
        self.assertEqual(c['schema_version'],'alba-belt-catalogue-evidence-v2')
        self.assertEqual(c['family'],'Poly Chain GT Carbon 5M')
        self.assertEqual(c['pitch_mm'],b['belts']['pitch']*1000)
        self.assertEqual(c['width_mm'],b['belts']['primary_width']*1000)
        self.assertEqual(c['width_mm'],b['belts']['remote_width']*1000)
        expected=[('J1 primary',535,107,'9270-6044',.09,'9270-06017',.041,[30,90],'j1_length'),
                  ('J2 primary',500,100,'9270-6034',.08,'9270-06014',.036,[30,75],'j2_length'),
                  ('J2 remote',700,140,'9270-6074',.11,'9270-06026',.050,[44,44],'remote_length')]
        self.assertEqual(set(c['sources']),{'legacy','europe_2025','europe_2024','uk_product_page'})
        self.assertEqual(c['sources']['europe_2025']['edition'],'2025')
        self.assertEqual(len(c['drives']),3)
        for row,(drive,length,teeth,old_no,lb,new_no,kg,pulleys,length_key) in zip(c['drives'],expected):
            self.assertEqual((row['drive'],row['length_mm'],row['belt_teeth'],row['pulley_teeth']),(drive,length,teeth,pulleys))
            nominal=b['belts']
            configured={'J1 primary':[nominal['primary_small_teeth'],nominal['j1_large_teeth']],
                        'J2 primary':[nominal['primary_small_teeth'],nominal['j2_large_teeth']],
                        'J2 remote':[nominal['remote_teeth']]*2}[drive]
            self.assertEqual(row['pulley_teeth'],configured)
            self.assertAlmostEqual(length,b['belts'][length_key]*1000)
            self.assertEqual(teeth*c['pitch_mm'],length)
            self.assertEqual(row['nominal_part'],f'5MGT-{length}-25')
            self.assertNotIn('product_number',row)
            self.assertEqual(len(row['observations']),2)
            self.assertEqual(row['observations'],[
                dict(source_id='legacy',part=f'5MGT-{length}-25',product_number=old_no,length_mm=length,belt_teeth=teeth,mass=dict(value=lb,unit='lb')),
                dict(source_id='europe_2025',part=f'5MGTC-{length}-25',product_number=new_no,length_mm=length,belt_teeth=teeth,mass=dict(value=kg,unit='kg'))])
            self.assertLessEqual(abs(lb*.45359237-kg),.001)
            self.assertEqual(row['sku_mapping_status'],'UNRESOLVED_MANUFACTURER_CONFIRMATION_REQUIRED')
            self.assertIsNone(row['actual_orderable_sku'])
            self.assertIsNone(row['actual_sprocket_drawing'])
        for key in ('actual_orderable_sku','actual_sprocket_drawing','actual_capacity_report','manufacturer_minimum_working_slack_N','manufacturer_maximum_working_span_N','installation_tension_N','proof_sufficient'):
            self.assertIsNone(c[key])
        self.assertEqual(c['physical_gates'],'OPEN')
        self.assertEqual(c['selection_status'],'CATALOGUE_OBSERVATIONS_ONLY_OPEN')

    def test_conflict_and_dimensions_stay_open(self):
        c=json.loads((ROOT/'config/belt_catalogue_evidence.json').read_text())
        b=tomllib.loads((ROOT/'config/nominal.toml').read_text())
        self.assertEqual(c['reported_discrepancies'],[dict(source_id='uk_product_page',product_number='9270-06014',heading_length_mm=500,heading_width_mm=25,reported_detail_length_mm=375,reported_detail_teeth=75,status='REVIEW_REPORTED_UNRESOLVED',manufacturer_confirmation=None)])
        s=c['section_observation']
        self.assertEqual((s['source_id'],s['section'],s['nominal_pitch_mm'],s['nominal_tooth_height_mm'],s['nominal_belt_height_mm']),('europe_2024','5MGT',5,1.93,3.81))
        for k in ('pitch_line_to_back_mm','pitch_line_to_tooth_tip_mm','dimensional_tolerances','tooth_profile_drawing'):
            self.assertIsNone(s[k])
        self.assertFalse(s['actual_sprocket_compatibility_confirmed'])
        self.assertEqual(c['geometry_proxy']['nominal_pitch_line_half_band_mm'],b['geometry']['remote_belt_radial_thickness']*1000)
        self.assertIsNone(c['geometry_proxy']['actual_envelope_contains_belt'])
        self.assertFalse(c['geometry_proxy']['replace_proxy'])

if __name__=='__main__':unittest.main()
