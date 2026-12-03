"""Validate full supported-cycle migration audit coverage, not wall-time targets."""
import json
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

class CycleProfileTests(unittest.TestCase):
    def test_actual_audit(self):
        s=json.loads((ROOT/'results/performance/supported-cycle.json').read_text())
        self.assertEqual(s['version'],'alba-shared-cycle-v1')
        self.assertEqual(s['track_count'],8)
        self.assertEqual(s['signed_requests'],3456*96)
        self.assertEqual(s['signed_computations'],3456*72)
        self.assertEqual(s['matched_reuse_hits'],3456*24)
        self.assertEqual(s['audited_requests'],3456*96)
        self.assertGreater(s['optimized_signed_seconds'],0.)
        self.assertGreater(s['scalar_signed_seconds'],0.)
        print('Shared cycle profile:',json.dumps(s,sort_keys=True))

if __name__=='__main__':unittest.main()
