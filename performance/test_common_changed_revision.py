"""Fail-closed checks for pinned historical checkout and dependency identity."""
from pathlib import Path
import tempfile
import unittest

from common_changed_revision import SIDES, SOURCE, detached_head, side_fixture
from common_revision_shadow import FIXTURE
from common_envelope_shadow import SOURCES, INPUTS
from content_cache import strict_json


class ChangedRevisionTests(unittest.TestCase):
    def test_side_fixture_population_and_change(self):
        shared = strict_json(FIXTURE.read_bytes())
        base = side_fixture(shared, 'base')['shared_dependency_git_blob_sha1']
        head = side_fixture(shared, 'head')['shared_dependency_git_blob_sha1']
        self.assertEqual(set(base), set(SOURCES+INPUTS))
        self.assertEqual(set(head), set(base))
        self.assertEqual({k for k in base if base[k] != head[k]}, {SOURCE})
        self.assertNotEqual(SIDES['base']['version'], SIDES['head']['version'])

    def test_detached_head_rejects_wrong_symbolic_missing_and_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            expected = SIDES['base']['commit']
            with self.assertRaisesRegex(ValueError, 'ordinary checkout'):
                detached_head(root, expected)
            git = root/'.git'
            git.mkdir()
            head = git/'HEAD'
            for wrong in ('ref: refs/heads/main', SIDES['head']['commit']):
                head.write_text(wrong+'\n')
                with self.assertRaisesRegex(ValueError, 'HEAD mismatch'):
                    detached_head(root, expected)
            head.write_text(expected+'\n')
            self.assertEqual(detached_head(root, expected), expected)
            head.unlink()
            target = root/'fake-head'
            target.write_text(expected)
            head.symlink_to(target)
            with self.assertRaisesRegex(ValueError, 'ordinary checkout'):
                detached_head(root, expected)


if __name__ == '__main__':
    unittest.main()
