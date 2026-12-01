import json
import unittest
from pathlib import Path
import tomllib

ROOT=Path(__file__).resolve().parents[1]

class BeltCatalogueTests(unittest.TestCase):
    def test_identity_only(self):
        c=json.loads((ROOT/'config/belt_catalogue_evidence.json').read_text())
        b=tomllib.loads((ROOT/'config/nominal.toml').read_text())['belts']
        self.assertEqual(c['family'],'Poly Chain GT Carbon 5M')
        self.assertEqual(c['pitch_mm'],b['pitch']*1000)
        self.assertEqual(c['width_mm'],b['primary_width']*1000)
        self.assertEqual(c['width_mm'],b['remote_width']*1000)
        expected=[('J1 primary','5MGT-535-25','9270-6044',107,.09,[b['primary_small_teeth'],b['j1_large_teeth']],b['j1_length']),
            ('J2 primary','5MGT-500-25','9270-6034',100,.08,[b['primary_small_teeth'],b['j2_large_teeth']],b['j2_length']),
            ('J2 remote','5MGT-700-25','9270-6074',140,.11,[b['remote_teeth']]*2,b['remote_length'])]
        self.assertEqual(len(c['drives']),3)
        for row,(drive,part,number,teeth,mass,pulleys,length) in zip(c['drives'],expected):
            self.assertEqual((row['drive'],row['part'],row['product_number'],row['belt_teeth'],row['catalogue_mass_lb'],row['pulley_teeth']),(drive,part,number,teeth,mass,pulleys))
            self.assertAlmostEqual(row['length_mm'],length*1000)
            self.assertEqual(teeth*c['pitch_mm'],row['length_mm'])
        for key in ('actual_orderable_sku','actual_sprocket_drawing','actual_capacity_report','manufacturer_minimum_working_slack_N','manufacturer_maximum_working_span_N','installation_tension_N','proof_sufficient'):
            self.assertIsNone(c[key])
        self.assertEqual(c['physical_gates'],'OPEN')

if __name__=='__main__':unittest.main()
