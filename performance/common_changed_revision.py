"""Real declared-source/version invalidation experiment, no production reuse.

Historical #115 -> #116 changed the instrumentation source and version,
not the underlying physical model. Both complete CLI outputs must agree.
The independently regenerated head output is still required after the
miss and repair. This is not a changed-physics or full-closure proof.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from common_envelope_shadow import (
    ROOT, context, environment, observations, pack, payload_valid, unpack,
)
from common_revision_shadow import FIXTURE, blob_sha, verify_snapshot
from common_semantic_screen import partial_valid
from common_fallback_shadow import publish_report
from content_cache import ContentCache, cache_key, digest_bytes, strict_json

SOURCE = 'performance/common_envelope_shadow.py'
SIDES = {
    'base': dict(commit='a8c2f30196c3cf160e9b39adec9b8e444442f439',
                 worker_blob='e8d72c8d0c4064937030ab24ef01106d98f8ff1e',
                 readme_blob='8fce69a8e4f2ef5550d8b35a57f0314ab8e302ac',
                 version='alba-common-envelope-shadow-v2'),
    'head': dict(commit='a813c8d07d615f89379f227708b430c4306cb2f0',
                 worker_blob='8daeaf080c50ac03cb2de9658e86008482698dca',
                 readme_blob='28caac2f19d843a935164769ebc56cb65913891c',
                 version='alba-common-envelope-shadow-v3'),
}
# Recorded from GitHub MCP compare of these exact commits.
CHANGED_PATHS = ['performance/README.md', SOURCE,
                 'performance/test_common_envelope_shadow.py']


def detached_head(root, expected):
    """Check the SHA supplied by the trusted read-only checkout action.

    No Git subprocess or claim of independent Git object authentication.
    Require ordinary checkout layout with an exact detached HEAD.
    """
    git = root/'.git'
    head = git/'HEAD'
    if git.is_symlink() or not git.is_dir() or head.is_symlink() or not head.is_file():
        raise ValueError('expected ordinary checkout HEAD')
    actual = head.read_text(encoding='ascii').strip()
    if actual != expected:
        raise ValueError('detached checkout HEAD mismatch')
    return actual


def side_fixture(shared, side):
    expected = dict(shared['shared_dependency_git_blob_sha1'])
    expected[SOURCE] = SIDES[side]['worker_blob']
    return dict(shared_dependency_git_blob_sha1=expected,
                **{side: dict(readme_blob=SIDES[side]['readme_blob'])})


def historical_context(root):
    code = ("import json; from common_envelope_shadow import ROOT, context, environment; "
            "print(json.dumps(context(ROOT,environment()),allow_nan=False))")
    return strict_json(subprocess.check_output(
        [sys.executable, '-B', '-c', code], cwd=root/'performance'))


def run(base, head, report_path=None):
    roots = {'base': base.resolve(), 'head': head.resolve()}
    a, b = roots.values()
    if a == b or a.is_relative_to(b) or b.is_relative_to(a):
        raise ValueError('distinct non-nested revisions required')
    for root in roots.values():
        if root == ROOT or root.is_relative_to(ROOT) or ROOT.is_relative_to(root):
            raise ValueError('historical checkout must be separate from harness')
    raw_fixture = FIXTURE.read_bytes()
    shared = strict_json(raw_fixture)
    env = environment()
    fixtures = {s: side_fixture(shared, s) for s in roots}
    snapshots = {}
    contexts = {}
    harness_paths = ('performance/common_changed_revision.py', SOURCE,
                     'performance/common_revision_shadow.py', 'performance/common_fallback_shadow.py',
                     'performance/common_semantic_screen.py', 'performance/content_cache.py')
    harness = {p: blob_sha(ROOT/p) for p in harness_paths}
    for s, root in roots.items():
        detached_head(root, SIDES[s]['commit'])
        snapshots[s] = verify_snapshot(root, fixtures[s], s)
        expected = dict(context(root, env), algorithm_version=SIDES[s]['version'])
        actual = historical_context(root)
        if actual != expected:
            raise ValueError('historical key context mismatch: '+s)
        contexts[s] = actual

    keys = {s: cache_key(**ctx) for s, ctx in contexts.items()}
    left, right = contexts.values()
    if keys['base'] == keys['head']:
        raise ValueError('actual revision failed to invalidate key')
    if {k for k in left if left[k] != right[k]} != {'algorithm_version', 'source_hashes'}:
        raise ValueError('unexpected historical context difference')
    if {p for p in left['source_hashes']
            if left['source_hashes'][p] != right['source_hashes'][p]} != {SOURCE}:
        raise ValueError('unexpected changed declared source')

    def guard():
        if FIXTURE.read_bytes() != raw_fixture:
            raise ValueError('fixture changed')
        if {p: blob_sha(ROOT/p) for p in harness_paths} != harness:
            raise ValueError('harness changed')
        for s, root in roots.items():
            detached_head(root, SIDES[s]['commit'])
            verify_snapshot(root, fixtures[s], s)
            expected = dict(context(root, environment()), algorithm_version=SIDES[s]['version'])
            if expected != contexts[s]:
                raise ValueError('input/environment changed: '+s)

    with tempfile.TemporaryDirectory(prefix='alba-common-changed-revision-') as tmp:
        work = Path(tmp)
        cache = ContentCache(work/'cas')

        def generate(side, label):
            guard()
            target = work/label
            target.mkdir()
            root = roots[side]
            start = time.perf_counter()
            subprocess.run([sys.executable, '-B', '-X', 'pycache_prefix='+str(target/'pycache'),
                            str(root/SOURCE), '--worker', str(target)],
                           cwd=root, check=True)
            elapsed = time.perf_counter()-start
            payload = pack((target/'report.json').read_bytes(), (target/'manifest.json').read_bytes())
            observed = strict_json((target/'observed.json').read_bytes())
            unknown, blockers = observations(observed, env)
            if unknown or blockers or not partial_valid(payload):
                raise ValueError('historical worker qualification failed: '+side)
            if side == 'head' and not observed['native'].get('mapped_identities'):
                raise ValueError('head native identity inventory missing')
            guard()
            return payload, dict(wall_seconds=elapsed, observation=observed,
                                 packed_sha256=digest_bytes(payload))

        seed, base_run = generate('base', 'base')
        guard()
        stored, base_event = cache.get_or_generate(keys['base'], lambda: seed, partial_valid)
        guard()
        if base_event['status'] != 'generated' or stored != seed or cache.path(keys['head']).exists():
            raise ValueError('base publication or head miss setup failed')
        calls = []

        def fresh_head():
            value, record = generate('head', 'head-miss')
            calls.append(record)
            return value

        guard()
        restored, miss = cache.get_or_generate(keys['head'], fresh_head, partial_valid)
        guard()
        if miss['status'] != 'generated' or miss['reason'] != 'missing' or len(calls) != 1:
            raise ValueError('changed revision did not regenerate exactly once')
        # Fresh independent head regeneration AFTER the observed miss.
        oracle, oracle_run = generate('head', 'head-oracle')
        if not payload_valid(restored, oracle) or not payload_valid(seed, oracle):
            raise ValueError('historical CLI outputs differ unexpectedly')
        if calls[0]['observation']['native'] != oracle_run['observation']['native']:
            raise ValueError('head native observation changed')

        def forbidden():
            raise ValueError('valid repaired entry unexpectedly regenerated')
        guard()
        old, old_hit = cache.get_or_generate(keys['base'], forbidden, partial_valid)
        guard()
        new, new_hit = cache.get_or_generate(keys['head'], forbidden, partial_valid)
        guard()
        if old_hit['status'] != 'hit' or new_hit['status'] != 'hit' or old != seed or new != oracle:
            raise ValueError('isolated entries did not survive')
        report, manifest = unpack(oracle)
        result = dict(schema='alba-common-changed-revision-v1', sides=SIDES,
                      mcp_comparison=dict(status='ahead', ahead_by=1, changed_paths=CHANGED_PATHS),
                      observed_checkout_heads={s: detached_head(root, SIDES[s]['commit'])
                                               for s, root in roots.items()},
                      verified_blobs=snapshots, contexts=contexts, keys=keys,
                      harness_blobs=harness, base_run=base_run, head_miss_run=calls[0],
                      head_oracle_run=oracle_run, base_event=base_event, head_miss=miss,
                      base_hit=old_hit, head_hit=new_hit, head_generation_calls=len(calls),
                      independent_head_full_output_equal=True, same_physical_model=True,
                      report_sha256=digest_bytes(report), manifest_sha256=digest_bytes(manifest),
                      production_step_skipped=False, cache_acceptance_authorized=False,
                      dependency_closure_proven=False, physical_gates='OPEN')
        guard()
        if report_path is not None:
            publish_report(report_path, result, lambda phase: guard())
        return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base-root', type=Path, required=True)
    p.add_argument('--head-root', type=Path, required=True)
    p.add_argument('--report', type=Path, required=True)
    args = p.parse_args()
    result = run(args.base_root, args.head_root, args.report)
    print('Changed revision trial:', json.dumps(dict(
        heads=result['observed_checkout_heads'], keys=result['keys'],
        head_miss=result['head_miss'], head_generation_calls=result['head_generation_calls'],
        base_hit=result['base_hit']['status'], head_hit=result['head_hit']['status'],
        independent_head_full_output_equal=True, production_step_skipped=False)))


if __name__ == '__main__':
    main()
