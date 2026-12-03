"""Follow-up geometry studies and common conservative comparison contract."""
import copy
from pathlib import Path
from assembly_route_refinement import generate as cable
from assembly_belt_hold_refinement import generate as belt
from assembly_spur_outboard import generate as spur
from assembly_ilm_bridge import generate as ilm
from assembly_improved_comparison import require
from evidence_contract import digest
from robust_pareto import rank, ISSUE_GROUPS


def compare(report,intake,studies):
    baseline=report['next_design_studies']['comparison']
    objectives=baseline['profile']['objectives']
    population={c['id']:[c['modeled_metrics']] for c in intake['candidates']}
    require(len(population)==len(intake['candidates']),'duplicate baseline')
    for cid,r in report['improved_comparison']['ledger'].items():
        if cid in population: continue
        population[cid]=[s['common_modeled_metrics'] for s in r['model_scenarios']
            if s['model'].get('rotor_partition_check',{}).get('necessary_condition_met',True)]
    for cid,r in baseline['studies'].items():
        require(cid not in population and r['parent_candidate_id'] in population,'baseline study lineage')
        population[cid]=r['observations']
    require(len(population)==baseline['candidate_count'] and
            sum(len(v) for v in population.values())==baseline['observation_count'],'baseline population mismatch')
    old_ids=set(population); new={}
    for family,rows in studies.items():
        for r in rows['layouts']:
            cid=r['candidate_id']; parent=r['parent_candidate_id']
            require(cid not in population and parent in old_ids and
                    r['physical_gates']=='OPEN' and r['hardware_motion_authorized'] is False and
                    r['actual_feasibility']=='unknown','followup lineage or scope')
            # ILM gross stock sensitivity extends the existing finite
            # mechanical hypothesis. Other families have unclosed lock,
            # adjuster, or fastener mass, so retain their conditional
            # observations but do not assign finite ranking intervals.
            observations=[c['after_common'] for c in r['cases']] if family=='ilm' else []
            require(all(set(v)==set(objectives) for v in observations),'objective scope')
            population[cid]=observations
            new[cid]=dict(parent_candidate_id=parent,architecture=family,
                observations=observations,actual_feasibility='unknown',
                stock_only_observations=[c['stock_only_common_metrics'] for c in r.get('cases',[])
                                         if 'stock_only_common_metrics' in c]+
                    ([r['stock_only_common_metrics']] if 'stock_only_common_metrics' in r else []),
                source_digest=digest(r),missing_evidence=['Actual full mass, fit, structure, capacity, thermal/precision, retention, cost and 14 physical gates'])
    def rows(profile,installed):
        return [dict(id=cid,profile=profile['id'],evidence_level=profile['evidence_level'],
            feasibility='unknown' if installed or not vals else 'feasible',
            intervals={k:None if installed or not vals else [min(v[k] for v in vals),max(v[k] for v in vals)]
                       for k in profile['objectives']},physical_issue_groups={i:'OPEN' for i in ISSUE_GROUPS})
            for cid,vals in sorted(population.items())]
    profile=dict(baseline['profile'],id='followup-finite-mechanical-v1')
    installed=dict(baseline['installed_profile'],id='followup-installed-v1')
    data=rows(profile,False); result=rank(profile,data); installed_rank=rank(installed,rows(installed,True))
    return dict(profile=profile,baseline_count=len(old_ids),new_design_count=len(new),
        candidate_count=len(population),observation_count=sum(len(v) for v in population.values()),
        studies=new,input_sha256=digest(data),complete_ranking_sha256=digest(result),
        ranking={k:v for k,v in result.items() if k not in ('witnesses','dominated_by','unresolved_competitors')},
        one_dominance_witness={k:v[0] for k,v in result['witnesses'].items()},
        installed_profile=installed,installed_ranking=installed_rank,
        scope='Finite conditional stock hypotheses; no actual safety qualification. Unknown competitors retained.',
        release_authority=False)


def generate(report,sources,directory,intake):
    directory=Path(directory)
    out=dict(cable=cable(report,directory/'cable'),
        belt=belt(report,sources,directory/'belt'),
        spur=spur(report,sources,directory/'spur'),
        ilm=ilm(report,sources,directory/'ilm'))
    old=report['next_design_studies']['comparison']['studies']
    detail=report['detail_evidence']['ledger']
    packages={r['architecture']:r for r in report['packages']}
    for family,data in out.items():
        for r in data['layouts']:
            parent=r['parent_candidate_id']; ancestors=[parent]
            while parent not in detail:
                require(parent in old,'missing ancestor detail')
                parent=old[parent]['parent_candidate_id']
                require(parent not in ancestors,'ancestor cycle')
                ancestors.append(parent)
            d=detail[parent]; p=packages['direct' if family=='ilm' else family]
            gates=copy.deepcopy(d['physical_tests'])
            require(len(gates)==14 and all(g['status']=='OPEN' for g in gates),'gate coverage')
            for gate in gates: gate['candidate_id']=r['candidate_id']
            r.update(architecture='direct' if family=='ilm' else family,
                ancestry=ancestors,source_detail_digest=digest(d),
                physical_tests=gates,fixture_plan=copy.deepcopy(d['fixture_plan']),
                fault_paths=copy.deepcopy(p['independent_retention']['fault_paths']),
                parent_procurement_leads=dict(source_candidate_id=parent,
                    source_detail_digest=digest(d),common_stock_references=d['common_stock_references'],
                    service_RFQs=d['service_RFQs'],
                    scope='Inherited leads only; modified stock, quantities and actual costs not established'),
                actual_complete_BOM=None,actual_complete_cost_JPY=None,procurement_authorized=False,
                actual_assembled_stiffness_Nm_rad=None,actual_TCP_rms_m=None,
                actual_thermal_margin_C=None,actual_collision_free=None,actual_retention_capacity=None)
    out['comparison']=compare(report,intake,out)
    out['release_authority']=False
    return out
