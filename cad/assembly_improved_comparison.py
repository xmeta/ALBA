"""Unified installed-evidence ledger for the bounded assembly improvement study.

A design and its assumption scenarios are not interchangeable candidate IDs.
Model values, unavailable listings and RFQs never imply installed intervals.
"""
import copy
import json
import math
import tomllib
from pathlib import Path

from assembly_assessment import _static
from assembly_retention import assess_retention, FAULTS
from integrated_design_intake import gate_rows
from robust_pareto import rank, ISSUE_GROUPS
from evidence_contract import digest

ROOT = Path(__file__).resolve().parents[1]
VERSION = 'alba-assembly-improved-comparison-v1'
OBJECTIVES = dict(complete_cost_JPY='min',complete_installed_mass_kg='min',
                  assembled_stiffness_Nm_rad='max',assembled_TCP_rms_m='min',
                  actual_cycle_energy_J='min',actual_thermal_margin_C='max')
LOTS = (1,10,100)
COMMON_GAPS = [
    'Complete installed BOM, actual mass ownership and assembly geometry',
    'Manufacturing drawings, fits, tolerances, swept collision and load paths',
    'Installed stiffness, loaded dynamic TCP tracking and settling',
    'Actual motor torque-speed-current, bus regeneration and cyclic thermal duty',
    'Independent load-side retention, mount strength and engagement response',
    'Supplier quotes, manufacturing/assembly/inspection costs and verified availability',
]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def finite(v):
    return type(v) in (int,float) and math.isfinite(v)


def _id(parent, suffix, fields):
    return parent+'|'+suffix+':'+json.dumps(fields,separators=(',',':'),ensure_ascii=True,allow_nan=False)


def modified_retention(architecture, mass_properties, moving_mass):
    """Recompute only model-dependent retention requirements; no installed credit.

    Shares the seed static calculation, but does not fabricate stop metrics or
    claim that an unbuilt modified candidate has a validated assessment.
    """
    require(architecture in FAULTS,'invalid architecture')
    with (ROOT/'config/nominal.toml').open('rb') as f:
        cfg=tomllib.load(f)
    w=cfg['limits']['link_absolute_speed_rad_s']
    require(finite(w) and w>0,'invalid nominal speed')
    static=_static(dict(modeled_link_mass_com_inertia=mass_properties,
                        modeled_metrics={'moving_allocation_kg':moving_mass}))
    out=[]
    for r in static['cases']:
        g1,g2=r['absolute_axis_torque_Nm']
        A,B,H=(r['absolute_axis_inertia_coefficients_kgm2'][k] for k in ('A','B','H'))
        require(A>0 and B>0 and A*B>=H*H,'invalid inertia')
        energy=.5*(A+B+2*abs(H))*w*w
        elbow=.5*B*w*w
        drop=2*(abs(g1)+abs(g2))
        out.append(dict(payload_kg=r['payload_kg'],tool_mass_kg=r['tool_mass_kg'],
                        static_absolute_axis_hold_Nm=[abs(g1),abs(g2)],
                        static_relative_shoulder_hold_Nm=abs(g1)+abs(g2),
                        static_relative_elbow_hold_Nm=abs(g2),
                        absolute_axis_inertia_coefficients_kgm2=dict(A=A,B=B,H=H),
                        speed_box_absolute_rad_s=[w,w],
                        relative_speed_box_rad_s=[w,2*w],
                        whole_moving_body_kinetic_energy_upper_J=energy,
                        fixed_shoulder_elbow_kinetic_energy_upper_J=elbow,
                        whole_gravity_potential_drop_upper_J=drop,
                        fixed_shoulder_elbow_gravity_drop_upper_J=2*abs(g2),
                        whole_kinetic_plus_gravity_reference_J=energy+drop,
                        fixed_shoulder_elbow_kinetic_plus_gravity_reference_J=elbow+2*abs(g2),
                        actual_stop_energy_J=None,actual_stop_time_s=None,
                        actual_stop_distance_rad=None,actual_required_rated_torque_Nm=None))
    require(all(finite(v) for r in out for k,v in r.items() if k.endswith('_J') and v is not None),
            'nonfinite retention')
    return dict(modeled_requirements=out,scope='conditional rigid moving-body reference only',
                assumptions=['No balancer or friction credit; modeled mass/COM/inertia only.',
                             'Nominal absolute speed box is not a verified fault speed.',
                             'Relative shoulder torque sums absolute axes; elbow-only energy assumes fixed shoulder.',
                             'No rotor/drive inertia outside modeled properties, elastic/spring energy or out-of-plane loads.',
                             'Gravity excursion is mathematical full range, not a stop trajectory.'],
                fault_path=FAULTS[architecture],
                required_independent_retention='Elbow-local load-side retention and downstream shoulder restraint or verified independent containment',
                actual_mounting=None,actual_strength=None,actual_engagement_s=None,
                actual_cost_JPY=None,issue4_status='OPEN',proof_test_authorized=False,
                hardware_motion_authorized=False)


def _scenario(sid, source, architecture, mass, properties, model):
    require(finite(mass) and mass>0,'invalid model mass')
    common=source.get('common_modeled_metrics')
    detail=source.get('common_comparison_detail')
    if common is None and 'comparison_detail' in source:
        common=source['modeled_metrics']
        detail=source['comparison_detail']
    if common is not None:
        require(math.isclose(common['moving_allocation_kg'],mass,rel_tol=1e-10,abs_tol=1e-12)
                and all(finite(v) and v>=0 for v in common.values())
                and detail['matched_cycle_count']==24 and detail['stop_count']==192,'common model scope')
    mass_ledger=source.get('mass_ledger')
    if mass_ledger is not None:
        require(len({(r['owner'],r['name']) for r in mass_ledger})==len(mass_ledger)
                and all(finite(r['mass_kg']) and r['mass_kg']>=0 for r in mass_ledger)
                and math.isclose(sum(r['mass_kg'] for r in mass_ledger),mass,rel_tol=1e-10,abs_tol=1e-12),
                'mass ledger mismatch')
    return dict(id=sid,source_digest=digest(source),modeled_moving_mass_kg=mass,
                modeled_link_mass_com_inertia=copy.deepcopy(properties),
                common_modeled_metrics=copy.deepcopy(common),common_comparison_detail=copy.deepcopy(detail),
                mass_ledger=copy.deepcopy(mass_ledger),
                model=copy.deepcopy(model),
                retention=modified_retention(architecture,properties,mass),
                installed_metrics={k:None for k in OBJECTIVES},
                installed_feasibility='unknown')


def _rfq(part, specification, quantity=None, lots=None, recipient=None, source=None,
         decision_impact='Resolve candidate BOM, availability, cost and fit before installed comparison'):
    if isinstance(specification,dict):
        recipient=recipient or specification.get('manufacturer') or specification.get('name')
        source=source or specification.get('url')
    return dict(part=part,required_specification=copy.deepcopy(specification),
                lots=copy.deepcopy(lots) if lots is not None else
                {str(n):dict(concept_quantity=quantity*n if quantity is not None else None,
                             actual_required_quantity=None,actual_quote_JPY=None) for n in LOTS},
                recipient=recipient,source=source,decision_impact=decision_impact,
                sent=False,actual_quote_JPY=None)


def _row(cid, architecture, family, parent, source, scenarios, procurement, gaps, source_identity):
    require(isinstance(cid,str) and cid and architecture in FAULTS,'invalid candidate')
    require(scenarios and len({s['id'] for s in scenarios})==len(scenarios),'scenario identity')
    tests=[dict(g,candidate_id=cid,actual_result=None,authorized=False) for g in gate_rows(architecture)]
    return dict(id=cid,architecture=architecture,family=family,parent_candidate_id=parent,
                source_identity=copy.deepcopy(source_identity),source_digest=digest(source),
                model_scenarios=scenarios,procurement=procurement,
                quote_requests=procurement['quote_requests'],
                verification_gaps=list(COMMON_GAPS)+list(gaps),
                physical_tests=tests,physical_issue_groups={i:'OPEN' for i in ISSUE_GROUPS},
                actual_metrics={k:None for k in OBJECTIVES},installed_intervals={k:None for k in OBJECTIVES},
                feasibility='unknown',actual_complete_BOM=None,actual_complete_cost_JPY=None,
                hardware_motion_authorized=False,procurement_authorized=False)


def compare(packages, improvements=None):
    """Compare four seeds plus the explicitly generated bounded improvement set."""
    if isinstance(packages,dict):
        report=packages
        require(report['physical_gates']=='OPEN' and report['hardware_motion_authorized'] is False,'research only')
        if improvements is None:
            improvements=report['drive_improvements']
        packages=report['packages']
    d=improvements
    require(d['physical_gates']=='OPEN' and d['hardware_motion_authorized'] is False
            and d['actual_qualified_ids']==[] and d['actual_complete_cost_JPY'] is None,'research only')
    by={p['architecture']:p for p in packages}
    require(len(packages)==len(by)==4 and set(by)==set(FAULTS),'seed coverage')
    ledger={}
    def add(row):
        require(row['id'] not in ledger,'duplicate candidate ID')
        ledger[row['id']]=row
    cable_catalogue=json.loads((ROOT/'bom/cable_catalogue_leads.json').read_text(encoding='utf-8'))
    require(digest(cable_catalogue)==d['cable_source_sha256'],'rope catalogue lineage')
    stocks={x['sku']:x for x in cable_catalogue['observations']}
    for a,p in sorted(by.items()):
        cid=p['candidate_id']
        ready=p['manufacturing_readiness']
        require(ready['candidate_id']==cid and ready['physical_gates']=='OPEN'
                and ready['actual_complete_cost_JPY'] is None and ready['procurement_authorized'] is False
                and all(q['sent'] is False for q in ready['quote_requests']),'seed procurement scope')
        require(all(v is None for v in p['assessment']['actual_metrics'].values()),'seed installed values')
        mass=p['modeled_metrics']['moving_allocation_kg']
        scenario=_scenario('seed-model',p,a,mass,p['modeled_link_mass_com_inertia'],p['modeled_metrics'])
        scenario['common_modeled_metrics']=copy.deepcopy(p['modeled_metrics'])
        scenario['retention']=assess_retention(p)
        add(_row(cid,a,'seed',None,p,[scenario],
                 dict(scope='seed partial listing only',lot_requirements=copy.deepcopy(ready['lot_requirements']),
                      procurement_lines=copy.deepcopy(ready['procurement_lines']),
                      quote_requests=[dict(q,recipient=q.get('seller'),source=q.get('url'),
                                           decision_impact='Resolve seed procurement availability, cost and specification')
                                      for q in ready['quote_requests']]),
                 ready['blockers'],p['source_identity']))
    cable=d['cable_variants']
    require(len(cable)==25 and len({(x['stock']['sku'],x['pitch_radius_mm']) for x in cable})==25
            and len({x['stock']['sku'] for x in cable})==5
            and len({x['pitch_radius_mm'] for x in cable})==5,'cable design coverage')
    for v in cable:
        parent=by['cable']['candidate_id']
        require(v['parent_candidate_id']==parent and v['actual_feasibility']=='unknown'
                and v['full_cost_JPY'] is None and v['actual_EA'] is None and v['actual_fit'] is None,
                'cable source scope')
        require(stocks.get(v['stock']['sku'])==v['stock'] and v['common_modeled_metrics'] is not None
                and v['common_comparison_detail'] is not None,'rope common/source evidence')
        model={k:copy.deepcopy(v[k]) for k in ('max_modeled_torque_Nm','distal_force_triangle_N',
               'stiffness_scenarios','diameter_guidance_met','modeled_lane_geometry_screen',
               'all_scenario_stiffness_reference_met','breaking_force_to_high_tension_ratio')}
        s=_scenario('rope-model',v,'cable',v['modeled_moving_mass_kg'],v['modeled_link_mass_com_inertia'],model)
        add(_row(v['id'],'cable','cable_variant',parent,v,[s],
                 dict(scope='candidate-specific rope/drive concepts only; common seed prices not transferred',
                      lot_requirements=copy.deepcopy(v['lots']),
                      quote_requests=[_rfq('rope:'+v['stock']['sku'],v['required_evidence'],lots=v['lots'],
                                           recipient=cable_catalogue['manufacturer'],source=cable_catalogue['url'],
                                           decision_impact='Resolve rope EA, fatigue, termination strength and landed lot cost'),
                                      _rfq('drums and terminations','dimensioned groove, anchor and support drawing')]),
                 v['required_evidence'],[parent,v['stock']['sku'],v['pitch_radius_mm']]))
    bare=[x for x in d['spur_alternatives'] if x['id']==d['spur_selected_id']]
    require(len(bare)==1,'selected bare spur identity')
    bare=bare[0]
    parent=by['spur']['candidate_id']
    require(bare['actual_feasibility']=='unknown' and bare['actual_support_capacity'] is None
            and bare['actual_thermal_capacity'] is None,'bare spur scope')
    bare_id=bare['id']
    if bare_id!=parent:
        s=_scenario('bare-model',bare,'spur',bare['modeled_moving_mass_kg'],
                    bare['modeled_link_mass_com_inertia'],{k:bare[k] for k in
                    ('scalar_utilization','scalar_reference_met','mesh_reference')})
        add(_row(bare_id,'spur','bare_spur',parent,bare,[s],
                 dict(scope='unqualified bare spur motor/gear concept',lot_requirements=None,
                      quote_requests=[_rfq('motor kit',bare['motor'],1),
                                      _rfq('gear mesh and support','actual gear teeth, shaft support and mounting')]),
                 ['Bare pinion support and structural reaction unverified'],bare['source_identity']))
    else:
        require(bare['modeled_link_mass_com_inertia']==by['spur']['modeled_link_mass_com_inertia']
                and math.isclose(bare['modeled_moving_mass_kg'],by['spur']['modeled_metrics']['moving_allocation_kg'],
                                 rel_tol=1e-10,abs_tol=1e-12),'duplicate bare seed mismatch')
    support=d['spur_supported_reselection']
    require(support['parent_candidate_id']==bare_id and support['actual_installed_capacity'] is None
            and support['actual_complete_cost_JPY'] is None and len(support['layouts'])==4,'support coverage')
    require({tuple(x['source_identity'][-2:]) for x in support['layouts']}==
            {(22.,32.),(22.,36.),(30.,32.),(30.,36.)},'support layout coverage')
    for layout in support['layouts']:
        require(layout['source_identity'][:-2]==bare['source_identity']
                and layout['physical_feasibility']=='unknown','support layout source')
        cases=layout['scenarios']
        require(len(cases)==2 and {x['assumed_bearing_spin_fraction'] for x in cases}=={.25,.75},'support scenario coverage')
        cid=_id(bare_id,'supported-spur-v1',layout['source_identity'][-2:])
        scenarios=[]
        for c in sorted(cases,key=lambda x:x['assumed_bearing_spin_fraction']):
            model={k:c[k] for k in ('modeled_metrics','scalar_utilization','scalar_reference_met',
                                    'mesh_reference','support_reference','bearing_references','face_reference')}
            scenarios.append(_scenario('bearing_spin_fraction='+str(c['assumed_bearing_spin_fraction']),c,'spur',
                    c['modeled_metrics']['moving_allocation_kg'],c['modeled_link_mass_com_inertia'],model))
        add(_row(cid,'spur','supported_spur',bare_id,layout,scenarios,
                 dict(scope='unavailable bearing listing and support concept only',
                      lot_requirements=copy.deepcopy(support['bearing_lot_references']),
                      quote_requests=[_rfq('support bearings',support['bearing_catalogue'],lots=support['bearing_lot_references']),
                                      _rfq('support bearing supply',support['unavailable_listing'],lots=support['bearing_lot_references'],
                                           decision_impact='Confirm supply and lot pricing; unavailable listing is not a quote'),
                                      _rfq('motor kit',bare['motor'],1),
                                      _rfq('support cartridge/shaft/extension',layout['source_identity'][-2:])]),
                 ['Actual support preload, bearing life, local fits, mesh and extension strength',
                  'Bearing spin allocation is a sensitivity, not measured inertia'],layout['source_identity']))
    ilm=d['direct_large_motor_sensitivity']
    cases=ilm['cases']
    require(len(cases)==3 and {x['rotor_fraction_assumption'] for x in cases}=={.15,.20,.25}
            and ilm['actual_thermal_path'] is None and ilm['actual_current_limit'] is None,'ILM scenario coverage')
    parent=by['direct']['candidate_id']
    cid=_id(parent,'ilm115x50-v1',[])
    scenarios=[]
    for c in sorted(cases,key=lambda x:x['rotor_fraction_assumption']):
        require(c['id']==parent+'|ilm115x50:rotor_fraction='+str(c['rotor_fraction_assumption'])
                and c['actual_feasibility']=='unknown' and c['actual_winding_temperature_C'] is None,'ILM scenario source')
        require(c['common_modeled_metrics'] is not None and c['common_comparison_detail'] is not None
                and c['mass_ledger'] is not None,'ILM common evidence')
        model={k:c[k] for k in ('modeled_metrics','scalar_reference','linear_current_amplitude_reference_A',
                                'copper_loss_20C_reference_W','thermal_resistance_limit_K_W_for_assumed_40K_rise_copper_only',
                                'rotor_partition_check','electrical_sensitivity')}
        scenarios.append(_scenario('rotor_fraction='+str(c['rotor_fraction_assumption']),c,'direct',
                      c['modeled_moving_mass_kg'],c['modeled_link_mass_com_inertia'],model))
    add(_row(cid,'direct','ilm_direct',parent,ilm,scenarios,
             dict(scope='one ILM design, three assumed mass partitions; no quote',lot_requirements=None,
                  quote_requests=[_rfq('ILM115x50 motor',ilm['motor'],1),
                                  _rfq('motor mounting/cooling and local retention',ilm['required_evidence'])]),
             ilm['required_evidence'],[parent,'ilm115x50']))
    # The proposed motor kits are conceptual substitutions, not installed BOM
    # entries. In particular an RO80 seed does not inherit an RO100 J2 price.
    motor_refs={}
    for a,ref in d['proposed_motor_lots'].items():
        require(a in by and ref['actual_complete_cost_JPY'] is None
                and ref['observation']['actual_quote'] is None,'motor listing scope')
        eligible=[cid for cid,r in ledger.items() if r['architecture']==a and
                  (a!='spur' or (bare['motor']['id']=='ro100-lite' and
                   (cid==bare_id or r['parent_candidate_id']==bare_id)))]
        motor_refs[a]=dict(reference=copy.deepcopy(ref),eligible_candidate_ids=sorted(eligible),
                           scope='conceptual RO100 substitution only; not actual installed price')
        for cid in eligible:
            row=ledger[cid]
            row['procurement']['concept_motor_lots']=copy.deepcopy(ref)
            observation=ref['observation']
            row['quote_requests'].append(_rfq('conceptual RO100 kit',observation,lots=ref['lots'],
                recipient=observation['retailer'],source=observation['url'],
                decision_impact='Evaluate conceptual motor substitution availability and cost; requires fit and capacity validation'))
    profile=dict(id='improved-installed-uncertainty-v1',evidence_level='unverified-installed-study',
                 objectives=dict(OBJECTIVES))
    rows=[dict(id=cid,profile=profile['id'],evidence_level=profile['evidence_level'],
               feasibility=r['feasibility'],intervals=r['installed_intervals'],
               physical_issue_groups=r['physical_issue_groups']) for cid,r in ledger.items()]
    ranking=rank(profile,rows)
    require(set(ranking['unresolved_ids'])==set(ledger) and not ranking['proven_nondominated_ids']
            and not ranking['certainly_dominated_ids'],'unexpected installed conclusion')
    return dict(version=VERSION,profile=profile,ledger=dict(sorted(ledger.items())),ranking=ranking,
                proposed_motor_lots=motor_refs,
                candidate_count=len(ledger),scenario_count=sum(len(r['model_scenarios']) for r in ledger.values()),
                source_seed_digest=digest(packages),source_improvements_digest=digest(d),
                installed_front_ids=[],hardware_verified_front_ids=[],physical_gates='OPEN',
                hardware_motion_authorized=False,procurement_authorized=False,release_authority=False,
                limitations=['Bounded improvement study; not the full 792-candidate universe.',
                             'No nominal point, assumption range or listing arithmetic becomes an installed interval.',
                             'No source price transfer to modified candidates without separate verified BOM lineage.',
                             'Support and ILM sensitivities are grouped under physical design IDs.'])
