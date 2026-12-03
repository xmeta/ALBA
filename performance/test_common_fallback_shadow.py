"""Boundary fault injection with real CAS and synthetic snapshot bytes.

The actual historical CLI is exercised separately by the fallback workflow.
"""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import common_fallback_shadow as fallback
from common_envelope_shadow import SOURCES, INPUTS
from common_revision_shadow import README, blob_sha, verify_snapshot
from content_cache import ContentCache

KEY = 'a' * 64


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.snapshot = self.root/'snapshot'
        expected = {}
        for name in SOURCES + INPUTS + (README,):
            p = self.snapshot/name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(name.encode())
            expected[name] = blob_sha(p)
        self.fixture = dict(shared_dependency_git_blob_sha1={
            name: expected[name] for name in SOURCES + INPUTS},
            base=dict(readme_blob=expected[README]))
        self.phases = []
        self.target = self.snapshot/INPUTS[0]
        self.reference = b'fixture reference'
        self.cache = ContentCache(self.root/'cas')
        self.calls = 0

    def guard(self, phase):
        verify_snapshot(self.snapshot, self.fixture, 'base')
        self.phases.append(phase)

    def fresh(self):
        self.calls += 1
        return self.reference, {'fixture': True}

    def mutate(self):
        self.target.write_bytes(b'changed input')

    def exercise(self, fault):
        with patch.object(fallback, 'payload_valid', side_effect=lambda p, ref: p == ref):
            return fallback.exercise(self.cache, KEY, self.reference, fault, self.fresh, self.guard)

    def test_valid_boundary_sequence(self):
        result = self.exercise('missing')
        self.assertEqual(result['repaired_hit']['status'], 'hit')
        self.assertEqual(self.calls, 1)
        self.assertEqual(self.phases, [
            'missing:empty-check:before', 'missing:empty-check:after',
            'missing:fallback:before', 'missing:fallback:after',
            'missing:repair-read:before', 'missing:repair-read:after',
            'missing:warm-hit:before', 'missing:warm-hit:after'])

    def test_mutation_during_warm_hit_fails_closed(self):
        original = self.cache.get_or_generate
        def injected(*args, **kwargs):
            result = original(*args, **kwargs)
            if result[1]['status'] == 'hit':
                self.mutate()
            return result
        with patch.object(self.cache, 'get_or_generate', side_effect=injected):
            with self.assertRaisesRegex(ValueError, 'snapshot blob mismatch'):
                self.exercise('missing')
        self.assertEqual(self.calls, 1)
        self.assertIn('missing:warm-hit:before', self.phases)
        self.assertNotIn('missing:warm-hit:after', self.phases)

    def test_corrupt_read_guard_rejection_not_swallowed(self):
        original = self.cache._read
        def injected(key):
            try:
                return original(key)
            except ValueError:
                self.mutate()
                raise
        with patch.object(self.cache, '_read', side_effect=injected):
            with self.assertRaisesRegex(ValueError, 'snapshot blob mismatch'):
                self.exercise('corrupt')
        self.assertEqual(self.calls, 0)
        self.assertIn('corrupt:corrupt-read:before', self.phases)

    def test_publication_rollback_on_mutation(self):
        path = self.root/'evidence.json'
        original = fallback.atomic_bytes
        def injected(p, raw):
            original(p, raw)
            self.mutate()
        with patch.object(fallback, 'atomic_bytes', side_effect=injected):
            with self.assertRaisesRegex(ValueError, 'snapshot blob mismatch'):
                fallback.publish_report(path, {'fixture': True}, self.guard)
        self.assertFalse(path.exists())

    def test_publication_rejects_preexisting_destination(self):
        path = self.root/'evidence.json'
        path.write_bytes(b'old report')
        with self.assertRaisesRegex(ValueError, 'destination must be fresh'):
            fallback.publish_report(path, {}, self.guard)
        self.assertEqual(path.read_bytes(), b'old report')

    def test_publication_rejects_dangling_symlink(self):
        path = self.root/'evidence.json'
        target = self.root/'absent.json'
        path.symlink_to(target)
        with self.assertRaisesRegex(ValueError, 'destination must be fresh'):
            fallback.publish_report(path, {}, self.guard)
        self.assertTrue(path.is_symlink())
        self.assertFalse(target.exists())


if __name__ == '__main__':
    unittest.main()
