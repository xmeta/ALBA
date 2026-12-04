"""Load-side catalogue arithmetic only; never qualifies a brake or test.

The four latest independent studies have seven stock scenarios. Cable
terminal diagnostics have no new qualified load observation. No value
computed here is an installed interval or an approved safety threshold.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEADS = ROOT/'bom/load_side_retention_leads.json'
CATALOGUE_DIGEST = 'd4040cba4df771da2fa0b883b7d8118e5418306c459c226b2f85db77174426f6'
CANDIDATE_ID_DIGEST = '06061444cec392af2c0e0f77734d385757f1b99a26b8e20958c55225ea9567c3'
MODELS = {'86 61110P00-0004', '86 62111H00-0045', 'BFK557-12 H'}
PRODUCT_PATHS = {'86 61110P00-0004':'86-61110p00-0004',
                 '86 62111H00-0045':'86-62111h00-0045',
                 'BFK557-12 H':'bfk557-12-h'}
GATES = {'primary_capacity','remote_capacity','bond','motor','stiffness',
         'harness','commutation','carriage','collision','zfl','joint_safety',
         'tcp','electrical','thermal'}
AUTH = ('hardware_motion_authorized','procurement_authorized',
        'manufacturing_authorized','release_authority')
FAMILIES = ('spur','ilm','belt','cable_joint_diagnostic')
# Compare the explicitly named core rings, not a free-space envelope.
RING_CORES = {
    'spur':{'shoulder':('hold_shoulder_stator','hold_shoulder_rotor'),
            'elbow':('hold_elbow_stator','hold_elbow_rotor')},
    'ilm':{'shoulder':(), 'elbow':('hold_ilm_reaction_ring','hold_ilm_output_ring')},
    'belt':{'shoulder':('hold_shoulder_stator','hold_shoulder_rotor'),
            'elbow':('hold_elbow_stator','hold_elbow_rotor','hold_lining_lower',
                     'hold_lining_upper','hold_pressure_plate')}}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def positive(x):
    return type(x) in (int,float) and math.isfinite(x) and x>0


def canonical(x):
    # Match optimization/evidence_contract.py for the existing report digests.
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def digest(x):
    return hashlib.sha256(canonical(x)).hexdigest()


def load_json(path):
    def pairs(rows):
        x=dict(rows)
        require(len(x)==len(rows),'duplicate JSON key')
        return x
    def reject(x):
        raise ValueError('nonfinite JSON: '+x)
    def number(x):
        value=float(x)
        require(math.isfinite(value),'nonfinite JSON number')
        return value
    raw=path.read_bytes()
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=reject,parse_float=number),hashlib.sha256(raw).hexdigest()


def catalogue(data):
    require(data['schema']=='alba-load-side-brake-leads-v1' and
            data['observed_date_JST']=='2026-12-04' and
            data['procurement_authorized'] is data['release_authority'] is False,
            'catalogue scope')
    rows=data['records']
    require(len(rows)==3 and {x['model'] for x in rows}==MODELS,'catalogue identity')
    for x in rows:
        require(x['torque_definition']=='M4 (static)' and
                x['url']=='https://www.kendrion.com/en/productfinder/group/product/brakes/'+PRODUCT_PATHS[x['model']] and
                x['technology'] in ('permanent_magnet','spring_applied'),'catalogue definition')
        require(all(positive(x[k]) for k in ('static_Nm','coil_W','emergency_switching_energy_J',
                'emergency_stop_count','emergency_speed_rpm','outer_mm','axial_mm','pitch_circle_mm')),
                'catalogue numeric value')
        require(type(x['emergency_stop_count']) is int and
                x['pitch_circle_mm']<x['outer_mm'] and
                (x['inner_mm'] is None or positive(x['inner_mm']) and x['inner_mm']<x['outer_mm']) and
                (x['mass_kg'] is None or positive(x['mass_kg'])) and
                (x['total_work_kJ'] is None or positive(x['total_work_kJ'])) and
                x['voltage_options_V'] and all(map(positive,x['voltage_options_V'])) and
                x['hub_mm'] and all(map(positive,x['hub_mm'])),'catalogue dimensions')
        require(x['observed_price_JPY'] is x['actual_quote_JPY'] is None,'unverified price')
    require(digest(data)==CATALOGUE_DIGEST,'unreviewed catalogue revision')
    return rows


def compare(lead, demand):
    require(positive(demand) and positive(lead['static_Nm']),'nominal demand or M4')
    ratio=lead['static_Nm']/demand
    require(math.isfinite(ratio),'nonfinite nominal ratio')
    # Do not call the ratio a safety factor or a qualified margin.
    return dict(model=lead['model'],catalogue_digest=digest(lead),
                static_M4_minus_nominal_reference_Nm=lead['static_Nm']-demand,
                static_M4_div_nominal_reference=ratio,
                below_nominal_reference=lead['static_Nm']<demand,
                nominal_coil_W=lead['coil_W'],listed_mass_kg=lead['mass_kg'],
                actual_installed_mass_delta_kg=None,actual_installed_torque_Nm=None,
                actual_dynamic_capacity_J=None,actual_installation_fit=None,
                actual_safety_factor=None,actual_quote_JPY=None,
                selection_authorized=False,physical_gate='OPEN')


def obligations(evidence):
    paths=evidence['fault_paths']
    require(len(paths)==5 and len({p['fault'] for p in paths})==5 and
            all(p['fault'] and p['load_path'] and p['required'] for p in paths),'fault coverage')
    # Preserve architecture-specific source paths. They are not a verified graph.
    return [dict(source_fault=p['fault'],source_load_path=p['load_path'],
                 source_requirement=p['required'],source_digest=digest(p),
                 required_evidence=['independent load-side reaction and mounting drawing',
                     'rated capacity under relevant fault and common-cause analysis',
                     'approved fixture and calibrated independent evidence'],
                 actual_independent_path=None,actual_capacity=None,actual_test_result=None,
                 status='OPEN',authorized=False) for p in paths]


def core_envelopes(row,family,products):
    parts=row['geometry']['components']
    inventory={p['id']:p for p in parts}
    require(len(inventory)==len(parts),'duplicate geometry identity')
    result={}
    for axis,ids in RING_CORES[family].items():
        if not ids:
            result[axis]=dict(source_components=[],nominal_core_outer_mm=None,
                nominal_core_axial_span_mm=None,dimension_comparisons=[],
                actual_available_space=None,actual_installation_fit=None,
                reason='No explicitly selected shoulder holding core in this ILM geometry; no ancestor surrogate.')
            continue
        rings=[inventory[k] for k in ids]
        xy=[0.,0.] if axis=='shoulder' else [240.,0.]
        owners={'base','upper'} if axis=='shoulder' else {'upper','fore'}
        require({r['attachment_group'] for r in rings}==owners,'core owner binding')
        for r in rings:
            d=r['dimensions_mm']; c=r['center_mm']
            require(r['shape']=='ring' and r['axis']=='z' and r['role']=='safety' and
                    r['actual_geometry_verified'] is False and len(d)==3 and
                    all(map(positive,d)) and d[2]<d[0] and len(c)==3 and
                    c[:2]==xy and type(c[2]) in (int,float) and math.isfinite(c[2]),
                    'nominal coaxial ring geometry')
        diameter=2*max(r['dimensions_mm'][0] for r in rings)
        low=min(r['center_mm'][2]-r['dimensions_mm'][1]/2 for r in rings)
        high=max(r['center_mm'][2]+r['dimensions_mm'][1]/2 for r in rings)
        result[axis]=dict(source_components=[dict(id=r['id'],source_digest=digest(r),
                    dimensions_mm=r['dimensions_mm'],center_mm=r['center_mm'],
                    owner=r['attachment_group']) for r in rings],
                    nominal_core_outer_mm=diameter,nominal_core_axial_span_mm=high-low,
                    dimension_comparisons=[dict(model=p['model'],
                        catalogue_outer_minus_core_mm=p['outer_mm']-diameter,
                        catalogue_axial_minus_core_mm=p['axial_mm']-(high-low),
                        exceeds_core_outer=p['outer_mm']>diameter,
                        exceeds_core_axial_span=p['axial_mm']>high-low,
                        actual_installation_fit=None) for p in products],
                    actual_available_space=None,actual_installation_fit=None,
                    scope='Selected core-ring bounding cylinder only; excludes supports, actuator, hub adapters and clearance. A larger value requires packaging study, not proof of actual interference; a smaller value is not fit.')
    return result


def derive(report, leads, source_report_sha256):
    require(type(source_report_sha256) is str and len(source_report_sha256)==64 and
            all(c in '0123456789abcdef' for c in source_report_sha256),'source report digest')
    products=catalogue(leads)
    require(report['physical_gates']=='OPEN' and report['hardware_motion_authorized'] is False,
            'report scope')
    s=report['joint_studies']; comp=s['comparison']; records=s['evidence_contract']['records']
    require((comp['candidate_count'],comp['observation_count'],
             len(comp['ranking']['certainly_dominated_ids']),len(comp['ranking']['unresolved_ids']),
             len(comp['installed_ranking']['unknown_feasibility_ids']),
             len(comp['installed_ranking']['proven_nondominated_ids']))==(881,841,827,54,881,0),
            'population changed; new study requires review')
    require(len(records)==7 and len(comp['studies'])==4 and digest(sorted(records))==CANDIDATE_ID_DIGEST,
            'study coverage or frozen candidate identity')
    designs=[]; diagnostics=[]; seen=set(); scenarios=set()
    for family,expected in zip(FAMILIES,(1,2,1,3)):
        layouts=s[family]['layouts']
        require(len(layouts)==expected,'family coverage')
        for row in layouts:
            cid=row['candidate_id']; e=records[cid]
            is_cable=family=='cable_joint_diagnostic'
            require(cid not in seen and e['candidate_id']==cid and
                    e['record_kind']==('diagnostic_only' if is_cable else 'independent_research_design') and
                    e['source_digest']==digest(row) and
                    e['parent_candidate_id']==row['parent_candidate_id'],'candidate identity or digest')
            seen.add(cid)
            require(e['actual_feasibility']=='unknown' and e['physical_gates']=='OPEN' and
                    all(e[k] is False for k in AUTH),'physical authority')
            require(len(e['physical_gate_ids'])==14 and set(e['physical_gate_ids'])==GATES and
                    len(row['physical_tests'])==14 and {g['id'] for g in row['physical_tests']}==GATES and
                    all(g['status']=='OPEN' and g['candidate_id']==cid and g['authorized'] is False
                        and g['actual_result'] is None and g['evidence'] is None for g in row['physical_tests']),
                    'physical gate coverage')
            out=dict(candidate_id=cid,record_kind=e['record_kind'],family=family,
                     source_digest=e['source_digest'],fault_obligations=obligations(e),
                     physical_gates='OPEN',actual_feasibility='unknown',
                     actual_complete_BOM=None,actual_complete_cost_JPY=None,
                     actual_static_capacity_Nm=None,actual_dynamic_capacity_J=None,
                     actual_thermal_life=None,**dict.fromkeys(AUTH,False))
            if is_cable:
                require(cid not in comp['studies'] and row['finite_mechanical_observations']==[] and
                        all(row[k] is None for k in ('actual_capacity_N','actual_EA_N','actual_fatigue_cycles')),
                        'cable diagnostic scope')
                out.update(disposition=row['diagnostic_disposition'],stock_payload_rows=[],
                           missing_evidence=['termination fit and pull-out','rope EA and fatigue',
                              'independent elbow-local and shoulder load path','actual static/dynamic rating'])
                diagnostics.append(out)
                continue
            require(cid in comp['studies'] and comp['studies'][cid]['source_digest']==digest(row)
                    and comp['studies'][cid]['architecture']==family
                    and comp['studies'][cid]['parent_candidate_id']==row['parent_candidate_id']
                    and comp['studies'][cid]['observations']==[],'comparison scope')
            cases=row.get('cases',[row])
            expected_cases=1 if family=='belt' else 2
            require(len(cases)==expected_cases,'scenario coverage')
            refs={x['scenario_id'] for x in e['scenario_refs']}
            require(len(refs)==expected_cases,'source scenario count')
            payload_rows=[]
            for case in cases:
                sid=case.get('scenario_id')
                if sid is None:
                    require(family=='belt' and len(refs)==1,'scenario identity')
                    sid=next(iter(refs))
                require(sid in refs and sid not in scenarios and sid.startswith(cid+'|'),'scenario binding')
                scenarios.add(sid)
                ret=case['retention']; payloads=ret.get('modeled_requirements',ret.get('payload_cases'))
                require(len(payloads)==2 and {p['payload_kg'] for p in payloads}=={3,5},
                        'payload coverage')
                for p in payloads:
                    sh=p['static_relative_shoulder_hold_Nm']; el=p['static_relative_elbow_hold_Nm']
                    energy=p['whole_kinetic_plus_gravity_reference_J']
                    elbow=p['fixed_shoulder_elbow_kinetic_plus_gravity_reference_J']
                    require(all(map(positive,(sh,el,energy,elbow))) and sh>=el and energy>=elbow,
                            'nominal reference')
                    payload_rows.append(dict(scenario_id=sid,payload_kg=p['payload_kg'],source_payload_digest=digest(p),
                        nominal_shoulder_Nm=sh,nominal_elbow_Nm=el,
                        whole_energy_reference_J=energy,fixed_shoulder_elbow_energy_reference_J=elbow,
                        energy_scope='Not compared with catalogue per-emergency-stop switching work; actual speed, dissipation and duty unqualified.',
                        shoulder=[compare(x,sh) for x in products],elbow=[compare(x,el) for x in products]))
            out['stock_payload_rows']=payload_rows
            out['core_envelopes']=core_envelopes(row,family,products)
            designs.append(out)
    require(seen==set(records) and len(scenarios)==7,'candidate/scenario coverage')
    payloads=[p for d in designs for p in d['stock_payload_rows']]
    require(len(payloads)==14,'payload total')
    axes=[a for d in designs for a in d['core_envelopes'].values()]
    dim_rows=[v for a in axes for v in a['dimension_comparisons']]
    require(len(axes)==8 and len(dim_rows)==18,'core comparison coverage')
    summary={'independent_designs':4,'cable_diagnostics':3,'stock_scenarios':7,'payload_rows':14,
             'static_arithmetic_rows':84,'fault_obligations':35,'actual_qualified_count':0,
             'new_finite_observations':0,'physical_gate_count':14,
             'core_axes_with_reference':6,'core_axes_without_reference':2,
             'dimension_arithmetic_rows':len(dim_rows),
             'catalogue_axial_over_core_count':sum(v['exceeds_core_axial_span'] for v in dim_rows),
             'catalogue_outer_over_core_count':sum(v['exceeds_core_outer'] for v in dim_rows),
             'five_kg_shoulder_nominal_below_by_model':{m:sum(
                 a['below_nominal_reference'] for p in payloads if p['payload_kg']==5
                 for a in p['shoulder'] if a['model']==m) for m in sorted(MODELS)}}
    return dict(schema='alba-load-side-catalogue-screen-v1',
                source_report_sha256=source_report_sha256,catalogue_digest=digest(leads),
                catalogue=products,designs=designs,cable_diagnostics=diagnostics,summary=summary,
                scope='Static arithmetic, conditional 1:1 load-side location only; no selected component or proof. Catalogue energy, speed, stop count and temperature are observations, not verified installed capacity. No additions to design population or Pareto objectives.',
                **dict.fromkeys(AUTH,False))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('report',type=Path);ap.add_argument('output',type=Path)
    a=ap.parse_args()
    require(a.report.resolve()!=a.output.resolve() and LEADS.resolve()!=a.output.resolve(),'input/output collision')
    report,sha=load_json(a.report);leads,_=load_json(LEADS)
    out=derive(report,leads,sha)
    raw=(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
    if a.output.exists():
        require(a.output.read_bytes()==raw,'existing output differs')
    else:
        with a.output.open('xb') as f:f.write(raw)
    require(a.output.read_bytes()==raw,'readback mismatch')
    print(json.dumps(out['summary'],sort_keys=True),len(raw),hashlib.sha256(raw).hexdigest())


if __name__=='__main__':
    main()
