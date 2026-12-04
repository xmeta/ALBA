import json
import os
import platform
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from same_run_handoff import baseline, pack, restore, sha, inventory, PLAN, ENV, VERIFIED


class SameRunHandoff(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.d=Path(self.tmp.name); self.a=self.d/'a'; self.b=self.d/'b'
        for p in ('performance','cad','results/performance'): (self.a/p).mkdir(parents=True)
        shutil.copyfile(Path(__file__).with_name('report_dag.json'),self.a/'performance/report_dag.json')
        (self.a/'cad/source.py').write_text('pass')
        (self.a/'cad/old.scad').write_text('old')
        (self.a/'results/old.json').write_text('{}')
        shutil.copytree(self.a,self.b)
        self.env=dict(GITHUB_JOB='prepare',GITHUB_SHA='a'*40,ALBA_BASE_SHA='b'*40,ALBA_PR_HEAD_SHA='',GITHUB_RUN_ID='12',GITHUB_RUN_ATTEMPT='1',GITHUB_OUTPUT=str(self.d/'out'))
        self.context=dict(checkout_head_sha='a'*40,requested_base_sha='b'*40,pr_head_sha='',github_run_id='12',github_run_attempt='1',github_job='prepare',graph_sha256=sha(self.a/'performance/report_dag.json'))
        self.base=self.d/'baseline.json'; self.zip=self.d/'handoff.zip'
        with patch.dict(os.environ,self.env),patch('same_run_handoff.execution_context',return_value=self.context):
            baseline(self.a,self.base)
        (self.a/PLAN).write_text(json.dumps(dict(schema='alba-report-plan-v1',execution_authorized=False,full_workflow_required=True,execution_context=self.context,as_of_utc='2026-12-04')))
        self.source_env=dict(schema='alba-performance-environment-v1',commit='a'*40,github_run_id='12',github_run_attempt='1',github_head_sha=None,github_job='prepare',python='3.11.18',dependencies=[{'name':'numpy','version':'2.4.0'}],thread_environment={})
        (self.a/ENV).write_text(json.dumps(self.source_env))
        (self.a/'results/cad_integrated_design_intake.json').write_text('{"fresh":true}')
        (self.a/'cad/domestic_G-J1-530_half16.5.scad').write_text('new')

    def create(self):
        with patch.dict(os.environ,self.env),patch('same_run_handoff.execution_context',return_value=self.context): return pack(self.a,self.base,self.zip)

    def consume(self,digest):
        with patch.dict(os.environ,dict(self.env,GITHUB_JOB='screen')),patch('same_run_handoff.execution_context',return_value=dict(self.context,github_job='screen',github_run_attempt=self.env['GITHUB_RUN_ATTEMPT'])): return restore(self.b,self.zip,digest)

    def test_roundtrip(self):
        digest=self.create(); m=self.consume(digest)
        self.assertEqual(m['producer_context'],self.context)
        self.assertEqual((self.b/'results/old.json').read_text(),'{}')
        self.assertEqual((self.b/'cad/domestic_G-J1-530_half16.5.scad').read_text(),'new')
        self.assertEqual((self.d/'out').read_text(),'handoff_sha256='+digest+'\nhandoff_manifest_sha256='+sha(self.b/VERIFIED)+'\nas_of_utc=2026-12-04\npython_version='+platform.python_version()+'\n')
        with zipfile.ZipFile(self.zip) as z: self.assertEqual((self.b/VERIFIED).read_bytes(),z.read('manifest.json'))
        self.assertEqual(json.loads((self.b/VERIFIED).read_bytes()),m)
        self.assertEqual(inventory(self.a)[1], [r for r in inventory(self.b)[1] if r['path']!=VERIFIED])

    def test_source_change(self):
        (self.a/'cad/source.py').write_text('different')
        with self.assertRaises(ValueError): self.create()

    def test_consumer_dirty(self):
        digest=self.create(); (self.b/'results/old.json').write_text('changed')
        with self.assertRaises(ValueError): self.consume(digest)

    def test_extra_member(self):
        self.create()
        with zipfile.ZipFile(self.zip,'a') as z: z.writestr('results/extra','unexpected')
        with self.assertRaises(ValueError): self.consume(sha(self.zip))
        self.assertFalse((self.b/VERIFIED).exists())

    def test_traversal(self):
        self.create()
        with zipfile.ZipFile(self.zip,'a') as z: z.writestr('../outside','bad')
        with self.assertRaises(ValueError): self.consume(sha(self.zip))

    def test_wrong_run_and_digest(self):
        digest=self.create()
        with self.assertRaises(ValueError): self.consume('0'*64)
        self.env['GITHUB_RUN_ATTEMPT']='2'
        with self.assertRaises(ValueError): self.consume(digest)

    def test_unauthorized_output_change(self):
        (self.a/'results/old.json').unlink()
        with self.assertRaises(ValueError):self.create()

    def test_unexpected_output(self):
        (self.a/'results/private.json').write_text('unapproved')
        with self.assertRaises(ValueError):self.create()

    def test_invalid_environment(self):
        (self.a/ENV).write_text('{}')
        with self.assertRaises(ValueError):self.create()

    def test_wrong_checkout(self):
        with patch.dict(os.environ,self.env),patch('same_run_handoff.execution_context',return_value=dict(self.context,checkout_head_sha='f'*40)):
            with self.assertRaises(ValueError):pack(self.a,self.base,self.zip)


if __name__=='__main__': unittest.main()
