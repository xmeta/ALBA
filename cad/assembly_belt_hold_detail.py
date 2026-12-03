"""Provisional load-side clamp detail; no rated brake or release authority."""
import copy
from pathlib import Path
from assembly_attachment_study import part, mass_rows, rfqs, snapshot
from assembly_mechanism_mounts import stock_replacement, updated_ledger, brake_demand
from assembly_pair_transition import matched_pairs
from assembly_geometry import ROOT, _source_case
from assembly_improved_comparison import modified_retention
from envelope import load_model
from integrated_elbow import model_from_rows
from harmonized_mechanical_front import tracks, canonical_boxes
from four_architecture_front import evaluate
from evidence_contract import digest


def generate(report, sources, directory):
    old, = report['mechanism_studies']['belt']['layouts']
    gates = copy.deepcopy(old['physical_tests'])
    if len(gates) != 14 or any(g['status'] != 'OPEN' for g in gates):
        raise ValueError('physical gate scope')
    by = {p['id']: p for p in old['geometry']['components']}
    parts = []
    contacts = copy.deepcopy(old['proposed_contacts'])
    for s in (-1, 1):
        tag = str(s)
        name = 'hold_spring_stock_'+tag
        p = by[name]
        if p['reference_center_mm'][1] != s*42:
            raise ValueError('parent spring location')
        parts.append(part(name,'upper','ring',p['reference_center_mm'],p['dimensions_mm'],
                          'Compression spring proxy: coil geometry, rate, preload, fatigue and actual mass unknown',False))
        parts.append(part('hold_guide_'+tag,'upper','ring',[240.,s*42.,66.5],[1.8,15.,0.],
                          'Provisional axial guide pin stock; fit and sliding friction unknown'))
        contacts.extend([['hold_guide_'+tag,'hold_cap_stock_'+tag],['hold_guide_'+tag,'hold_pressure_wing_'+tag]])
    for name,z,face in [('lower',50.75,'hold_elbow_stator'),('upper',57.25,'hold_pressure_plate')]:
        key='hold_lining_'+name
        parts.append(part(key,'upper','ring',[240.,0.,z],[30.,0.5,22.],
                          'Lining envelope; material, wear, bonding, heat and actual mass unknown',False))
        contacts.extend([[key,face],[key,'hold_elbow_rotor']])
    parts.append(part('hold_hub_stock','fore','ring',[240.,0.,54.],[21.,6.,15.],
                      'Provisional keyed hub stock within rotor bore region; actual key, fasteners and strength unknown'))
    contacts.append(['hold_hub_stock','hold_elbow_rotor'])
    g, removed = stock_replacement(old['geometry'],parts)
    cid=old['candidate_id']+'|hold-detail-v1'
    for gate in gates: gate['candidate_id']=cid
    folder='belt_hold_detail'
    snap=snapshot(g,cid,parts,contacts,Path(directory)/folder)
    snap['geometry']['parent_geometry_digest']=digest(old['geometry'])
    snap['geometry']['variant_source_sha256']=digest(dict(
        parent_geometry_digest=digest(old['geometry']),replaced_component_ids=sorted(removed),replacement_parts=parts))
    ledger=updated_ledger(old['mass_ledger'],removed,parts)
    model=load_model(ROOT/'config/nominal.toml')
    seed,=[p for p in report['packages'] if p['architecture']=='belt']
    source=_source_case(sources,'belt',seed['source_identity'][:2]+['G_tip_compact'])
    _,u,f=model_from_rows(model,ledger)
    common,detail=evaluate(model,ledger,dict(upper_mass_com_I=list(u),fore_mass_com_I=list(f)),tracks(),canonical_boxes(source))
    ret=modified_retention('belt',[u,f],u[0]+f[0])
    demands=[]
    for r in ret['modeled_requirements']:
        for mu in (.1,.2,.3):
            d=brake_demand(r['static_relative_elbow_hold_Nm'],22.,30.,mu)
            for k in (10.,50.,100.):
                for travel in (.25,.5,1.):
                    demands.append(dict(payload_kg=r['payload_kg'],**d,assumed_rate_N_mm=k,
                        assumed_release_travel_mm=travel,per_spring_static_N=d['clamp_force_N']/2,
                        per_spring_release_N=d['clamp_force_N']/2+k*travel,
                        assumed_equal_load_sharing=True,actual_dynamic_force_N=None,
                        energy_reference_J=r['fixed_shoulder_elbow_kinetic_plus_gravity_reference_J'],
                        actual_heat_capacity_J=None,actual_life_cycles=None))
    row=dict(candidate_id=cid,parent_candidate_id=old['candidate_id'],parent_source_digest=digest(old),
        relative_folder=folder,source='Parent-bound provisional stock sensitivity; no supplier rating',
        replaced_ids=removed, new_stock_mass_ledger=mass_rows(parts),mass_ledger=ledger,
        modeled_link_mass_com_inertia=[u,f],before_common=old['stock_only_common_metrics'],
        stock_only_common_metrics=common,common_comparison_detail=detail,retention=ret,
        spring_sensitivity=demands,matched_clearance=matched_pairs(old['geometry'],snap['geometry'],
            [p['id'] for p in parts],old['proposed_contacts'],contacts,25),proposed_contacts=contacts,
        elbow_load_path=['link_fore_bridge','hold_output_spacer','hold_hub_stock','hold_elbow_rotor',
            'hold_lining_lower / hold_lining_upper','hold_elbow_stator / hold_pressure_plate',
            'hold_pressure_wing_±1 / hold_frame_post_±1_±1','hold_elbow_post_±1','hold_elbow_root_±1','link_upper_bridge'],
        shoulder_load_path=old['shoulder_load_path'],
        assembly_order=['Fit output spacer and hub/rotor stock; verify keyed and fastened output path',
            'Fit lower lining and fixed stator, upper lining and pressure plate',
            'Fit axial guide, spring and release envelope; verify actual spring and actuator travel before qualification',
            'Fit cap/frame/post/root and independently verify containment'],
        mass_scope='Gross aluminum stock guide/hub only; real spring, friction lining, release actuator, fastener and installed mass remain unknown.',
        actual_spring_rate_N_mm=None,actual_preload_N=None,actual_release_force_N=None,
        actual_engagement_time_s=None,actual_friction_coefficient=None,actual_life_cycles=None,
        actual_assembled_stiffness_Nm_rad=None,actual_TCP_rms_m=None,actual_thermal_margin_C=None,
        actual_retention_capacity=None,acceptance_blockers=copy.deepcopy(old['acceptance_blockers']),
        fixture_plan=copy.deepcopy(old['fixture_plan']),fault_paths=copy.deepcopy(old['fault_paths']),
        parent_procurement_leads=copy.deepcopy(old['parent_procurement_leads']),RFQs=rfqs(parts),
        physical_tests=gates,actual_feasibility='unknown',physical_gates='OPEN',
        actual_complete_BOM=None,actual_complete_cost_JPY=None,actual_dynamic_capacity=None,
        hardware_motion_authorized=False,procurement_authorized=False,**snap)
    return dict(layouts=[row],release_authority=False)
