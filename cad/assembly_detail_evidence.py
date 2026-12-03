"""Candidate detail evidence; no manufacture or release authority."""
import copy
import hashlib
import math
from pathlib import Path
from assembly_improved_comparison import compare, digest


ASSEMBLY_GROUPS = [
    ('base_structure', ('base',), 'Establish base datum and anchored reaction path'),
    ('shoulder_support', ('shoulder',), 'Fit shaft, bearings and seats to reviewed base datum'),
    ('link_structure', ('upper_link','fore_link'), 'Prepare and inspect bonded link subassemblies'),
    ('elbow_support', ('elbow_support',), 'Join upper and fore subassemblies through inspected bearing stack'),
    ('drive', ('shoulder_drive','remote_drive'), 'Install and align candidate drive and supports without energizing'),
    ('tool_and_balance', ('tool','balancer'), 'Install tool interface and independently restrained balancer'),
    ('retention', ('safety',), 'Resolve independent load-side restraints and attachment strength'),
    ('services_and_guards', ('services','guard'), 'Route services, install guarding, verify clearances'),
]
SERVICE_SCOPES = {
    'machining': 'Stock, cutting, finishing, material certification, tolerances, tooling and yield; exclude purchased kits',
    'assembly': 'Bonding, fits, fastening, alignment and integration labor; exclude machining and inspection charges',
    'inspection': 'Incoming and final dimensional, material, bond and interface metrology; exclude assembly labor',
    'logistics': 'Packaging, freight, insurance and delivery; exclude component price and separately quoted tax',
}
COMMON_COMPONENTS = {
    'RE2008UUC0':['elbow_bearing'], 'RE2508UUC0':['elbow_bearing'],
    '61903-2RS1':['J1_lower_bearing','J1_nested_bearing'],
    '61908-2RS1':['J2_lower_bearing','J2_upper_bearing'],
    'CPFT2018RC':['upper_tube_left','upper_tube_right'],
    'CPFT1816RC':['fore_tube_left','fore_tube_right'],
}


def _common_references(row, seed, components):
    """Rebind model stock and listing leads, not installed prices."""
    seed_parts={c['id']:c for c in seed['geometry']['components']}
    seed_mass={(x['owner'],x['name']):x['mass_kg'] for x in seed.get('mass_ledger',[])}
    out=[]
    for line in seed['manufacturing_readiness']['procurement_lines']:
        ids=COMMON_COMPONENTS[line['sku']]
        keys=[tuple(x) for x in line['represented_ids'] if isinstance(x,list)]
        inherited=bool(keys) and all(k in seed_mass and
            math.isclose(next((x['mass_kg'] for x in (s['mass_ledger'] or [])
                                if (x['owner'],x['name'])==k),-1.),seed_mass[k],rel_tol=1e-10,abs_tol=1e-12)
            for k in keys for s in row['model_scenarios'])
        same_geometry=all(i in components and all(components[i][k]==seed_parts[i][k]
                              for k in ('shape','axis','dimensions_mm','reference_center_mm','source'))
                          for i in ids)
        if not (same_geometry and (not keys or inherited)):
            scope='UNVERIFIED_INHERITED_LEAD'
        else:
            scope='MATCHED_MODEL_STOCK_LISTING_REFERENCE'
        out.append(dict(sku=line['sku'],candidate_id=row['id'],source_candidate_id=seed['candidate_id'],
                        represented_component_ids=ids if same_geometry else [],
                        proposed_component_ids=ids,source_ledger_rows=[list(k) for k in keys],
                        inherited_moving_stock_match=inherited if keys else None,geometry_match=same_geometry,
                        observation=copy.deepcopy(line['observation']),source_line_digest=digest(line),
                        quantity_per_robot_reference=line['quantity_required'],cut_length_mm=line['cut_length_mm'],
                        lots=copy.deepcopy(line['lots']),evidence_scope=scope,actual_quote_JPY=None,
                        actual_installed_cost_JPY=None))
    return out


def _drive_refs(x, components, family):
    name=x['name']; mapping={
        'spur_motor_stator':['spur_motor'],'spur_motor_rotor':['spur_motor'],
        'spur_pinion_blank':['spur_pinion'],'spur_wheel_blank':['spur_wheel_hub','spur_wheel_web','spur_wheel_rim'],
        'spur_supported_shaft_stock':['spur_supported_shaft'],'positive_fore_extension':['positive_fore_extension'],
        'cartridge_outer_sleeve':['cartridge_outer_sleeve'],'cartridge_outer_spacer':['cartridge_outer_spacer'],
        'shaft_inner_spacer':['shaft_inner_spacer'],
        'ilm_rotor_hypothesis':['direct_motor_kit'],'ilm_stator_hypothesis':['direct_motor_kit'],
        'opposed_cable_pair':['cable_span_-1','cable_span_1'],
    }
    for i,tag in ((0,'near'),(1,'far')):
        for part in ('spin','fixed'):
            mapping[f'support_bearing_{i}_effective_{part}']=['spur_support_'+tag]
    if name.startswith(('cable_drum_','cable_guide_')):
        mapping[name]=['cable_'+name]
    if name=='two trimmed tubes':
        mapping[name]=[x['owner']+'_tube_left',x['owner']+'_tube_right']
    if name in ('ring_catalogue_upper','ring_catalogue_fore'):
        mapping[name]=['elbow_bearing']
    ids=mapping.get(name,[])
    # Multiple modeled rows can refer to a single physical purchased kit;
    # refs never imply a physical quantity or duplicate price.
    return ids if ids and all(i in components for i in ids) else []


def _assembly(components):
    order=[]
    by_role={role:stage for stage,roles,_ in ASSEMBLY_GROUPS for role in roles}
    for stage,roles,scope in ASSEMBLY_GROUPS:
        order.append(dict(stage=stage,component_refs=sorted(k for k,c in components.items() if c['role'] in roles),
                          scope=scope,depends_on=[x['stage'] for x in order[-1:]],
                          actual_sequence_approved=False,actual_work_units=None))
    unmatched=sorted(k for k,c in components.items() if c['role'] not in by_role)
    if unmatched:
        order.append(dict(stage='unresolved',component_refs=unmatched,scope='Resolve assembly ownership and order',
                          depends_on=[],actual_sequence_approved=False,actual_work_units=None))
    return order,by_role


def _fixtures(gate):
    stages=[
        ('review','Fixture/load-path review',['dimensioned mounting and containment drawings','independent structural review'],
         'Approved fixture limits, independent reaction path and containment required before testing'),
        ('static','Isolated load-side static hold',['calibrated torque/load cell','angle encoder','displacement indicator'],
         'Power-off retention under approved candidate load; compare pre/post zero shift, drag and permanent set'),
        ('engagement','Guarded engagement characterization',['calibrated torque and speed transducers','synchronized event recorder','temperature sensors'],
         'Record delay, travel, dissipated energy and temperature; candidate thresholds require approval'),
        ('broken_path','Separately contained disconnected-drive verification',['calibrated load cell','angle/displacement recorder','independent catch'],
         'No reliance on disconnected transmission; independent retention or verified containment required'),
        ('acceptance','Independent acceptance review',['calibration certificates','measurement uncertainty and pre/post records'],
         'Independent sign-off against approved limits; simulation does not close gate'),
    ]
    return [dict(stage=k,scope=s,equipment=e,acceptance_requirement=a,
                 acceptance_source='Issue #4; docs/11-validation-safety.adoc; docs/16-power-loss-and-load-path.adoc; results/release_gate_status.txt',
                 source_gate_requirement=gate.get('required_test',gate['original_requirement']),approved_numeric_thresholds=None,
                 calibration_record=None,measurement_uncertainty=None,actual_result=None,
                 status='OPEN',authorized=False) for k,s,e,a in stages]


def detail_evidence(report, cad_root=None):
    comparison = compare(report)
    if digest(report.get('improved_comparison')) != digest(comparison):
        raise ValueError('comparison lineage mismatch')
    root = Path(cad_root).resolve() if cad_root is not None else None
    seeds = {p['candidate_id']:p for p in report['packages']}
    previews = {p['candidate_id']:p for p in report['improved_cad']['variants']}
    if len(previews) != len(report['improved_cad']['variants']):
        raise ValueError('duplicate CAD identity')
    bare=report['drive_improvements']['spur_preview']
    if bare is not None:
        bare_id=bare['geometry']['candidate_id']
        if bare_id!=report['drive_improvements']['spur_selected_id']:
            raise ValueError('bare spur CAD identity')
        if bare_id not in seeds and bare_id not in previews:
            previews[bare_id]=dict(bare,preview_root='spur_study')
    out = {}
    for cid,r in comparison['ledger'].items():
        p = seeds.get(cid) or previews.get(cid)
        geo = p['geometry'] if p else None
        components = {} if geo is None else {c['id']:c for c in geo['components']}
        if geo is not None and (geo['candidate_id'] != cid or len(components)!=len(geo['components'])):
            raise ValueError('CAD identity mismatch')
        files=[]
        if p:
            for kind,ref in p['cad_files'].items():
                path=(Path('improved')/p['relative_folder'] if 'relative_folder' in p else Path(p.get('preview_root','')))/ref['path']
                checked=False
                if root is not None:
                    resolved=(root/path).resolve()
                    if not resolved.is_relative_to(root) or hashlib.sha256(resolved.read_bytes()).hexdigest()!=ref['sha256']:
                        raise ValueError('CAD file digest mismatch')
                    checked=True
                files.append(dict(kind=kind,path=path.as_posix(),sha256=ref['sha256'],bytes_verified=checked))
        scenarios=[]
        for s in r['model_scenarios']:
            rows=s['mass_ledger']
            ownership=[]
            if rows is not None:
                if not math.isclose(sum(x['mass_kg'] for x in rows),s['modeled_moving_mass_kg'],rel_tol=1e-10,abs_tol=1e-12):
                    raise ValueError('mass ledger mismatch')
                for x in rows:
                    # Exact stock-row identity only, never infer from similar names.
                    matches=[c['id'] for c in components.values() if c.get('source')=='candidate-specific upstream dimensioned stock row '+x['name']]
                    derived=_drive_refs(x,components,r['family'])
                    matches=derived or matches
                    ownership.append(dict(source_identity=[x['owner'],x['name']],modeled_mass_kg=x['mass_kg'],
                                          candidate_component_refs=matches,actual_ownership_verified=False,
                                          status='MODEL_REFERENCE_ONLY' if matches else 'UNRESOLVED',
                                          mapping_basis='explicit model stock/aggregate reference' if derived else
                                          'exact dimensioned stock name' if matches else 'no proven mapping'))
            holds=[]
            for h in s['retention']['modeled_requirements']:
                # Separate assumed shoulder radius and local elbow brake
                # effective radius. The elbow face radii fit the placeholder
                # radial extent only; attachment and swept fit are unproven.
                radius=.05; elbow_radius=.02
                holds.append(dict(payload_kg=h['payload_kg'],assumed_effective_radius_m=radius,
                                  assumed_elbow_effective_radius_m=elbow_radius,
                                  shoulder_relative_hold_Nm=h['static_relative_shoulder_hold_Nm'],
                                  elbow_local_hold_Nm=h['static_relative_elbow_hold_Nm'],
                                  shoulder_tangential_force_N=h['static_relative_shoulder_hold_Nm']/radius,
                                  elbow_tangential_force_N=h['static_relative_elbow_hold_Nm']/elbow_radius,
                                  assumed_two_face_elbow_clamp_force_N=[
                                      dict(mu=mu,force_N=h['static_relative_elbow_hold_Nm']/(2*mu*elbow_radius))
                                      for mu in (.1,.2,.3)],
                                  whole_model_energy_reference_J=h['whole_kinetic_plus_gravity_reference_J'],
                                  elbow_energy_reference_J=h.get('fixed_shoulder_elbow_kinetic_plus_gravity_reference_J'),
                                  actual_device_capacity=None,actual_mount_strength=None))
            scenarios.append(dict(id=s['id'],source_digest=s['source_digest'],mass_ledger_digest=digest(rows) if rows is not None else None,
                                  modeled_mass_kg=s['modeled_moving_mass_kg'],ownership=ownership,
                                  model_validity='REJECTED_INERTIA_HYPOTHESIS' if s['model'].get('rotor_partition_check',{}).get('necessary_condition_met') is False else 'CONDITIONAL_MODEL_ONLY',
                                  ledger_available=rows is not None,retention_requirements=holds))
        procurement=r['procurement']
        seed=next(p for p in seeds.values() if p['architecture']==r['architecture'])
        common=_common_references(r,seed,components)
        hold=components.get('load_retention')
        retention_layout=dict(elbow_placeholder_component_id=hold['id'] if hold else None,
                              elbow_placeholder_center_mm=hold['reference_center_mm'] if hold else None,
                              elbow_placeholder_dimensions_mm=hold['dimensions_mm'] if hold else None,
                              shoulder_reaction_path=['base structure','independent stationary brake mount','load-side upper link'],
                              elbow_reaction_path=['upper structural attachment','normally applied brake','independent fore-link attachment'],
                              proposed_elbow_face_radii_mm=[15.,25.],assumed_effective_radius_mm=20.,
                              common_cause='Separate rotor-to-fore and stator-to-upper attachment and containment; verify failure of shared joint structure, power, command and encoder.',
                              actual_fit=None,actual_load_path_verified=False,actual_brake_SKU=None,
                              actual_mount_mass_kg=None,actual_cost_JPY=None)
        assembly_order,by_role=_assembly(components)
        services=[dict(part='service:'+k,recipient=None,source='candidate CAD / BOM and '+k+' scope',
                       candidate_id=cid,required_specification=scope,decision_impact='Resolve '+k+' cost and readiness',
                       lots={n:dict(robot_count=int(n),actual_work_units=None,actual_quote_JPY=None) for n in ('1','10','100')},
                       sent=False,actual_quote_JPY=None) for k,scope in SERVICE_SCOPES.items()]
        fastener=dict(part='load-path fasteners and retainers',recipient=None,source='candidate assembly and manufacturer fits',
                      required_specification='Joint drawing, screw grade/size/count, thread engagement, preload, locking, shear/tension fatigue and inspection',
                      decision_impact='Mount strength, assembly mass and installed cost',
                      lots={n:dict(robot_count=int(n),actual_quantity=None,actual_quote_JPY=None) for n in ('1','10','100')},
                      sent=False,actual_quote_JPY=None)
        gate=next(g for g in r['physical_tests'] if g['id']=='joint_safety')
        lots={}
        for n in ('1','10','100'):
            # Keep separate evidence categories; never add overlapping concepts.
            lots[n]=dict(seed_partial_listing=copy.deepcopy((procurement.get('lot_requirements') or {}).get(n)) if cid in seeds else None,
                         variant_quantity_or_listing=copy.deepcopy((procurement.get('lot_requirements') or {}).get(n)) if cid not in seeds else None,
                         conceptual_motor_listing=copy.deepcopy(procurement.get('concept_motor_lots',{}).get('lots',{}).get(n)),
                         retention_concept_quantity=dict(shoulder= int(n),elbow=int(n)),
                         common_stock_listing_references=[dict(sku=x['sku'],evidence_scope=x['evidence_scope'],
                                                               lot=copy.deepcopy(x['lots'][n])) for x in common],
                         fastener_quote_JPY=None,
                         service_quotes={k:dict(actual_work_units=None,actual_quote_JPY=None) for k in SERVICE_SCOPES},
                         retention_quote_JPY=None,complete_cost_JPY=None,combined_subtotal_JPY=None)
        out[cid]=dict(candidate_id=cid,source_identity=r['source_identity'],source_digest=r['source_digest'],
                      cad_geometry_digest=digest(geo) if geo else None,cad_files=files,cad_available=geo is not None,
                      component_BOM=[dict(component_id=k,source=c.get('source'),dimensions_mm=c.get('dimensions_mm'),
                                          role=c['role'],assembly_stage=by_role.get(c['role'],'unresolved'),
                                          modeled_kinematic_owner=c.get('attachment_group'),actual_mass_owner=None,
                                          attachment_requirements=c.get('missing_geometry'),actual_attachment_verified=False,
                                          actual_quantity=None,actual_cost_JPY=None) for k,c in sorted(components.items())],
                      assembly_order=assembly_order,service_RFQs=services,common_stock_references=common,
                      scenarios=scenarios,lots=lots,quote_requests=copy.deepcopy(r['quote_requests'])+services+[fastener,
                          dict(part='independent normally-applied shoulder load-side and elbow-local retention',recipient=None,source='Issue #4',sent=False,actual_quote_JPY=None,decision_impact='Resolve rated holding, mounting, dynamic engagement and containment')],
                      retention_concept='Normally applied downstream shoulder restraint and elbow-local restraint bridging upper/fore structure; independent of failed transmission; mounting and common-cause independence unverified',
                      retention_layout=retention_layout,
                      fixture_plan=_fixtures(gate),
                      decision_dependencies=r['verification_gaps'],physical_tests=r['physical_tests'],
                      actual_complete_cost_JPY=None,actual_complete_BOM=None,physical_gates='OPEN',hardware_motion_authorized=False)
    return dict(version='alba-detail-evidence-v1',ledger=out,candidate_count=len(out),scenario_count=sum(len(x['scenarios']) for x in out.values()),
                physical_gates='OPEN',hardware_motion_authorized=False,procurement_authorized=False,release_authority=False)
