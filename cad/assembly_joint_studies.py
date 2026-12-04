"""Parent-bound joint and retention-seat studies; no physical release."""
from pathlib import Path
from assembly_mechanism_studies import baseline_observations, stock_metrics
from assembly_joint_frame_refinement import spur, ilm
from assembly_belt_release_refinement import generate as belt
from assembly_cable_joint_refinement import generate as cable
from assembly_clearance_evidence import record
from assembly_improved_comparison import require
from evidence_contract import digest
from robust_pareto import rank, ISSUE_GROUPS, objective_relation


def parents_and_population(report,intake):
    population=baseline_observations(report,intake); parents={}
    for stage in ('mechanism_studies','clearance_studies'):
        block=report[stage]; comparison=block['comparison']
        families=('cable','belt','spur','ilm') if stage=='mechanism_studies' else ('belt','spur','ilm')
        layer={r['candidate_id']:r for f in families for r in block[f]['layouts']}
        require(len(layer)==sum(len(block[f]['layouts']) for f in families) and set(layer)==set(comparison['studies']),'prior layer identity')
        for cid,x in comparison['studies'].items():
            require(cid not in population and x['parent_candidate_id'] in population and x['source_digest']==digest(layer[cid]) and x['observations']==[], 'prior layer lineage')
            population[cid]=x['observations']
        require(len(population)==comparison['candidate_count'] and sum(map(len,population.values()))==comparison['observation_count'],'prior population coverage')
        parents.update(layer)
    # The cable overlays are not independent design IDs.
    for key in ('cable_catalogue_diagnostic','cable_support_diagnostic'):
        for row in report['clearance_studies'][key]['layouts']:
            cid=row['candidate_id']; require(cid not in population and cid not in parents,'diagnostic identity')
            require(row['parent_digest']==digest(parents[row['parent_candidate_id']]),'diagnostic parent digest')
            parents[cid]=row
    return parents,population


def compare(report,intake,studies):
    parents,population=parents_and_population(report,intake); baseline=set(population)
    prior=report['clearance_studies']['comparison']
    profile=dict(prior['profile'],id='joint-finite-mechanical-v1'); installed=dict(prior['installed_profile'],id='joint-installed-v1')
    objectives=profile['objectives']; installed_objectives=installed['objectives']; new={}
    require(set(studies)=={'spur','ilm','belt'},'four-way design stage families; cable is diagnostic')
    for family,expected in (('spur',1),('ilm',2),('belt',1)):
        require(len(studies[family]['layouts'])==expected,'new independent design coverage')
        for r in studies[family]['layouts']:
            cid=r['candidate_id']; pid=r['parent_candidate_id']
            require(cid not in population and pid in prior['studies'] and pid in parents,'new design lineage')
            parent=parents[pid]
            require(r['parent_source_digest']==digest(parent) and prior['studies'][pid]['architecture']==family,'parent digest or family')
            require(r['actual_feasibility']=='unknown' and r['physical_gates']=='OPEN' and r['hardware_motion_authorized'] is False and r['procurement_authorized'] is False,'research scope')
            gates=r['physical_tests']; require(len(gates)==len({g['id'] for g in gates})==14 and all(g['status']=='OPEN' and g['candidate_id']==cid and g['authorized'] is False for g in gates),'new physical gate coverage')
            pairs=stock_metrics(r); before=stock_metrics(parent)
            parent_cases={s.rsplit('|',1)[-1]:(s,b) for s,_,b in before}
            require(len(pairs)==len(before)==(1 if family=='belt' else 2) and len(parent_cases)==len(before),'scenario coverage')
            if family!='belt':
                pc={c['scenario_id'].rsplit('|',1)[-1]:c for c in parent['cases']}
                require(all(c['source_case_digest']==digest(pc[c['scenario_id'].rsplit('|',1)[-1]]) for c in r['cases']),'parent scenario digest')
            observed=[]; seen=set()
            for sid,a,b in pairs:
                suffix=sid.rsplit('|',1)[-1]
                require(sid.startswith(cid+'|') and suffix not in seen and suffix in parent_cases and a==parent_cases[suffix][1] and set(a)==set(b)==set(objectives),'matched parent scenario objectives')
                seen.add(suffix)
                ai={k:[v,v] for k,v in a.items()}; bi={k:[v,v] for k,v in b.items()}
                observed.append(dict(scenario_id=sid,parent_scenario_id=parent_cases[suffix][0],before=a,after=b,delta={k:b[k]-a[k] for k in a},
                    objective_only_relation_new_to_parent=objective_relation(bi,ai,objectives),objective_only_relation_parent_to_new=objective_relation(ai,bi,objectives)))
            population[cid]=[]
            new[cid]=dict(parent_candidate_id=pid,source_digest=digest(r),architecture=family,observations=[],stock_only_scenario_comparison=observed,
                actual_feasibility='unknown',actual_objective_intervals={k:None for k in installed_objectives},
                dominance_reconsideration=dict(reference_candidate_id=pid,both_actual_feasible_required=True,all_14_physical_gates_pass_required=True,
                    objectives=[dict(key=k,direction=d,required_new_vs_parent='new.upper <= parent.lower' if d=='min' else 'new.lower >= parent.upper',new_interval=None,parent_interval=None) for k,d in installed_objectives.items()],
                    strict_at_least_one_axis=True,missing_interval_blocks=True,scope='Sufficient pairwise condition only; re-rank entire comparable population after evidence.'))
    def rows(p,actual):
        return [dict(id=cid,profile=p['id'],evidence_level=p['evidence_level'],feasibility='unknown' if actual or not v else 'feasible',
            intervals={k:None if actual or not v else [min(x[k] for x in v),max(x[k] for x in v)] for k in p['objectives']},physical_issue_groups={k:'OPEN' for k in ISSUE_GROUPS}) for cid,v in sorted(population.items())]
    data=rows(profile,False); result=rank(profile,data)
    return dict(profile=profile,baseline_count=len(baseline),new_design_count=len(new),candidate_count=len(population),observation_count=sum(map(len,population.values())),studies=new,
        input_sha256=digest(data),complete_ranking_sha256=digest(result),ranking={k:v for k,v in result.items() if k not in ('witnesses','dominated_by','unresolved_competitors')},
        one_dominance_witness={k:v[0] for k,v in result['witnesses'].items()},installed_profile=installed,installed_ranking=rank(installed,rows(installed,True)),release_authority=False)


def generate(report,sources,directory,intake):
    d=Path(directory)
    out=dict(spur=spur(report,sources,d),ilm=ilm(report,sources,d),belt=belt(report,sources,d))
    out['comparison']=compare(report,intake,out)
    out['cable_joint_diagnostic']=cable(report,d/'cable')
    out['cable_joint_diagnostic']['layouts'].append(out['cable_joint_diagnostic'].pop('additional_seat_diagnostic'))
    parents,population=parents_and_population(report,intake); records={}
    for family in ('spur','ilm','belt','cable_joint_diagnostic'):
        for row in out[family]['layouts']:
            cid=row['candidate_id']; parent=parents[row['parent_candidate_id']]; diagnostic=family=='cable_joint_diagnostic'
            require(cid not in records and (not diagnostic or (cid not in population and cid not in out['comparison']['studies'] and row['finite_mechanical_observations']==[])),'diagnostic scope')
            folder=Path('cable')/row['relative_folder'] if diagnostic else Path(row['relative_folder'])
            ancestor=report['detail_evidence']['ledger'][row['parent_procurement_leads']['source_candidate_id']]
            records[cid]=record(row,parent,folder,d,'diagnostic_only' if diagnostic else 'independent_research_design',ancestor)
            if diagnostic:
                # Primitive subdivisions are not distinct purchased or machined pieces.
                # The four nominal endpoint blanks replace the overlapping parent
                # plate/foot allocation; actual machining quantities stay unknown.
                groups={}
                for p in records[cid]['component_inventory']:
                    name=p['component_id']
                    for suffix in ('_anchor_bridge','_reaction_plate','_seat_outer','_seat_inner','_seat_upper','_seat_lower'):
                        if name.endswith(suffix):
                            group=name.removesuffix(suffix)+'_one_piece_blank'
                            p['nominal_stock_partition_group']=group
                            groups.setdefault(group,[]).append(name)
                            break
                require(len(groups)==4,'bracket inventory grouping')
                records[cid]['nominal_bracket_blank_groups']=groups
                records[cid]['nominal_bracket_lots']={str(n):dict(assumed_blank_count=4*n,actual_required_quantity=None,actual_quote_JPY=None) for n in (1,10,100)}
                records[cid]['bracket_count_scope']='Primitive stock counts are not additive manufactured part counts; four hypothesized one-piece blanks, actual machining inventory unknown.'
    out['evidence_contract']=dict(records=records,release_authority=False,scope='Parent-bound component, CAD, lot and test obligations; no physical release')
    out['release_authority']=False
    return out
