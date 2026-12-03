"""Finite, shared assumption scenarios; never installed-performance bounds.

The full 792-row universe is re-evaluated with the existing exact bitset
ranking. Robust interval witnesses are additionally evaluated for the four
CAD seeds, for this *finite hypothetical domain only*. Physical and cost
qualification remain unknown in the independent installed-system contract.
"""
import itertools
import math
from tcp_compliance_reference import (MODULI, COUPLING, SPRINGS, LOAD,
                                      geometry, evaluate)
from integrated_design_intake import OBJECTIVES, COUNTS, VERSION
from evidence_contract import digest
from pareto import rank, ISSUE_GROUPS
from robust_pareto import rank as interval_rank, scenario_fronts

AXIS = 'max_sampled_static_TCP_displacement_mm'
OBJECTIVES_WITH_COMPLIANCE = {**OBJECTIVES, AXIS: 'min'}


def scenarios(intake, integrated, packages):
    if intake['study_version'] != VERSION or intake['physical_gates'] != 'OPEN':
        raise ValueError('unexpected intake')
    candidates = intake['candidates']
    by = {c['id']: c for c in candidates}
    if len(by) != len(candidates) or len(by) != sum(COUNTS.values()):
        raise ValueError('candidate population')
    parents = [r for r in integrated['cases']
               if r['architecture']=='cross' and r['design_id']!='control']
    gs = {(r['case_id'], r['design_id']):r for r in parents}
    if len(gs)!=len(parents) or set(gs)!={tuple(c['source_identity'][:2]) for c in candidates}:
        raise ValueError('parent coverage')
    if any(c['actual_metrics'][k] is not None for c in candidates for k in c['actual_metrics']):
        raise ValueError('installed metrics unexpectedly present')
    seed_ids = [p['candidate_id'] for p in packages]
    if len(seed_ids)!=4 or len(set(seed_ids))!=4 or not set(seed_ids)<=set(by):
        raise ValueError('seed coverage')
    if {by[i]['architecture'] for i in seed_ids}!=set(COUNTS):
        raise ValueError('seed architecture coverage')
    model_profile = dict(id='finite-assumed-compliance-v1',
                         objectives=OBJECTIVES_WITH_COMPLIANCE,
                         evidence_level='CALCULATION_WITH_ASSUMED_E_AND_K')
    rows = {i:dict(id=i, profile=model_profile['id'], evidence_level=model_profile['evidence_level'],
                   feasibility='feasible', intervals={}, scenarios={},
                   physical_issue_groups={k:'OPEN' for k in ISSUE_GROUPS})
            for i in seed_ids}
    reports = []
    for E, mode, K in itertools.product(MODULI, COUPLING, SPRINGS):
        sid = f'{E:g}:{mode}:{K:g}'
        values = {key:evaluate(geometry(p,mode),E,(K,K),'relative')
                  ['max_sampled_point_force_displacement_reference_mm'] for key,p in gs.items()}
        if any(not math.isfinite(v) or v<=0 for v in values.values()):
            raise ValueError('invalid displacement')
        profile = dict(id=sid, objectives=OBJECTIVES_WITH_COMPLIANCE,screens=[])
        cohort = [dict(id=c['id'],profile=sid,screens={},
                       metrics={**c['modeled_metrics'],AXIS:values[tuple(c['source_identity'][:2])]},
                       physical_issue_groups={k:'OPEN' for k in ISSUE_GROUPS})
                  for c in candidates]
        r = rank(profile,cohort)
        if r['eligible_count']!=len(candidates) or r['excluded']:
            raise ValueError('missing numerical scenario')
        # Preserve a reproducible full-witness digest without repeating a
        # potentially large quadratic list in every derived artifact.
        reports.append(dict(id=sid,assumed_E_Pa=E,coupling=mode,assumed_relative_joint_K_Nm_rad=K,
                            point_force_N=LOAD,candidate_count=len(cohort),
                            front_ids=r['conditional_front_ids'],
                            complete_ranking_sha256=digest(r),
                            metrics_sha256=digest(cohort),
                            min_displacement_mm=min(values.values()),max_displacement_mm=max(values.values()),
                            parent_displacements=[dict(source_identity=list(k),displacement_mm=v)
                                                  for k,v in sorted(values.items())]))
        for c in cohort:
            if c['id'] in rows:
                rows[c['id']]['scenarios'][sid]=dict(feasibility='feasible',metrics=c['metrics'])
    for row in rows.values():
        row['intervals']={k:[min(s['metrics'][k] for s in row['scenarios'].values()),
                              max(s['metrics'][k] for s in row['scenarios'].values())]
                          for k in model_profile['objectives']}
    ids=[r['id'] for r in reports]
    sets=[set(r['front_ids']) for r in reports]
    return dict(scope='finite hypothetical calculation domain only; feasible means numerical model evaluable',
                evidence_class='CALCULATION_WITH_ASSUMPTIONS',source_integrated_sha256=digest(integrated),
                profile=model_profile,all_candidate_count=len(candidates),scenario_count=len(ids),
                all_candidate_scenarios=reports,
                all_candidate_front_union_ids=sorted(set.union(*sets)),
                all_candidate_front_intersection_ids=sorted(set.intersection(*sets)),
                seed_comparison_rows=list(rows.values()),
                seed_scenario_fronts=scenario_fronts(model_profile,list(rows.values()),ids),
                seed_finite_interval_ranking=interval_rank(model_profile,list(rows.values())),
                cost_interval_JPY=None,physical_feasibility='unknown',actual_installed_front_ids=[],
                release_authority=False,
                limitations=['Finite E/K and tube coupling assumptions are not material certificates or actual stiffness bounds.',
                             'Point force displacement is not dynamic TCP error; actual drive compliance omitted.',
                             'No interval conclusion for any installed system or cost; no candidate excluded from future comparison.'])
