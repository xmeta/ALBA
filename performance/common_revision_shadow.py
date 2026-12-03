"""Same-run, two-real-revision shadow trial; never authorize production reuse.

Checkout of each immutable revision is provided by the CI job. The fixture
was obtained through GitHub MCP: compare identifies only a documentation
change, and all declared input/source Git blob IDs are pinned. This test
still performs both complete original CLI regenerations.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from common_envelope_shadow import (
    ROOT,SOURCES,INPUTS,REPORT,MANIFEST,context,environment,observations,
    pack,unpack,payload_valid,
)
from content_cache import ContentCache,cache_key,digest_bytes,strict_json

FIXTURE=Path(__file__).with_name('common_revision_fixture.json')
README='performance/README.md'

def blob_sha(path):
    data=path.read_bytes()
    return hashlib.sha1(b'blob '+str(len(data)).encode('ascii')+b'\0'+data).hexdigest()

def verify_snapshot(root,fixture,side):
    """Verify actual declared bytes and the distinguishing documentation blob."""
    root=root.resolve()
    expected=dict(fixture['shared_dependency_git_blob_sha1'])
    if set(expected)!=set(SOURCES+INPUTS):raise ValueError('fixture dependency population mismatch')
    expected[README]=fixture[side]['readme_blob']
    for name,sha in sorted(expected.items()):
        p=root/name
        if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(root):
            raise ValueError('invalid snapshot path: '+name)
        if blob_sha(p)!=sha:raise ValueError('snapshot blob mismatch: '+side+'/'+name)
    return expected

def generate(root,directory,env,ctx,fixture,side):
    verify_snapshot(root,fixture,side)
    if context(root,environment())!=ctx:raise ValueError('context changed before generation')
    directory.mkdir()
    start=time.perf_counter()
    subprocess.run([sys.executable,'-B','-X','pycache_prefix='+str(directory/'pycache'),
        str(root/'performance/common_envelope_shadow.py'),'--worker',str(directory)],
        cwd=root,check=True)
    elapsed=time.perf_counter()-start
    payload=pack((directory/'report.json').read_bytes(),(directory/'manifest.json').read_bytes())
    observed=strict_json((directory/'observed.json').read_bytes())
    unknown,blockers=observations(observed,env)
    if unknown or blockers:raise ValueError('worker observation blocked: '+repr((unknown,blockers)))
    verify_snapshot(root,fixture,side)
    if context(root,environment())!=ctx:raise ValueError('context changed after generation')
    if not payload_valid(payload,payload):raise ValueError('original CLI output fails envelope checks')
    return payload,dict(wall_seconds=elapsed,cli_seconds=observed['cli_seconds'],
        observation=observed,packed_output_sha256=digest_bytes(payload))

def run(base,head,fixture):
    base=base.resolve();head=head.resolve()
    if base==head or base.is_relative_to(head) or head.is_relative_to(base):
        raise ValueError('distinct non-nested revision roots required')
    if (fixture['schema']!='alba-common-revision-fixture-v1'
            or fixture['base']['commit']==fixture['head']['commit']
            or fixture['base']['readme_blob']==fixture['head']['readme_blob']
            or fixture['comparison']!=dict(status='ahead',ahead_by=1,changed_paths=[README])):
        raise ValueError('invalid pinned revision comparison')
    blobs_a=verify_snapshot(base,fixture,'base')
    blobs_b=verify_snapshot(head,fixture,'head')
    env=environment()
    a_ctx=context(base,env);b_ctx=context(head,env)
    a_key=cache_key(**a_ctx);b_key=cache_key(**b_ctx)
    if a_ctx!=b_ctx or a_key!=b_key:raise ValueError('documentation-only change invalidated key')
    with tempfile.TemporaryDirectory(prefix='alba-common-cross-revision-') as tmp:
        directory=Path(tmp)
        a,a_run=generate(base,directory/'base',env,a_ctx,fixture,'base')
        cache=ContentCache(directory/'cas')
        cold,event_a=cache.get_or_generate(a_key,lambda:a,lambda p:payload_valid(p,a))
        if event_a['status']!='generated' or cold!=a:raise ValueError('base cache publication failed')
        # A fresh B result does not yet exist. The trusted temporary A bytes
        # are the transport oracle, not an independent B semantic validator.
        verify_snapshot(head,fixture,'head')
        if context(head,environment())!=b_ctx:raise ValueError('head context changed before restore')
        def forbidden():
            raise ValueError('head cache miss in documentation-only trial')
        start=time.perf_counter()
        restored,event_b=cache.get_or_generate(b_key,forbidden,lambda p:payload_valid(p,a))
        restore_seconds=time.perf_counter()-start
        if event_b['status']!='hit' or restored!=a:raise ValueError('head restoration failed')
        verify_snapshot(head,fixture,'head')
        if context(head,environment())!=b_ctx:raise ValueError('head context changed after restore')
        # Mandatory independent head regeneration after the observed hit.
        b,b_run=generate(head,directory/'head',env,b_ctx,fixture,'head')
        if not payload_valid(restored,b):raise ValueError('independent head output mismatch')
        if a_run['observation']['native']!=b_run['observation']['native']:
            raise ValueError('native inventories differ across revisions')
        verify_snapshot(base,fixture,'base');verify_snapshot(head,fixture,'head')
        if context(base,environment())!=a_ctx or context(head,environment())!=b_ctx:
            raise ValueError('context changed before result')
        # Controlled key-only negative fixtures: never edit real snapshots
        # or claim that these simulate a completed changed-physics run.
        negatives={}
        for label,field,path in (
            ('source_change','source_hashes','cad/remote_common_envelope.py'),
            ('upstream_change','input_hashes','results/cad_integrated_elbow.json')):
            changed=dict(b_ctx,**{field:dict(b_ctx[field],**{path:digest_bytes(b'negative fixture')})})
            k=cache_key(**changed)
            if k==b_key or cache.path(k).exists():raise ValueError('dependency mutation did not invalidate key')
            negatives[label]=dict(input_key=k,cache_candidate=False)
        settings=dict(b_ctx['numerical_settings'],fast_math=True)
        k=cache_key(**dict(b_ctx,numerical_settings=settings))
        if k==b_key or cache.path(k).exists():raise ValueError('settings mutation did not invalidate key')
        negatives['numerical_settings_change']=dict(input_key=k,cache_candidate=False)
        return dict(schema='alba-common-cross-revision-shadow-v1',
            fixture=fixture,verified_blobs={'base':blobs_a,'head':blobs_b},
            base_context=a_ctx,head_context=b_ctx,base_key=a_key,head_key=b_key,
            base_run=a_run,head_run=b_run,base_cache_event=event_a,head_cache_event=event_b,
            head_restore_seconds=restore_seconds,restored_before_head_regeneration=True,
            independent_head_full_output_equal=True,negative_key_only_fixtures=negatives,
            report_sha256=digest_bytes(unpack(b)[0]),manifest_sha256=digest_bytes(unpack(b)[1]),
            production_step_skipped=False,dependency_closure_proven=False,
            cache_acceptance_authorized=False,physical_gates='OPEN')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base-root',type=Path,required=True)
    p.add_argument('--head-root',type=Path,required=True)
    p.add_argument('--report',type=Path,required=True)
    a=p.parse_args()
    result=run(a.base_root,a.head_root,strict_json(FIXTURE.read_bytes()))
    a.report.parent.mkdir(parents=True,exist_ok=True)
    a.report.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print('Common envelope cross-revision shadow:',json.dumps(dict(
        base=result['fixture']['base']['commit'],head=result['fixture']['head']['commit'],
        input_key=result['base_key'],head_cache_status=result['head_cache_event']['status'],
        base_seconds=result['base_run']['wall_seconds'],head_seconds=result['head_run']['wall_seconds'],
        head_restore_seconds=result['head_restore_seconds'],
        independent_head_full_output_equal=True,negative_keys=result['negative_key_only_fixtures'],
        production_step_skipped=False)))

if __name__=='__main__':main()
