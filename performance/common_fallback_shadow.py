"""Shadow-only real CLI fallback trial on the pinned #117 base revision.

The reference is independently regenerated before testing; this is NOT a
cheap semantic validator and never authorizes production cache acceptance.
Each fault has an isolated local CAS and must invoke the real worker once.
"""
import argparse
import json
from pathlib import Path
import tempfile
import time

from common_envelope_shadow import (
    ROOT, context, environment, pack, unpack, payload_valid,
)
from common_revision_shadow import FIXTURE, blob_sha, generate, verify_snapshot
from content_cache import ContentCache, cache_key, digest_bytes, strict_json

FAULTS = ('missing', 'corrupt', 'semantic_mismatch')


def wrong_payload(reference):
    report, manifest = map(strict_json, unpack(reference))
    if report['command_guard_approved'] is not False:
        raise ValueError('expected unapproved reference')
    report['command_guard_approved'] = True
    manifest['canonical_report_sha256'] = digest_bytes(
        json.dumps(report, sort_keys=True, separators=(',', ':'),
                   allow_nan=False).encode('utf-8'))
    return pack(json.dumps(report, allow_nan=False).encode('utf-8'),
                json.dumps(manifest, allow_nan=False).encode('utf-8'))


def exercise(cache, key, reference, fault, fresh):
    """Inject a fault, require one real regeneration and a subsequent hit."""
    if fault not in FAULTS:
        raise ValueError('unknown fault')
    if cache.path(key).exists():
        raise ValueError('case requires empty isolated cache')
    validate = lambda p: payload_valid(p, reference)
    if fault != 'missing':
        seed = reference if fault == 'corrupt' else wrong_payload(reference)
        # Intentionally accept test-only poisoned bytes for CAS publication.
        # No production caller uses this validator.
        _, event = cache.get_or_generate(key, lambda: seed, lambda p: p == seed)
        if event['status'] != 'generated' or cache._read(key) != seed:
            raise ValueError('fault fixture publication failed')
        if fault == 'corrupt':
            raw = cache.path(key).read_bytes()
            cache.path(key).write_bytes(raw[:-1])
            try:
                cache._read(key)
            except ValueError:
                pass
            else:
                raise ValueError('corrupt fixture unexpectedly readable')
        elif validate(seed) or seed == reference:
            raise ValueError('semantic fixture unexpectedly accepted')
    calls = []
    def regenerate():
        output, record = fresh()
        calls.append(record)
        return output

    started = time.perf_counter()
    restored, event = cache.get_or_generate(key, regenerate, validate)
    elapsed = time.perf_counter() - started
    expected_reason = 'missing' if fault == 'missing' else 'invalid_or_unreadable'
    if (event['status'] != 'generated' or event['reason'] != expected_reason
            or len(calls) != 1 or restored != reference
            or cache._read(key) != reference):
        raise ValueError('actual fallback failed: ' + fault)

    def forbidden():
        raise ValueError('repaired entry unexpectedly regenerated')
    warm, hit = cache.get_or_generate(key, forbidden, validate)
    if hit['status'] != 'hit' or warm != reference:
        raise ValueError('repaired entry did not hit')
    return dict(fault=fault, fallback_event=event, worker=calls[0],
                generation_calls=len(calls), fallback_wall_seconds=elapsed,
                repaired_hit=hit, full_output_equal=True)


def run(root):
    root = root.resolve()
    if root == ROOT or root.is_relative_to(ROOT) or ROOT.is_relative_to(root):
        raise ValueError('historical root must be separate from harness')
    fixture = strict_json(FIXTURE.read_bytes())
    blobs = verify_snapshot(root, fixture, 'base')
    for path in ('performance/common_envelope_shadow.py', 'performance/content_cache.py'):
        if blob_sha(ROOT/path) != blobs[path]:
            raise ValueError('harness/worker contract mismatch: ' + path)
    env = environment()
    ctx = context(root, env)
    key = cache_key(**ctx)
    with tempfile.TemporaryDirectory(prefix='alba-common-fallback-') as tmp:
        directory = Path(tmp)
        reference, baseline = generate(root, directory/'reference', env, ctx, fixture, 'base')
        cases = []
        for fault in FAULTS:
            def fresh():
                output, record = generate(root, directory/(fault+'-worker'),
                                          env, ctx, fixture, 'base')
                if record['observation']['native'] != baseline['observation']['native']:
                    raise ValueError('native inventory mismatch')
                return output, record
            cases.append(exercise(ContentCache(directory/(fault+'-cas')),
                                  key, reference, fault, fresh))
        verify_snapshot(root, fixture, 'base')
        if context(root, environment()) != ctx:
            raise ValueError('context changed before result')
    report, manifest = unpack(reference)
    return dict(schema='alba-common-fallback-shadow-v1',
                fixture_commit=fixture['base']['commit'], verified_blobs=blobs,
                input_context=ctx, input_key=key, reference=baseline,
                cases=cases, report_sha256=digest_bytes(report),
                manifest_sha256=digest_bytes(manifest),
                production_step_skipped=False, cache_acceptance_authorized=False,
                dependency_closure_proven=False, physical_gates='OPEN')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    result = run(args.root)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print('Common envelope fallback shadow:', json.dumps(dict(
        fixture_commit=result['fixture_commit'], input_key=result['input_key'],
        cases=[dict(fault=c['fault'], event=c['fallback_event']['status'],
                    reason=c['fallback_event']['reason'],
                    generation_calls=c['generation_calls'],
                    seconds=c['fallback_wall_seconds'],
                    full_output_equal=c['full_output_equal'],
                    repaired_hit=c['repaired_hit']['status']) for c in result['cases']],
        production_step_skipped=False)))


if __name__ == '__main__':
    main()
