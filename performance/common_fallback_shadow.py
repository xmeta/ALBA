"""Shadow-only real CLI fallback trial on the pinned #117 base revision.

The reference is independently regenerated before testing for comparison.
The partial semantic validator never reads it; production acceptance is prohibited.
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
from common_semantic_screen import partial_valid
from content_cache import ContentCache, atomic_bytes, cache_key, digest_bytes, strict_json

FAULTS = ('missing', 'corrupt', 'semantic_mismatch', 'wrong_container_type')


def wrong_payload(reference, fault='semantic_mismatch'):
    report, manifest = map(strict_json, unpack(reference))
    if report['command_guard_approved'] is not False:
        raise ValueError('expected unapproved reference')
    if fault == 'semantic_mismatch':
        report['command_guard_approved'] = True
    elif fault == 'wrong_container_type':
        # Exact P1 reproducer: valid move names, but a list not a map.
        row = report['cases'][0]['scenarios'][0]
        row['move_bounds_Nm'] = sorted(row['move_bounds_Nm'])
    else:
        raise ValueError('unsupported poison fault')
    manifest['canonical_report_sha256'] = digest_bytes(
        json.dumps(report, sort_keys=True, separators=(',', ':'),
                   allow_nan=False).encode('utf-8'))
    return pack(json.dumps(report, allow_nan=False).encode('utf-8'),
                json.dumps(manifest, allow_nan=False).encode('utf-8'))


def checked(guard, phase, operation):
    """Fail closed if the declared context changes at an operation boundary."""
    guard(phase + ':before')
    try:
        return operation()
    finally:
        guard(phase + ':after')


def exercise(cache, key, reference, fault, fresh, guard, validator=None):
    """Inject a fault, require one real regeneration and a subsequent hit."""
    if fault not in FAULTS:
        raise ValueError('unknown fault')
    def guarded(phase, operation):
        return checked(guard, fault + ':' + phase, operation)

    if guarded('empty-check', lambda: cache.path(key).exists()):
        raise ValueError('case requires empty isolated cache')
    validate = validator if validator is not None else lambda p: payload_valid(p, reference)
    if fault != 'missing':
        seed = reference if fault == 'corrupt' else wrong_payload(reference, fault)
        # Intentionally accept test-only poisoned bytes for CAS publication.
        # No production caller uses this validator.
        _, event = guarded('fixture-publish',
                           lambda: cache.get_or_generate(key, lambda: seed, lambda p: p == seed))
        if event['status'] != 'generated' or guarded('fixture-read', lambda: cache._read(key)) != seed:
            raise ValueError('fault fixture publication failed')
        if fault == 'corrupt':
            raw = guarded('fault-read', lambda: cache.path(key).read_bytes())
            guarded('fault-write', lambda: cache.path(key).write_bytes(raw[:-1]))
            # Do not catch a guard rejection as an expected corrupt read.
            guard(fault + ':corrupt-read:before')
            try:
                cache._read(key)
            except ValueError:
                pass
            else:
                raise ValueError('corrupt fixture unexpectedly readable')
            finally:
                guard(fault + ':corrupt-read:after')
        elif validate(seed) or seed == reference:
            raise ValueError('semantic fixture unexpectedly accepted')
    calls = []
    def regenerate():
        output, record = fresh()
        calls.append(record)
        return output

    guard(fault + ':fallback:before')
    started = time.perf_counter()
    try:
        restored, event = cache.get_or_generate(key, regenerate, validate)
    finally:
        elapsed = time.perf_counter() - started
        guard(fault + ':fallback:after')
    expected_reason = 'missing' if fault == 'missing' else 'invalid_or_unreadable'
    if (event['status'] != 'generated' or event['reason'] != expected_reason
            or len(calls) != 1 or restored != reference
            or guarded('repair-read', lambda: cache._read(key)) != reference):
        raise ValueError('actual fallback failed: ' + fault)

    def forbidden():
        raise ValueError('repaired entry unexpectedly regenerated')
    warm, hit = guarded('warm-hit', lambda: cache.get_or_generate(key, forbidden, validate))
    if hit['status'] != 'hit' or warm != reference:
        raise ValueError('repaired entry did not hit')
    return dict(fault=fault, fallback_event=event, worker=calls[0],
                generation_calls=len(calls), fallback_wall_seconds=elapsed,
                repaired_hit=hit, full_output_equal=True)


def semantic_negatives(reference):
    """Recompute report digest on each poison; test beyond storage integrity."""
    outcomes = {}
    for name in ('command_guard', 'duplicate_case', 'wrong_count', 'nested_gate',
                 'wrong_container_type', 'stop_endpoint', 'combined_span',
                 'missing_configured_summary', 'configured_count'):
        report, manifest = map(strict_json, unpack(reference))
        if name == 'command_guard':
            report['command_guard_approved'] = True
        elif name == 'duplicate_case':
            report['cases'][1] = report['cases'][0]
        elif name == 'wrong_count':
            report['classification_counts']['infeasible'] += 1
        elif name == 'missing_configured_summary':
            report['configured_speed_summary'] = []
        elif name == 'configured_count':
            report['configured_speed_summary'][0]['scenario_count'] += 1
        else:
            row = report['cases'][0]['scenarios'][0]
            stop = row['hypothetical_controlled_stops'][0]
            if name == 'nested_gate':
                stop['physical_gates'] = 'PASS'
            elif name == 'wrong_container_type':
                row['move_bounds_Nm'] = sorted(row['move_bounds_Nm'])
            elif name == 'stop_endpoint':
                stop['positive_endpoint']['low_span_N'] = -1 if stop['conditional_positive_tension'] else 1
            elif name == 'combined_span':
                stop['combined_min_hypothetical_span_N'] = -1 if stop['combined_normal_and_stop_positive_tension'] else 1
        manifest['canonical_report_sha256'] = digest_bytes(
            json.dumps(report, sort_keys=True, separators=(',', ':'),
                       allow_nan=False).encode('utf-8'))
        poisoned = pack(json.dumps(report, allow_nan=False).encode('utf-8'),
                        json.dumps(manifest, allow_nan=False).encode('utf-8'))
        if partial_valid(poisoned):
            raise ValueError('partial validator accepted poison: ' + name)
        outcomes[name] = 'rejected'
    return outcomes


def run(root, report_path=None):
    root = root.resolve()
    if root == ROOT or root.is_relative_to(ROOT) or ROOT.is_relative_to(root):
        raise ValueError('historical root must be separate from harness')
    fixture_bytes = FIXTURE.read_bytes()
    fixture = strict_json(fixture_bytes)
    blobs = verify_snapshot(root, fixture, 'base')
    for path in ('performance/common_envelope_shadow.py', 'performance/content_cache.py'):
        if blob_sha(ROOT/path) != blobs[path]:
            raise ValueError('harness/worker contract mismatch: ' + path)
    env = environment()
    ctx = context(root, env)
    key = cache_key(**ctx)
    guard_checks = []
    validator_path = ROOT/'performance/common_semantic_screen.py'
    validator_blob = blob_sha(validator_path)

    def guard(phase):
        verify_snapshot(root, fixture, 'base')
        if FIXTURE.read_bytes() != fixture_bytes:
            raise ValueError('fixture changed during ' + phase)
        for path in ('performance/common_envelope_shadow.py', 'performance/content_cache.py'):
            if blob_sha(ROOT/path) != blobs[path]:
                raise ValueError('harness/worker contract changed during ' + phase)
        if blob_sha(validator_path) != validator_blob:
            raise ValueError('validator changed during ' + phase)
        if context(root, environment()) != ctx:
            raise ValueError('context changed during ' + phase)
        guard_checks.append(phase)

    guard('reference:before')
    with tempfile.TemporaryDirectory(prefix='alba-common-fallback-') as tmp:
        directory = Path(tmp)
        reference, baseline = generate(root, directory/'reference', env, ctx, fixture, 'base')
        guard('reference:after')
        guard('partial-validation:before')
        started = time.perf_counter()
        accepted = partial_valid(reference)
        validation_seconds = time.perf_counter() - started
        if not accepted:
            raise ValueError('partial validator rejected actual reference')
        negatives = semantic_negatives(reference)
        guard('partial-validation:after')
        cases = []
        for fault in FAULTS:
            def fresh():
                output, record = generate(root, directory/(fault+'-worker'),
                                          env, ctx, fixture, 'base')
                if record['observation']['native'] != baseline['observation']['native']:
                    raise ValueError('native inventory mismatch')
                return output, record
            cases.append(exercise(ContentCache(directory/(fault+'-cas')),
                                  key, reference, fault, fresh, guard, partial_valid))
        guard('cases:complete')
    report, manifest = unpack(reference)
    guard('result:before')
    result = dict(schema='alba-common-fallback-shadow-v4',
                fixture_commit=fixture['base']['commit'], verified_blobs=blobs,
                input_context=ctx, input_key=key, reference=baseline,
                cases=cases, report_sha256=digest_bytes(report),
                manifest_sha256=digest_bytes(manifest),
                production_step_skipped=False, cache_acceptance_authorized=False,
                dependency_closure_proven=False, physical_gates='OPEN',
                context_guard_checks=list(guard_checks),
                validator_blob=validator_blob, partial_validation_seconds=validation_seconds,
                partial_validation_negatives=negatives,
                validator_uses_fresh_reference=False, validator_proves_physics=False)
    if report_path is not None:
        publish_report(report_path, result, guard)
    return result


def publish_report(path, result, guard):
    path = Path(path)
    try:
        path.lstat()
    except FileNotFoundError:
        pass
    else:
        raise ValueError('report destination must be fresh')
    raw = json.dumps(result, indent=2, allow_nan=False).encode('utf-8') + b'\n'
    guard('publication:before')
    atomic_bytes(path, raw)
    try:
        guard('publication:after')
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    result = run(args.root, args.report)
    print('Common envelope fallback shadow:', json.dumps(dict(
        fixture_commit=result['fixture_commit'], input_key=result['input_key'],
        cases=[dict(fault=c['fault'], event=c['fallback_event']['status'],
                    reason=c['fallback_event']['reason'],
                    generation_calls=c['generation_calls'],
                    seconds=c['fallback_wall_seconds'],
                    full_output_equal=c['full_output_equal'],
                    repaired_hit=c['repaired_hit']['status']) for c in result['cases']],
        partial_validation_seconds=result['partial_validation_seconds'],
        partial_validation_negatives=result['partial_validation_negatives'],
        production_step_skipped=False)))


if __name__ == '__main__':
    main()
