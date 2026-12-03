"""Check actual stop audit coverage and cache reuse after both reports."""
import json
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]

class StopProfileTests(unittest.TestCase):
    def test_actual_coverage(self):
        for name,n in (('monolithic_output_reference',864),('hybrid_split_dowel',1728)):
            with self.subTest(report=name):
                s=json.loads((ROOT/f'results/performance/{name}-stop.json').read_text())
                self.assertEqual(s['version'],'alba-spur-stop-equivalence-v1')
                self.assertIs(s['enabled'],True);self.assertIs(s['verified'],True)
                self.assertEqual(s['candidate_calls'],n)
                self.assertEqual(s['logical_stop_rows'],192*n)
                self.assertEqual(s['audited_rows'],192*n)
                self.assertEqual(s['fore_cache_hits']+s['fore_cache_misses'],n)
                self.assertEqual(s['fore_cache_entries'],s['fore_cache_misses'])
                self.assertGreater(s['fore_cache_hits'],0)
                self.assertGreater(s['fore_kernel_evaluations'],0)
                self.assertLess(s['fore_kernel_evaluations'],s['physical_stop_evaluations'])
                self.assertLess(s['physical_stop_evaluations'],s['logical_stop_rows'])
                for k in ('optimized_kernel_seconds','scalar_kernel_seconds'):
                    self.assertGreater(s[k],0.)

if __name__=='__main__':unittest.main()
