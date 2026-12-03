"""Third-stage conditional mechanisms; preserve the existing 853-design ledger."""
import copy
from pathlib import Path
from assembly_terminal_mechanism import generate as cable
from assembly_mechanism_mounts import belt, spur
from assembly_ilm_interface import generate as ilm
from assembly_pair_transition import matched_pairs
from assembly_improved_comparison import require
from evidence_contract import digest
from robust_pareto import rank, ISSUE_GROUPS, objective_relation


def baseline_observations(report,intake):
    population={r['id']:[r['modeled_metrics']] for r in intake['candidates']}
    require(len(population)==len(intake['candidates']),'duplicate intake')
    for cid,r in report['improved_comparison']['ledger'].items():
        if cid not in population:
            population[cid]=[s['common_modeled_metrics'] for s in r['model_scenarios']
                if s['model'].get('rotor_partition_check',{}).get('necessary_condition_met',True)]
    for name in ('next_design_studies','followup_studies'):
        c=report[name]['comparison']
        for cid,r in c['studies'].items():
            require(cid not in population and r['parent_candidate_id'] in population,'prior study lineage')
            population[cid]=r['observations']
        require(len(population)==c['candidate_count'] and sum(map(len,population.values()))==c['observation_count'],'prior population coverage')
    return population


def stock_metrics(row):
    if 'stock_only_common_metrics' in row:
        return [(row['candidate_id']+'|gross-stock',row['before_common'],row['stock_only_common_metrics'])]
    return [(c['scenario_id'],c['before_common'],c.get('stock_only_common_metrics',c.get('after_common'))) for c in row.get('cases',[])]


def compare(report,intake,studies):
    old=report['followup_studies']['comparison']
    population=baseline_observations(report,intake)
    baseline=set(population); objectives=old['profile']['objectives']
    installed_objectives=old['installed_profile']['objectives']
    added={}
    for family,data in studies.items():
        for r in data['layouts']:
            cid=r['candidate_id']; parent=r['parent_candidate_id']
            require(cid not in population and parent in baseline and r['actual_feasibility']=='unknown' and
                r['physical_gates']=='OPEN' and r['hardware_motion_authorized'] is False,'mechanism study scope')
            # All four families now have an unclosed mechanism or retention
            # inventory. Do not give gross stock a complete finite interval.
            population[cid]=[]
            pairs=stock_metrics(r)
            require(len({s for s,_,_ in pairs})==len(pairs),'scenario identity')
            require(all(set(a)==set(b)==set(objectives) for _,a,b in pairs),'objective contract')
            observed=[]
            for sid,a,b in pairs:
                ai={k:[v,v] for k,v in a.items()}; bi={k:[v,v] for k,v in b.items()}
                observed.append(dict(scenario_id=sid,before=a,after=b,delta={k:b[k]-a[k] for k in a},
                    objective_only_relation_new_to_parent=objective_relation(bi,ai,objectives),
                    objective_only_relation_parent_to_new=objective_relation(ai,bi,objectives)))
            added[cid]=dict(parent_candidate_id=parent,source_digest=digest(r),architecture=family,
                observations=[],stock_only_scenario_comparison=observed,actual_feasibility='unknown',
                actual_objective_intervals={k:None for k in installed_objectives},
                dominance_reconsideration=dict(reference_candidate_id=parent,
                    both_actual_feasible_required=True,all_14_physical_gates_pass_required=True,
                    objectives=[dict(key=k,direction=d,
                        required_new_vs_parent='new.upper <= parent.lower' if d=='min' else 'new.lower >= parent.upper',
                        new_interval=None,parent_interval=None) for k,d in installed_objectives.items()],
                    strict_at_least_one_axis=True,missing_interval_blocks=True,
                    scope='Pairwise sufficient condition only; must re-rank whole comparable population after actual evidence.'))
    def rows(profile,installed):
        return [dict(id=cid,profile=profile['id'],evidence_level=profile['evidence_level'],
            feasibility='unknown' if installed or not values else 'feasible',
            intervals={k:None if installed or not values else [min(v[k] for v in values),max(v[k] for v in values)]
                for k in profile['objectives']},physical_issue_groups={k:'OPEN' for k in ISSUE_GROUPS})
            for cid,values in sorted(population.items())]
    profile=dict(old['profile'],id='mechanism-finite-mechanical-v1')
    installed=dict(old['installed_profile'],id='mechanism-installed-v1')
    data=rows(profile,False); result=rank(profile,data)
    return dict(profile=profile,baseline_count=len(baseline),new_design_count=len(added),
        candidate_count=len(population),observation_count=sum(map(len,population.values())),
        studies=added,input_sha256=digest(data),complete_ranking_sha256=digest(result),
        ranking={k:v for k,v in result.items() if k not in ('witnesses','dominated_by','unresolved_competitors')},
        one_dominance_witness={k:v[0] for k,v in result['witnesses'].items()},
        installed_profile=installed,installed_ranking=rank(installed,rows(installed,True)),
        release_authority=False)


def generate(report,sources,directory,intake):
    directory=Path(directory)
    out=dict(cable=cable(report,directory/'cable'),belt=belt(report,sources,directory/'belt'),
             spur=spur(report,sources,directory/'spur'),ilm=ilm(report,sources,directory/'ilm'))
    parents={r['candidate_id']:r for f in ('cable','belt','spur','ilm') for r in report['followup_studies'][f]['layouts']}
    require(len(parents)==12,'parent coverage')
    for family,data in out.items():
        for r in data['layouts']:
            p=parents[r['parent_candidate_id']]
            require(r.get('parent_source_digest',r.get('parent_digest'))==digest(p),'parent digest')
            gates=copy.deepcopy(p['physical_tests'])
            require(len(gates)==14 and all(g['status']=='OPEN' for g in gates),'physical gate coverage')
            for g in gates: g['candidate_id']=r['candidate_id']
            r.update(architecture='direct' if family=='ilm' else family,physical_tests=gates,
                fixture_plan=copy.deepcopy(p['fixture_plan']),fault_paths=copy.deepcopy(p['fault_paths']),
                parent_procurement_leads=copy.deepcopy(p['parent_procurement_leads']),
                actual_complete_BOM=None,actual_complete_cost_JPY=None,actual_assembled_stiffness_Nm_rad=None,
                actual_TCP_rms_m=None,actual_thermal_margin_C=None,actual_collision_free=None,
                actual_retention_capacity=None,procurement_authorized=False,
                acceptance_blockers=dict(physical_test_budget_JPY=None,qualified_test_owner=None,
                    calibration_records=None,actual_mount_fit=None,actual_fastener_capacity=None,
                    actual_complete_mass_kg=None,actual_supplier_quotes=None,
                    required='Independently reviewed load path, calibrated fixture, containment, actual specifications and budget approval before any motion'))
            if family=='ilm':
                ids=[v['name'] for v in r['stock_mass_ledger']]
                r['matched_clearance']=matched_pairs(p['geometry'],r['geometry'],ids,p['proposed_contacts'],r['proposed_contacts'],25)
                r['assembly_order']=['Inspect drawing datum and fit','Fit reaction flange and pads with verified fasteners','Install independent output/reaction rings','Review actual brake actuator and failure containment']
                r['elbow_load_path']=['link_fore_bridge','hold_ilm_output_ring','UNRESOLVED_PASSIVE_LOCK','hold_ilm_reaction_ring','hold_ilm_standoff_-1','hold_ilm_standoff_1','ilm_reaction_flange','link_upper_bridge']
    out['comparison']=compare(report,intake,out)
    out['release_authority']=False
    return out
