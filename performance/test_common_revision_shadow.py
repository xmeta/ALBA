"""Fail-closed fixture and snapshot verification tests."""
import copy
from pathlib import Path
import tempfile
import unittest

from common_revision_shadow import FIXTURE,README,blob_sha,verify_snapshot,run
from common_envelope_shadow import SOURCES,INPUTS
from content_cache import strict_json

class RevisionTests(unittest.TestCase):
    def test_real_fixture_population(self):
        f=strict_json(FIXTURE.read_bytes())
        self.assertEqual(set(f['shared_dependency_git_blob_sha1']),set(SOURCES+INPUTS))
        self.assertEqual(len(f['shared_dependency_git_blob_sha1']),32)
        self.assertNotEqual(f['base']['readme_blob'],f['head']['readme_blob'])
        self.assertNotEqual(f['base']['commit'],f['head']['commit'])
        for h in list(f['shared_dependency_git_blob_sha1'].values())+[f['base']['readme_blob'],f['head']['readme_blob']]:
            self.assertRegex(h,r'^[0-9a-f]{40}$')

    def test_snapshot_rejects_wrong_revision_or_modified_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            expected={}
            for p in SOURCES+INPUTS:
                target=root/p
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(p.encode())
                expected[p]=blob_sha(target)
            readme=root/README;readme.write_bytes(b'base')
            f=dict(shared_dependency_git_blob_sha1=expected,
                base=dict(readme_blob=blob_sha(readme)),head=dict(readme_blob='0'*40))
            self.assertEqual(len(verify_snapshot(root,f,'base')),33)
            with self.assertRaisesRegex(ValueError,'snapshot blob mismatch'):
                verify_snapshot(root,f,'head')
            target=root/INPUTS[0]
            target.write_bytes(b'modified')
            with self.assertRaisesRegex(ValueError,'snapshot blob mismatch'):
                verify_snapshot(root,f,'base')
            target.unlink()
            with self.assertRaisesRegex(ValueError,'invalid snapshot path'):
                verify_snapshot(root,f,'base')
            bad=copy.deepcopy(f);bad['shared_dependency_git_blob_sha1'].pop(INPUTS[0])
            with self.assertRaisesRegex(ValueError,'population mismatch'):
                verify_snapshot(root,bad,'base')

    def test_distinct_non_nested_roots(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for other in (root,root/'nested'):
                with self.assertRaisesRegex(ValueError,'distinct non-nested'):
                    run(root,other,{})

if __name__=='__main__':unittest.main()
