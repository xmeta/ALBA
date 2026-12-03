"""Conservative interval and observed-scenario comparisons for one profile.

Inputs are caller-validated evidence claims, not proof of bounds or hardware
approval. Evidence levels must match exactly; no ordinal quality is assumed.
"""
import math
from fractions import Fraction

FEASIBLE = 'feasible'
UNKNOWN = 'unknown'
INFEASIBLE = 'infeasible'
STATES = (FEASIBLE, UNKNOWN, INFEASIBLE)
ISSUE_GROUPS = tuple(str(i) for i in range(1, 10))


def _number(x):
    return type(x) is int or (type(x) is float and math.isfinite(x))


def _directions(objectives):
    if not objectives or any(d not in ('min', 'max') for d in objectives.values()):
        raise ValueError('invalid objectives')


def _bounds(values, objectives):
    if set(values) - set(objectives):
        raise ValueError('unexpected objective')
    result = {}
    for k, d in objectives.items():
        v = values.get(k)
        if v is None:
            result[k] = None
            continue
        if not isinstance(v, (list, tuple)) or len(v) != 2:
            raise ValueError('invalid interval: ' + k)
        lo, hi = v
        if not _number(lo) or not _number(hi) or lo > hi:
            raise ValueError('invalid interval: ' + k)
        result[k] = (lo, hi) if d == 'min' else (-hi, -lo)
    return result


def _relation(a, b):
    if any(v is None for v in (*a.values(), *b.values())):
        return 'unknown'
    if all(a[k][1] <= b[k][0] for k in a) and any(a[k][1] < b[k][0] for k in a):
        return 'certain_dominance'
    if any(a[k][0] > b[k][1] for k in a) or all(
        a[k][0] == a[k][1] == b[k][0] == b[k][1] for k in a
    ):
        return 'cannot_dominate'
    return 'unknown'


def objective_relation(a, b, objectives):
    """Objective-only relation for guaranteed intervals, independent of eligibility."""
    _directions(objectives)
    return _relation(_bounds(a, objectives), _bounds(b, objectives))


def _validate(profile, candidates):
    objectives = profile['objectives']
    _directions(objectives)
    if not isinstance(profile['id'], str) or not profile['id'] or not isinstance(profile['evidence_level'], str) or not profile['evidence_level']:
        raise ValueError('invalid profile identity')
    ids = set()
    rows = []
    for c in candidates:
        cid = c['id']
        if not isinstance(cid, str) or not cid or cid in ids:
            raise ValueError('invalid or duplicate candidate ID')
        ids.add(cid)
        if c['profile'] != profile['id']:
            raise ValueError('incompatible profile')
        if not isinstance(c['evidence_level'], str) or not c['evidence_level']:
            raise ValueError('invalid evidence level')
        if c['feasibility'] not in STATES:
            raise ValueError('invalid feasibility')
        gates = c['physical_issue_groups']
        if set(gates) != set(ISSUE_GROUPS) or any(v not in ('OPEN', 'PASS', 'FAIL') for v in gates.values()):
            raise ValueError('invalid physical issue groups')
        state = INFEASIBLE if 'FAIL' in gates.values() else c['feasibility']
        bounds = _bounds(c['intervals'], objectives)
        # An observed contradiction in the same comparison contract must
        # never serve as a dominance or coverage witness. A domain-infeasible
        # candidate may still be feasible at particular observations.
        scenarios = c.get('scenarios', {})
        if not isinstance(scenarios, dict):
            raise ValueError('invalid scenarios')
        for sid, record in scenarios.items():
            if not isinstance(sid, str) or not sid or record['feasibility'] not in STATES:
                raise ValueError('invalid scenario identity or feasibility')
            if state == FEASIBLE and record['feasibility'] == INFEASIBLE:
                raise ValueError('domain feasibility contradicts observed scenario')
            metrics = record['metrics']
            if set(metrics) - set(objectives):
                raise ValueError('unexpected scenario objective')
            for k, value in metrics.items():
                if value is None:
                    continue
                if not _number(value):
                    raise ValueError('invalid scenario objective')
                normalized = value if objectives[k] == 'min' else -value
                if bounds[k] is not None and not bounds[k][0] <= normalized <= bounds[k][1]:
                    raise ValueError('scenario outside guaranteed interval: ' + k)
        rows.append((c, state, bounds))
    return sorted(rows, key=lambda r: r[0]['id'])


def _compatible(profile, c):
    return c['evidence_level'] == profile['evidence_level']


def rank(profile, candidates):
    """Classify proven feasible candidates; unknown competitors cannot eliminate."""
    rows = _validate(profile, candidates)
    result = dict(proven_nondominated_ids=[], certainly_dominated_ids=[],
                  unresolved_ids=[], infeasible_ids=[], feasible_ids=[],
                  unknown_feasibility_ids=[], dominated_by={}, witnesses={},
                  unresolved_competitors={}, release_authority=False)
    for c, state, bounds in rows:
        cid = c['id']
        if state == INFEASIBLE:
            result['infeasible_ids'].append(cid)
            continue
        if state == UNKNOWN:
            result['unknown_feasibility_ids'].append(cid)
        else:
            result['feasible_ids'].append(cid)
        if state != FEASIBLE or not _compatible(profile, c) or None in bounds.values():
            result['unresolved_ids'].append(cid)
            continue
        witnesses, blockers = [], []
        for other, other_state, ob in rows:
            oid = other['id']
            if oid == cid or other_state == INFEASIBLE:
                continue
            relation = _relation(ob, bounds) if _compatible(profile, other) else 'unknown'
            if relation == 'certain_dominance' and other_state == FEASIBLE:
                witnesses.append(oid)
                result['witnesses'].setdefault(cid, []).append(dict(
                    id=oid, normalized_witness_bounds=ob,
                    normalized_target_bounds=bounds,
                    strict_axes=sorted(k for k in bounds if ob[k][1] < bounds[k][0]),
                    evidence_level=other['evidence_level']))
            elif relation != 'cannot_dominate':
                blockers.append(oid)
        if witnesses:
            result['certainly_dominated_ids'].append(cid)
            result['dominated_by'][cid] = witnesses
        elif blockers:
            result['unresolved_ids'].append(cid)
            result['unresolved_competitors'][cid] = blockers
        else:
            result['proven_nondominated_ids'].append(cid)
    return result


def scenario_fronts(profile, candidates, scenario_ids):
    """Conditional exact fronts over all declared observed scenarios, including empty."""
    rows = _validate(profile, candidates)
    ids = list(scenario_ids)
    if not ids or any(not isinstance(i, str) or not i for i in ids) or len(set(ids)) != len(ids):
        raise ValueError('invalid scenario IDs')
    for c, _, _ in rows:
        if set(c.get('scenarios', {})) - set(ids):
            raise ValueError('undeclared scenario')
    reports = {}
    for sid in sorted(ids):
        eligible, unknown, infeasible, missing, incompatible = {}, [], [], [], []
        for c, _, _ in rows:
            cid = c['id']
            record = c.get('scenarios', {}).get(sid)
            state = UNKNOWN if record is None else record['feasibility']
            if state not in STATES:
                raise ValueError('invalid scenario feasibility')
            metrics = {} if record is None else record['metrics']
            if set(metrics) - set(profile['objectives']):
                raise ValueError('unexpected scenario objective')
            if any(v is not None and not _number(v) for v in metrics.values()):
                raise ValueError('invalid scenario objective')
            if 'FAIL' in c['physical_issue_groups'].values() or state == INFEASIBLE:
                infeasible.append(cid)
            elif state == UNKNOWN:
                unknown.append(cid)
            elif not _compatible(profile, c):
                incompatible.append(cid)
            elif any(metrics.get(k) is None for k in profile['objectives']):
                missing.append(cid)
            else:
                eligible[cid] = {k: (metrics[k], metrics[k]) if d == 'min' else (-metrics[k], -metrics[k])
                                 for k, d in profile['objectives'].items()}
        witnesses = {cid: sorted(oid for oid, ob in eligible.items()
                                 if oid != cid and _relation(ob, b) == 'certain_dominance')
                     for cid, b in eligible.items()}
        reports[sid] = dict(front_ids=sorted(cid for cid, w in witnesses.items() if not w),
                            eligible_ids=sorted(eligible), unknown_ids=unknown,
                            infeasible_ids=infeasible, missing_objective_ids=missing,
                            incompatible_evidence_ids=incompatible,
                            dominated_by={cid: w for cid, w in witnesses.items() if w},
                            complete_observed_feasible_set=not (unknown or missing or incompatible))
    fronts = [set(r['front_ids']) for r in reports.values()]
    return dict(scenarios=reports, intersection_ids=sorted(set.intersection(*fronts)),
                union_ids=sorted(set.union(*fronts)), scenario_count=len(ids),
                appearances={c['id']: sum(c['id'] in f for f in fronts) for c, _, _ in rows},
                full_domain_guarantee=False, release_authority=False)


def coverage(profile, previous, new, delta):
    """Engineering coverage only; no stopping authority or proof of optimality."""
    old = _validate(profile, previous)
    fresh = _validate(profile, new)
    if {c['id'] for c, _, _ in old} & {c['id'] for c, _, _ in fresh}:
        raise ValueError('overlapping previous/new IDs')
    objectives = profile['objectives']
    if set(delta) - set(objectives):
        raise ValueError('unexpected delta')
    if any(v is not None and (not _number(v) or v < 0) for v in delta.values()):
        raise ValueError('invalid delta')
    known_delta = all(delta.get(k) is not None for k in objectives)
    witnesses = {}
    unresolved = []
    for c, state, bounds in fresh:
        cid = c['id']
        matches = []
        if known_delta and state == FEASIBLE and _compatible(profile, c) and None not in bounds.values():
            for p, ps, pb in old:
                if ps == FEASIBLE and _compatible(profile, p) and None not in pb.values() and all(
                    Fraction(pb[k][1]) - Fraction(bounds[k][0]) <= Fraction(delta[k]) for k in objectives
                ):
                    matches.append(p['id'])
        if matches:
            witnesses[cid] = matches
        else:
            unresolved.append(cid)
    return dict(covered_by=witnesses, unresolved_ids=unresolved,
                all_covered=bool(fresh) and not unresolved,
                stopping_authority=False, release_authority=False)
