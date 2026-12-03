import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from assembly_belt_hold_detail import generate
from assembly_geometry import ROOT
from assembly_packages import load_sources
from evidence_contract import digest


class BeltDetailTest(unittest.TestCase):
    def test_real_parent(self):
        evidence=Path(os.environ.get('ALBA_EVIDENCE_DIR',ROOT/'results'))
        if not (evidence/'cad_assembly_packages.json').is_file(): evidence=evidence/'.integration-repro/results'
        def load(name):
            return json.loads((evidence/name).read_text(encoding='utf8'))
        report=load('cad_assembly_packages.json')
        sources=load_sources(load('cad_integrated_design_intake.json'),evidence)
        old,=report['mechanism_studies']['belt']['layouts']
        with tempfile.TemporaryDirectory() as tmp:
            row,=generate(report,sources,tmp)['layouts']
            self.assertEqual(row['parent_source_digest'],digest(old))
            self.assertEqual(row['geometry']['parent_geometry_digest'],digest(old['geometry']))
            self.assertEqual(len(row['physical_tests']),14)
            self.assertTrue(all(g['status']=='OPEN' for g in row['physical_tests']))
            self.assertFalse(row['hardware_motion_authorized'])
            self.assertEqual(row['actual_feasibility'],'unknown')
            self.assertEqual(row['common_comparison_detail']['matched_cycle_count'],24)
            self.assertEqual(row['common_comparison_detail']['stop_count'],192)
            self.assertAlmostEqual(sum(p['mass_kg'] for p in row['mass_ledger']),row['stock_only_common_metrics']['moving_allocation_kg'])
            c=row['matched_clearance']
            self.assertGreaterEqual(c['pose_count'],25)
            self.assertEqual(c['common_unclassified_positive_before'],0)
            self.assertEqual(c['common_unclassified_positive_after'],0)
            self.assertEqual(c['added_unclassified_positive'],0)
            for p in c['pairs']:
                for side in ('before','after'):
                    if p[side] is not None:
                        self.assertEqual(sum(p[side]['counts'].values()),c['pose_count'])
            for m in row['CAD'].values():
                self.assertEqual(hashlib.sha256((Path(tmp)/row['relative_folder']/m['path']).read_bytes()).hexdigest(),m['sha256'])
            self.assertEqual(set(row['mesh']),{p['id'] for p in row['geometry']['components']})
            self.assertEqual(len(row['spring_sensitivity']),54)
            self.assertIsNone(row['actual_release_force_N'])
            self.assertIsNone(row['actual_engagement_time_s'])
            print(json.dumps(dict(before=row['before_common'],after=row['stock_only_common_metrics'],
                clearance={k:v for k,v in c.items() if k not in ('pairs','poses_deg','before_explicit_contacts','after_explicit_contacts')},
                spring_force_range=[min(d['per_spring_static_N'] for d in row['spring_sensitivity']),max(d['per_spring_release_N'] for d in row['spring_sensitivity'])])))


if __name__=='__main__': unittest.main()
