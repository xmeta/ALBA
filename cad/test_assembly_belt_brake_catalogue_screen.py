import json
import os
from pathlib import Path
import unittest
from assembly_belt_brake_catalogue_screen import screen


class BeltCatalogueTest(unittest.TestCase):
    def test_actual_report(self):
        p=Path(os.environ.get('ALBA_CLEARANCE_EVIDENCE_DIR','results'))
        if not (p/'cad_assembly_packages.json').is_file():
            p=p/'.integration-repro'/'results'
        r=json.loads((p/'cad_assembly_packages.json').read_text(encoding='utf8'))
        out=screen(r)
        self.assertEqual(len(out['catalogue_screen']),2)
        self.assertEqual(len(out['physical_tests']),14)
        self.assertTrue(all(x['status']=='OPEN' for x in out['physical_tests']))
        self.assertFalse(out['release_authority'])
        self.assertEqual(out['finite_mechanical_observations'],[])
        for entry in out['catalogue_screen']:
            self.assertGreater(entry['catalogue_outer_diameter_delta_mm'],0)
            self.assertIsNone(entry['actual_installed_fit'])
            self.assertIsNone(entry['actual_capacity'])
            self.assertFalse(entry['RFQ']['sent'])
            five,=[r for r in entry['demand_comparison'] if r['payload_kg']==5.]
            self.assertGreater(five['catalogue_elbow_static_ratio'],1.)
            self.assertLess(five['catalogue_shoulder_static_ratio'],1.)
            self.assertIsNone(five['actual_safety_factor'])


if __name__=='__main__': unittest.main()
