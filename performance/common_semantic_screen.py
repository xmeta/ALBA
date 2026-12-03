"""Independent partial structural/semantic screen for common envelope v4.

No original report generator or fresh reference is used. This checks a
subset of invariants, NOT the correctness of the underlying physics,
provenance, exact parent population, or permission for production reuse.
"""
from collections import Counter
import json
import math
import re

from common_envelope_shadow import unpack
from content_cache import check_settings, digest_bytes, strict_json

VERSION = 'alba-remote-common-envelope-v4'
TIMES = (.1, .2, .5)
GRID = {(f, d, p) for f in (0., .5, 1.) for d in (0., .25, 1.)
        for p in (150., 250., 400., 600., 1000., 1100.)}
MOVES = {'corotation', 'counterrotation', 'shoulder_only', 'forearm_only'}
HEX = re.compile(r'[0-9a-f]{64}')


def require(ok):
    if not ok:
        raise ValueError('common envelope invariant rejected')


def mapping(x):
    require(type(x) is dict)
    return x


def array(x):
    require(type(x) is list)
    return x


def number(x):
    require(type(x) in (int, float) and math.isfinite(x))
    return x


def flag(x):
    require(type(x) is bool)
    return x


def digest(report):
    return digest_bytes(json.dumps(report, sort_keys=True, separators=(',', ':'),
                                   allow_nan=False).encode('utf-8'))


def open_gate(obj, *null_fields):
    mapping(obj)
    require(obj['physical_gates'] == 'OPEN')
    for field in null_fields:
        require(obj[field] is None)


def check(payload):
    report, manifest = map(strict_json, unpack(payload))
    mapping(report)
    mapping(manifest)
    check_settings(report)
    check_settings(manifest)
    require(report['study_version'] == manifest['study_version'] == VERSION)
    require(report['status'] == 'COMMON_CONDITIONAL_SCREEN_ONLY_OPEN')
    require(set(manifest) == {'study_version', 'canonical_report_sha256',
                              'drag_report_sha256', 'bearing_report_sha256', 'distal_report_sha256'})
    require(manifest['canonical_report_sha256'] == digest(report))
    for name in ('drag', 'bearing', 'distal'):
        h = manifest[name+'_report_sha256']
        require(type(h) is str and HEX.fullmatch(h) is not None)
        require(h == mapping(report[name+'_manifest'])['canonical_report_sha256'])
    open_gate(report, 'actual_installed_tension_N', 'manufacturer_working_span_limits_N',
              'actual_transmitted_envelope', 'actual_stop_fault_envelope')
    require(report['command_guard_approved'] is False)
    readiness = mapping(report['release_readiness'])
    require(readiness['hardware_motion_authorized'] is False)
    require(readiness['status'] == 'BLOCKED_MISSING_PHYSICAL_EVIDENCE')
    require(report['common_mode_hypotheses_N'] == [150., 250., 400., 600., 1000., 1100.])
    require(report['stop_time_hypotheses_s'] == list(TIMES))
    cases = report['cases']
    require(type(cases) is list and len(cases) == 48)
    identities = set()
    counts = Counter(infeasible=0, below_reference=0, equal_reference=0, above_reference=0)
    stop_counts = {t: Counter(both=0, normal_only=0, stop_only=0, neither=0) for t in TIMES}
    configured = {}
    for case in cases:
        mapping(case)
        cid = case['parent_case_id']
        require(type(cid) is str and bool(cid))
        identity = (cid, number(case['payload_kg']), number(case['T_s']))
        require(identity not in identities and identity[1] > 0 and identity[2] > 0)
        identities.add(identity)
        local = flag(case['parent_local_pass'])
        require(mapping(case['speed_scope'])['actual_validated_command_speed_bound_rad_s'] is None)
        grid = set()
        rows = case['scenarios']
        require(type(rows) is list and len(rows) == len(GRID))
        for row in rows:
            mapping(row)
            g = tuple(number(row[k]) for k in ('downstream_fraction', 'relative_drag_Nm', 'common_mode_N'))
            require(g in GRID and g not in grid)
            grid.add(g)
            p = g[2]
            open_gate(row, 'actual_proof_sufficient')
            normal = flag(row['all_moves_positive_tension'])
            connected = flag(row['cut_connected'])
            require(connected == (number(row['cut_minimum_moment_mm3']) > 0))
            bounds = mapping(row['move_bounds_Nm'])
            require(set(bounds) == MOVES)
            worst = max(number(v) for v in bounds.values())
            require(worst >= 0 and number(row['max_conditional_bound_Nm']) == worst)
            require(row['limiting_moves'] == sorted(k for k, v in bounds.items() if v == worst))
            require(normal == (number(row['min_hypothetical_span_N']) > 0))
            require(row['conditional_belt_only_reaction_N'] == (2*p if normal else None))
            require((row['conditional_ideal_support_loads'] is not None) == normal)
            margin = row['reference_margin_N']
            require((margin is not None) == normal)
            category = ('infeasible' if margin is None else 'below_reference' if number(margin) > 0
                        else 'equal_reference' if margin == 0 else 'above_reference')
            require(row['classification'] == category)
            counts[category] += 1
            stops = row['hypothetical_controlled_stops']
            require([number(mapping(s)['stop_time_s']) for s in array(stops)] == list(TIMES))
            for s in stops:
                open_gate(s, 'actual_proof_sufficient', 'actual_stop_feasible', 'actual_fault_envelope')
                require(flag(s['cut_connected']) == connected)
                taut = flag(s['conditional_positive_tension'])
                endpoint = mapping(s['positive_endpoint'])
                require(taut == (number(endpoint['low_span_N']) > 0))
                both = normal and taut
                require(both == (number(s['combined_min_hypothetical_span_N']) > 0))
                require(flag(s['combined_normal_and_stop_positive_tension']) == both)
                require(s['combined_conditional_belt_only_reaction_N'] == (2*p if both else None))
                category = 'both' if both else 'normal_only' if normal else 'stop_only' if taut else 'neither'
                require(s['combined_classification'] == category)
                stop_counts[s['stop_time_s']][category] += 1
                require(number(s['combined_max_conditional_bound_Nm']) ==
                        max(worst, number(s['conditional_torque_box_Nm'])))
                reasons = [name for name, failed in (
                    ('NORMAL_AND_STOP_POSITIVE_TENSION_NOT_ESTABLISHED', not both),
                    ('IDEAL_CUT_DISCONNECTED', not connected),
                    ('PARENT_LOCAL_SCREEN_NOT_PASSED', not local)) if failed]
                require(s['conditional_screen_exclusion_reasons'] == reasons)
                require(flag(s['conditional_screen_all_three_predicates']) == (not reasons))
                sensitivity = mapping(s['configured_speed_stop_sensitivity'])
                require(sensitivity['actual_stop_feasible'] is None and sensitivity['actual_fault_envelope'] is None)
                require(sensitivity['scope'] == 'CONFIGURED_SPEED_HYPOTHESIS_NOT_VALIDATED')
                positive = flag(sensitivity['conditional_positive_tension'])
                low = number(sensitivity['min_hypothetical_span_N'])
                high = number(sensitivity['max_hypothetical_span_N'])
                boundary = number(sensitivity['strict_mean_lower_boundary_N'])
                require(positive == (low > 0) and low <= high and boundary >= 0)
                configured.setdefault((identity[1], s['stop_time_s'], p), []).append(
                    (cid, g, connected, local, not reasons, positive, low, high, boundary))
        require(grid == GRID)
    require(report['classification_counts'] == dict(counts))
    require(report['combined_stop_classification_counts'] ==
            [dict(stop_time_s=t, counts=dict(stop_counts[t])) for t in TIMES])
    summaries = array(report['conditional_screen_summary'])
    require([number(mapping(s)['stop_time_s']) for s in summaries] == list(TIMES))
    for s in summaries:
        require(s['hardware_qualified_parent_ids'] == [])
        require(s['both_tension_count'] == stop_counts[s['stop_time_s']]['both'])
    seen = set()
    for s in array(report['configured_speed_summary']):
        open_gate(s, 'actual_stop_feasible')
        key = tuple(number(s[k]) for k in ('payload_kg', 'stop_time_s', 'common_mode_N'))
        require(key in configured and key not in seen)
        seen.add(key)
        records = configured[key]
        good = [r for r in records if r[5]]
        worst = max(r[8] for r in records)
        require(number(s['scenario_count']) == len(records))
        require(number(s['positive_tension_count']) == len(good))
        require(number(s['not_positive_tension_count']) == len(records) - len(good))
        require(number(s['worst_strict_mean_lower_boundary_N']) == worst)
        require(number(s['min_hypothetical_span_N']) == min(r[6] for r in records))
        require(number(s['max_hypothetical_span_N']) == max(r[7] for r in records))
        require(s['limiting_scenarios'] == [
            dict(parent_case_id=r[0], downstream_fraction=r[1][0], relative_drag_Nm=r[1][1])
            for r in records if r[8] == worst])
        require(s['positive_tension_cut_local_cross_tab'] == [
            dict(cut_connected=k, parent_local_pass=l,
                 scenario_count=sum(r[2] == k and r[3] == l for r in good))
            for k in (False, True) for l in (False, True)])
        require(number(s['benchmark_three_predicates_and_configured_stop_positive_count']) ==
                sum(r[4] for r in good))
    require(seen == set(configured))


def partial_valid(payload):
    """Reject malformed or inconsistent bytes; acceptance is shadow-only."""
    try:
        check(payload)
    except (ValueError, TypeError, KeyError, IndexError, OverflowError, RecursionError):
        return False
    return True
