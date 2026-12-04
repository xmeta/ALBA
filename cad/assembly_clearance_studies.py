"""Fourth-stage load path studies, without promoting gross stock to evidence."""
from pathlib import Path
from assembly_mechanism_studies import baseline_observations, stock_metrics
from assembly_spur_hold_bypass import generate as spur_bypass
from assembly_ilm_clearance_refinement import generate as ilm_refinement
from assembly_cable_catalogue_envelope import generate as cable_envelope
from assembly_cable_terminal_support import generate as cable_support
from assembly_belt_brake_catalogue_screen import screen as belt_catalogue
from assembly_belt_hold_detail import generate as belt_detail
from assembly_clearance_evidence import build as build_evidence
from assembly_improved_comparison import require
from evidence_contract import digest
from robust_pareto import rank, ISSUE_GROUPS, objective_relation


def compare(report,intake,studies):
    prior=report['mechanism_studies']['comparison']
    population=baseline_observations(report,intake)
    parents={}
    for family in ('cable','belt','spur','ilm'):
        for row in report['mechanism_studies'][family]['layouts']:
            cid=row['candidate_id']
            require(cid not in parents,'duplicate mechanism parent')
            parents[cid]=row
    for cid,row in prior['studies'].items():
        require(cid not in population and cid in parents and row['parent_candidate_id'] in population and
                row['source_digest']==digest(parents[cid]) and row['observations']==[], 'mechanism lineage')
        population[cid]=row['observations']
    require(set(prior['studies'])==set(parents) and len(population)==prior['candidate_count'] and
            sum(map(len,population.values()))==prior['observation_count'],'mechanism population coverage')
    baseline=set(population)
    profile=dict(prior['profile'],id='clearance-finite-mechanical-v1')
    installed=dict(prior['installed_profile'],id='clearance-installed-v1')
    objectives=profile['objectives']; installed_objectives=installed['objectives']
    added={}
    for family,data in studies.items():
        for r in data['layouts']:
            cid=r['candidate_id']; parent=r['parent_candidate_id']
            require(cid not in population and parent in parents,'clearance candidate lineage')
            require(r.get('parent_source_digest',r.get('parent_digest'))==digest(parents[parent]),'clearance parent digest')
            require(r['actual_feasibility']=='unknown' and r['physical_gates']=='OPEN' and
                    r['hardware_motion_authorized'] is False and r['procurement_authorized'] is False,
                    'clearance study scope')
            require(len(r['physical_tests'])==14 and all(g['status']=='OPEN' and g['candidate_id']==cid for g in r['physical_tests']),
                    'clearance physical gate coverage')
            population[cid]=[]
            pairs=stock_metrics(r)
            require(len(pairs)==(1 if family=='belt' else 2),'clearance scenario count')
            require(len({s for s,_,_ in pairs})==len(pairs) and
                    all(s.startswith(cid+'|') and set(a)==set(b)==set(objectives) for s,a,b in pairs),'clearance scenario contract')
            if family in ('spur','ilm'):
                expected={'bearing_spin_fraction=0.25','bearing_spin_fraction=0.75'} if family=='spur' else {'rotor_fraction=0.2','rotor_fraction=0.25'}
                require({s.rsplit('|',1)[1] for s,_,_ in pairs}==expected,'clearance scenario identity')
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
                    scope='Pairwise sufficient condition only; re-rank all comparable candidates on new evidence.'))

    def rows(p,actual):
        return [dict(id=cid,profile=p['id'],evidence_level=p['evidence_level'],
            feasibility='unknown' if actual or not values else 'feasible',
            intervals={k:None if actual or not values else [min(v[k] for v in values),max(v[k] for v in values)]
                for k in p['objectives']},physical_issue_groups={k:'OPEN' for k in ISSUE_GROUPS})
            for cid,values in sorted(population.items())]
    data=rows(profile,False); result=rank(profile,data)
    return dict(profile=profile,baseline_count=len(baseline),new_design_count=len(added),
        candidate_count=len(population),observation_count=sum(map(len,population.values())),
        studies=added,input_sha256=digest(data),complete_ranking_sha256=digest(result),
        ranking={k:v for k,v in result.items() if k not in ('witnesses','dominated_by','unresolved_competitors')},
        one_dominance_witness={k:v[0] for k,v in result['witnesses'].items()},
        installed_profile=installed,installed_ranking=rank(installed,rows(installed,True)),release_authority=False)


def generate(report,sources,directory,intake):
    d=Path(directory)
    solid=spur_bypass(report,sources,d/'spur'/'solid')
    tube=spur_bypass(report,sources,d/'spur'/'tube',stiffened=True)
    wide=spur_bypass(report,sources,d/'spur'/'wide',stiffened=True,lower_wide=True)
    out=dict(spur=dict(layouts=solid['layouts']+tube['layouts']+wide['layouts'],release_authority=False),
             ilm=ilm_refinement(report,sources,d/'ilm'),belt=belt_detail(report,sources,d/'belt'))
    out['comparison']=compare(report,intake,out)
    # An unqualified vendor-envelope diagnostic is not an independent design.
    out['cable_catalogue_diagnostic']=cable_envelope(report,d/'cable')
    out['cable_support_diagnostic']=cable_support(report,d/'cable')
    out['belt_catalogue_diagnostic']=belt_catalogue(report)
    out['evidence_contract']=build_evidence(report,out,d)
    out['release_authority']=False
    return out


def main():
    """Standalone study replay; never overwrite the upstream evidence tree."""
    import argparse
    import hashlib
    import json
    from assembly_packages import load_sources
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence-dir',type=Path,required=True)
    parser.add_argument('--output-dir',type=Path,required=True)
    args=parser.parse_args()
    src=args.evidence_dir.resolve(); out=args.output_dir.resolve()
    require(src!=out and src not in out.parents and out not in src.parents,
            'study output must be separate from evidence directory')
    require(not out.exists(),'fresh study output directory required')
    report=json.loads((src/'cad_assembly_packages.json').read_text(encoding='utf8'))
    intake=json.loads((src/'cad_integrated_design_intake.json').read_text(encoding='utf8'))
    sources=load_sources(intake,src)
    out.mkdir(parents=True,exist_ok=False)
    result=generate(report,sources,out/'cad',intake)
    encoded=json.dumps(result,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf8')
    (out/'clearance_studies.json').write_bytes(encoded)
    manifest=[dict(path=p.relative_to(out/'cad').as_posix(),bytes=p.stat().st_size,
                   sha256=hashlib.sha256(p.read_bytes()).hexdigest())
              for p in sorted((out/'cad').rglob('*')) if p.is_file()]
    (out/'manifest.json').write_text(json.dumps(manifest,sort_keys=True),encoding='utf8')
    print('study SHA256',hashlib.sha256(encoded).hexdigest(),
          'CAD files',len(manifest),'CAD bytes',sum(r['bytes'] for r in manifest),flush=True)


if __name__=='__main__':
    main()
