"""Traceable procurement and test obligations for clearance studies.

No inventory row is an approved purchase, installed mass or physical proof.
Parent listing arithmetic remains a reference, never an installed subtotal.
"""
from pathlib import Path
from assembly_improved_comparison import require
from evidence_contract import digest
from assembly_narrow_phase import POSITIVE
from assembly_clearance import nominal_interfaces
from itertools import combinations


def lots(count=None):
    return {str(n):dict(robot_count=n,nominal_model_count=None if count is None else n*count,
        actual_required_quantity=None,actual_quote_JPY=None,actual_installed_cost_JPY=None)
        for n in (1,10,100)}


def inventory(row):
    if 'geometry' in row:
        p=row['geometry']['components']
    elif 'scenarios' in row:
        # These are pose-specific terminal envelope IDs, not a complete robot.
        p=row['scenarios'][0]['terminal_geometry']
        for s in row['scenarios']:
            require({x['id'] for x in s['terminal_geometry']}=={x['id'] for x in p},'terminal inventory mismatch')
    else:
        raise ValueError('missing inventory')
    require(len({x['id'] for x in p})==len(p),'duplicate component identity')
    return p


def validate_cad_identity(path, data, candidate_id):
    prefix={'.obj':'# ALBA research envelopes; mm; candidate ',
            '.scad':'// ALBA research envelopes, mm; candidate '}.get(path.suffix)
    require(prefix is not None and bool(data),'CAD identity format')
    require(data.splitlines()[0]==(prefix+candidate_id).encode('utf8'),'CAD candidate identity mismatch')


def transition_audit(parent,row):
    """Audit changed-pair completeness and disclose every intended positive.

    Unchanged pairs are not promoted to separated. Identical reference
    components use the same deterministic pose transform; they cannot acquire
    a different primitive result at the same pose from this geometry edit.
    """
    if 'matched_clearance' not in row or 'geometry' not in row: return None
    b={p['id']:p for p in parent['geometry']['components']}
    a={p['id']:p for p in row['geometry']['components']}
    comparison=row['matched_clearance']; pairs=comparison['pairs']
    keys={tuple(sorted(p['pair'])) for p in pairs}
    require(len(keys)==len(pairs),'duplicate pair records')
    def intended(r):
        return {tuple(sorted(p)) for p in r['proposed_contacts']}|{
            tuple(sorted((p['male_id'],p['female_id']))) for p in nominal_interfaces(r['geometry'])['checks']}
    bi,ai=intended(parent),intended(row)
    changed={k for k in set(a)|set(b) if a.get(k)!=b.get(k)}
    affected={tuple(sorted(p)) for parts in (a,b) for p in combinations(parts,2) if changed.intersection(p)}
    require(affected<=keys and (bi^ai)<=keys,'changed geometry or intended interface absent from pair evaluation')
    poses={tuple(p) for p in comparison['poses_deg']}; n=len(poses)
    require(n==comparison['pose_count'] and n>=25,'matched pose identity')
    positive=[]; before_positive=[]; intent_changes=[]; unknown=0
    for p in pairs:
        key=tuple(sorted(p['pair']))
        if p['before'] is not None and p['after'] is not None and p['before']['intended_interface']!=p['after']['intended_interface']:
            intent_changes.append(dict(pair=list(key),before=p['before']['intended_interface'],after=p['after']['intended_interface'],
                before_counts=p['before']['counts'],after_counts=p['after']['counts'],actual_interference=None))
        for label,inventory_,contacts in (('before',b,bi),('after',a,ai)):
            side=p[label]; exists=all(k in inventory_ for k in key)
            require((side is not None)==exists,'pair inventory presence')
            if not exists:continue
            require(sum(side['counts'].values())==n and set(map(tuple,side['witnesses'].values()))<=poses and
                side['intended_interface']==(key in contacts),'pair evaluation coverage')
            if label=='before' and side['counts'].get(POSITIVE,0):
                before_positive.append(dict(pair=list(key),owners=[inventory_[k]['attachment_group'] for k in key],
                    count=side['counts'][POSITIVE],witness_pose_deg=side['witnesses'][POSITIVE],
                    intended_interface=side['intended_interface'],actual_interference=None))
            if label=='after':
                unknown+=sum(v for k,v in side['counts'].items() if k.startswith('UNKNOWN'))
                if side['counts'].get(POSITIVE,0):
                    positive.append(dict(pair=list(key),owners=[inventory_[k]['attachment_group'] for k in key],
                        count=side['counts'][POSITIVE],witness_pose_deg=side['witnesses'][POSITIVE],
                        intended_interface=side['intended_interface'],new_pair=p['before'] is None,
                        changed_intent=p['before'] is not None and p['before']['intended_interface']!=side['intended_interface'],
                        actual_interference=None,required_resolution=p['required_resolution']))
    unchanged=set(a)&set(b)-changed
    return dict(changed_component_ids=sorted(changed),matched_pose_count=n,
        required_affected_pair_count=len(affected),evaluated_pair_count=len(keys),
        unchanged_pair_count=len(unchanged)*(len(unchanged)-1)//2,
        changed_pair_coverage_verified=True,unchanged_scope='Same reference component and deterministic transform; no clearance claim for unchanged pairs or unsampled poses.',
        before_positive_witnesses=before_positive,intent_changes=intent_changes,
        after_unknown_evaluation_count=unknown,after_positive_witnesses=positive,
        after_intended_positive_count=sum(p['count'] for p in positive if p['intended_interface']),
        after_unclassified_positive_count=sum(p['count'] for p in positive if not p['intended_interface']),
        actual_collision_free=None)


def record(row,parent,folder,directory,kind,ancestor):
    """Bind candidate-specific stock, CAD and unresolved physical obligations."""
    cid=row['candidate_id']; parts=inventory(row); ids={p['id'] for p in parts}
    require(row.get('parent_source_digest',row.get('parent_digest'))==digest(parent),'parent evidence mismatch')
    require(row['actual_feasibility']=='unknown' and row['physical_gates']=='OPEN' and
        row['hardware_motion_authorized'] is False and row['procurement_authorized'] is False,'physical scope')
    gates=row['physical_tests']; require(len(gates)==len({g['id'] for g in gates})==14 and
        all(g['status']=='OPEN' and g['candidate_id']==cid and g['authorized'] is False for g in gates),'gate ownership')
    # All CAD paths are relative to this stage. Preserve file and mesh links,
    # including pose-specific terminal geometries, without repeating meshes.
    files=[]
    if 'CAD' in row:
        files.extend((folder/f['path'],f['sha256']) for f in row['CAD'].values())
    for s in row.get('pose_CAD',[]):
        files.extend((folder/f['path'],f['sha256']) for f in s['files'].values())
    for s in row.get('scenarios',[]):
        if 'CAD' in s:
            files.extend((folder/s['CAD_relative_folder']/f['path'],f['sha256']) for f in s['CAD']['files'].values())
    import hashlib
    bound=[]
    for p,sha in files:
        require(not p.is_absolute() and '..' not in p.parts,'CAD path')
        b=(directory/p).read_bytes()
        require(hashlib.sha256(b).hexdigest()==sha,'CAD digest mismatch')
        validate_cad_identity(p,b,cid)
        bound.append(dict(path=p.as_posix(),sha256=sha,bytes=len(b)))
    require(bound and len({b['path'] for b in bound})==len(bound),'CAD coverage')
    leads=row['parent_procurement_leads']
    require(ancestor['candidate_id']==leads['source_candidate_id'] and digest(ancestor)==leads['source_detail_digest'],'ancestor procurement digest')
    require(set(ancestor['lots'])=={'1','10','100'} and all(q['sent'] is False for q in ancestor['quote_requests']), 'ancestor quote scope')
    # Attach parent observations as explicit, non-additive references. A
    # stock match in the ancestor does not qualify a descendant's installed fit.
    common=[]
    for a in leads['common_stock_references']:
        common.append(dict(source_candidate_id=a['candidate_id'],sku=a['sku'],
            source_url=a['observation']['url'],source_line_digest=a['source_line_digest'],
            source_component_ids=a['represented_component_ids'],
            matched_current_component_ids=sorted(ids.intersection(a['represented_component_ids'])),
            listing_reference_lots=a['lots'],actual_installed_cost_JPY=None,
            scope='Inherited public listing reference; not a new fit check, not additive with component RFQs.'))
    component_rows=[]
    for p in parts:
        component_rows.append(dict(component_id=p['id'],owner=p['attachment_group'],
            shape=p['shape'],nominal_dimensions_mm=p['dimensions_mm'],source=p['source'],
            modeled_attachment_basis=p.get('attachment_basis'),
            required_specification=p.get('missing_geometry','Actual fit and load path'),
            actual_attachment_verified=False,actual_mass_kg=None,actual_SKU=None,
            actual_cost_JPY=None,price_evidence='MISSING',lots=lots(1),RFQ_sent=False,
            decision_impact='Actual installed mass, fit, safety, machining and cost intervals remain blocked.'))
    rfqs=row.get('RFQs',row.get('procurement_delta',[]))
    require(all(q['sent'] is False and set(q['lots'])=={'1','10','100'} for q in rfqs),'RFQ scope')
    services=[]
    for q in leads['service_RFQs']:
        require(q['sent'] is False and set(q['lots'])=={'1','10','100'},'service scope')
        services.append(dict(q,candidate_id=cid,source_candidate_id=q['candidate_id'],
            current_component_inventory_digest=digest(component_rows),actual_quote_JPY=None))
    # Missing physical inventory categories are obligations, not guessed counts.
    missing=[]
    for category in ('motors_and_drives','transmission_rope_drum_belt_or_gears','bearings_and_shafts',
                     'load_side_independent_retention','fasteners_and_materials','sensing_wiring_and_control','guard_and_containment'):
        missing.append(dict(category=category,candidate_id=cid,actual_required_quantity=None,
            actual_SKU=None,actual_quote_JPY=None,lots=lots(),RFQ_sent=False,
            source='Candidate geometry, parent drive and procurement references; qualified assembly drawing absent',
            required_specification='Resolve installed part selection, ownership, fit, actual mass and failure load path; quote exact approved quantity.',
            decision_impact='Complete cost and installed feasibility unknown; no cost interval.'))
    cases=row.get('cases',row.get('scenarios',[]))
    scenarios=[]
    for c in cases:
        sid=c.get('scenario_id')
        if sid is None and 'q1_deg' in c: sid=cid+f"|pose:{c['q1_deg']:g}:{c['q2_deg']:g}"
        require(isinstance(sid,str) and sid.startswith(cid+'|'),'scenario ownership')
        scenarios.append(dict(scenario_id=sid,source_digest=digest(c),
            modeled_mass_dynamics_available='mass_ledger' in c,
            actual_installed_mass_kg=None,actual_load_capacity=None))
    if not scenarios:
        scenarios=[dict(scenario_id=cid+'|gross-stock',source_digest=digest(row),
            modeled_mass_dynamics_available='mass_ledger' in row,
            actual_installed_mass_kg=None,actual_load_capacity=None)]
    require(len({s['scenario_id'] for s in scenarios})==len(scenarios),'duplicate scenario')
    return dict(candidate_id=cid,parent_candidate_id=parent['candidate_id'],source_digest=digest(row),
        record_kind=kind,geometry_scope='pose-specific terminal subset' if 'geometry' not in row else 'whole provisional geometry',
        CAD=bound,component_inventory=component_rows,scenario_refs=scenarios,
        assembly_order=row.get('assembly_order'),load_path=row.get('elbow_load_path',row.get('load_path')),
        actual_assembly_order_verified=False,actual_fit=None,actual_collision_free=None,
        common_purchase_listing_references=common,component_RFQs=rfqs,service_RFQs=services,
        ancestor_procurement_reference=dict(source_candidate_id=ancestor['candidate_id'],source_digest=digest(ancestor),
            ancestor_lots=ancestor['lots'],ancestor_quote_requests=ancestor['quote_requests'],
            scope='Exact ancestor arithmetic and RFQs, not installed descendant requirements. Revalidate counts, mounting, supplier and lot pricing before use; non-additive.'),
        modeled_rope_quantity_reference=None if 'nominal_full_length_each_rope_m' not in row else {
            str(n):dict(rope_count=2*n,terminal_count=4*n,
                nominal_total_length_m=None if row['nominal_full_length_each_rope_m'] is None else 2*n*row['nominal_full_length_each_rope_m'],
                actual_required_length_m=None,actual_quote_JPY=None) for n in (1,10,100)},
        missing_installed_inventory=missing,
        lot_totals={str(n):dict(robots=n,actual_complete_BOM=None,actual_complete_cost_JPY=None,
            listing_reference_is_not_complete_cost=True) for n in (1,10,100)},
        physical_gate_ids=[g['id'] for g in gates],fixture_plan=row['fixture_plan'],fault_paths=row['fault_paths'],
        transition_audit=transition_audit(parent,row),
        physical_test_budget_JPY=None,qualified_test_owner=None,actual_calibration=None,
        actual_static_capacity=None,actual_dynamic_capacity_J=None,actual_engagement_time_s=None,
        actual_assembled_stiffness_Nm_rad=None,actual_TCP_rms_m=None,actual_thermal_margin_C=None,
        actual_feasibility='unknown',physical_gates='OPEN',procurement_authorized=False,
        hardware_motion_authorized=False,manufacturing_authorized=False,release_authority=False)


def build(report,studies,directory):
    directory=Path(directory); out={}
    parents={r['candidate_id']:r for f in ('cable','belt','spur','ilm')
        for r in report['mechanism_studies'][f]['layouts']}
    for family in ('spur','ilm','belt','cable_catalogue_diagnostic','cable_support_diagnostic'):
        if family not in studies: continue
        for r in studies[family]['layouts']:
            cid=r['candidate_id']; require(cid not in out,'duplicate evidence row')
            if family=='spur': folder=Path('spur')/('wide' if cid.endswith(':lower24x6-outboard') else 'tube' if cid.endswith(':tube20x20x2') else 'solid')/r['folder']
            elif family=='ilm': folder=Path('ilm')/('R'+str(int(r['flange_radius_mm'])))
            elif family=='belt': folder=Path('belt')/r['relative_folder']
            else: folder=Path('cable')/r['relative_folder']
            ancestor=report['detail_evidence']['ledger'][r['parent_procurement_leads']['source_candidate_id']]
            out[cid]=record(r,parents[r['parent_candidate_id']],folder,directory,
                'diagnostic_only' if family.startswith('cable_') else 'independent_research_design',ancestor)
    return dict(records=out,release_authority=False,scope='Traceability, not procurement or physical approval')
