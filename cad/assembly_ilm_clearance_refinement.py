"""Axial/radial refinement of ILM interface stock; no physical qualification."""
import copy
import hashlib
import tomllib
from pathlib import Path

from assembly_attachment_study import part, mass_rows, rfqs, snapshot
from assembly_geometry import ROOT, _source_case, pose_assembly, write_cad, validate_mesh
from assembly_ilm_interface import contact_sensitivity
from assembly_ilm_mount_dynamics import retention, support_force_reference, require, close
from assembly_refinement import ilm_partition, ilm_electrical
from assembly_pair_transition import matched_pairs
from assembly_narrow_phase import POSITIVE
from envelope import load_model
from integrated_elbow import model_from_rows
from harmonized_mechanical_front import tracks, canonical_boxes
from four_architecture_front import evaluate
from direct_drive_reference import summarize
from evidence_contract import digest


def refinement(base):
    """Replace provisional stock, preserving part identities and ownership."""
    g=base['geometry']
    by={p['id']:p for p in g['components']}
    radius=base['flange_radius_mm']
    require(radius in (65.,70.) and by['ilm_reaction_flange']['dimensions_mm'][0]==radius,
            'ILM flange lineage')
    pitch=radius+2.
    parts=[]
    def add(name,center,dims,why):
        p=by[name]
        require(p['geometry_status']=='PROVISIONAL_ENVELOPE' and p['shape']=='ring',
                'replace provisional rings only')
        parts.append(part(name,p['attachment_group'],'ring',center,dims,why))
    add('ilm_reaction_flange',[240.,0.,-29.2],[pitch+4.,6.,57.5],
        'Wider flange stock gives outboard fastener center; holes, ligament and load capacity unresolved')
    for s in (-1,1):
        tag=str(s)
        add('ilm_flange_seat_'+tag,[240.,s*pitch,-34.2],[3.5,4.,2.2],
            'Outboard seat under enlarged flange; bolt stack and edge margin unqualified')
        add('ilm_pad_seat_'+tag,[189.,s*18.,-34.2],[3.5,4.,2.2],
            'Underside pad seat outside motor axial envelope and guard radial envelope; through-pad joint unknown')
        add('ilm_output_seat_'+tag,[240.,s*24.,35.],[3.5,4.,2.2],
            'Inboard seat outside output collar annulus; fastener engagement and bearing fit unknown')
        add('hold_ilm_standoff_'+tag,[240.,s*pitch,13.4],[3.5,79.2,2.2],
            'Outboard post from flange top -26.2 to reaction ring underside 53; buckling and attachment unknown')
    add('hold_ilm_reaction_ring',[240.,0.,55.],[pitch+4.,4.,46.],
        'Raised reaction ring, 4 mm axial gap to output ring; actual brake envelope and rating unknown')
    add('hold_ilm_output_ring',[240.,0.,47.],[45.,4.,29.],
        'Raised output ring above fore link, bore clears existing retention envelope; separate passive mechanism unknown')
    add('hold_ilm_output_collar',[240.,0.,39.],[35.,12.,29.],
        'Annular axial extension from output bridge top 33 to output ring underside 45; actual fasteners and fatigue unknown')
    # The old direct ring/bridge contacts are now mediated by collar or pad.
    contacts={tuple(sorted(p)) for p in base['proposed_contacts']}
    for s in (-1,1):
        contacts.discard(tuple(sorted(('ilm_pad_seat_'+str(s),'link_upper_bridge'))))
    contacts.discard(tuple(sorted(('hold_ilm_output_ring','link_fore_bridge'))))
    contacts.add(tuple(sorted(('hold_ilm_output_ring','hold_ilm_output_collar'))))
    return parts,[list(p) for p in sorted(contacts)]


def source_witnesses(base):
    rows=[]
    for p in base['matched_clearance']['pairs']:
        a=p['after']
        if a and not a['intended_interface'] and a['counts'].get(POSITIVE,0):
            rows.append(dict(pair=p['pair'],count=a['counts'][POSITIVE],
                             pose_deg=a['witnesses'][POSITIVE]))
    require(sum(p['count'] for p in rows)==base['matched_clearance']['added_unclassified_positive'],
            'source positive witness coverage')
    return rows


def replace_rows(ledger,stock):
    ids={p['name'] for p in stock}
    require(len(ids)==len(stock) and all(sum(p['name']==n for p in ledger)==1 for n in ids),
            'replacement ledger identity')
    return [copy.deepcopy(p) for p in ledger if p['name'] not in ids]+copy.deepcopy(stock)


def generate(report,sources,directory):
    bases=report['mechanism_studies']['ilm']['layouts']
    require(sorted(b['flange_radius_mm'] for b in bases)==[65.,70.],'ILM population')
    seed,=[p for p in report['packages'] if p['architecture']=='direct']
    parent=_source_case(sources,'belt',seed['source_identity'][:2]+['G_tip_compact'])
    motor=report['drive_improvements']['direct_large_motor_sensitivity']['motor']
    model=load_model(ROOT/'config/nominal.toml')
    with (ROOT/'config/nominal.toml').open('rb') as f: cfg=tomllib.load(f)
    prepared,motion=tracks(),canonical_boxes(parent)
    out=[]
    for base in bases:
        require(base['actual_feasibility']=='unknown' and base['physical_gates']=='OPEN'
                and base['hardware_motion_authorized'] is False,'ILM scope')
        gates=copy.deepcopy(base['physical_tests'])
        require(len(gates)==14 and all(g['status']=='OPEN' for g in gates),'physical gates')
        cid=base['candidate_id']+'|axial-clearance-v1'
        for gate in gates: gate['candidate_id']=cid
        parts,contacts=refinement(base)
        old=base['geometry']
        ids={p['id'] for p in parts}
        original=copy.deepcopy(old)
        original['components']=[p for p in original['components'] if p['id'] not in ids]
        stock=mass_rows(parts)
        folder=Path(directory)/('R'+str(int(base['flange_radius_mm'])))
        snap=snapshot(original,cid,parts,contacts,folder)
        # snapshot takes a filtered geometry; bind the complete parent and replacement set.
        snap['geometry']['parent_geometry_digest']=digest(old)
        snap['geometry']['variant_source_sha256']=digest(dict(
            parent_geometry_digest=digest(old),replaced_component_ids=sorted(ids),replacement_parts=parts))
        match=matched_pairs(old,snap['geometry'],ids,base['proposed_contacts'],contacts,25)
        witnesses=source_witnesses(base)
        require(match['added_pair_count']==match['removed_pair_count']==0,'same pair inventory')
        pose_files=[]
        for i,(q1,q2) in enumerate(snap['sampled_poses_deg']):
            paths=write_cad(pose_assembly(snap['geometry'],q1,q2),folder/('pose_%02d'%i))
            mesh=validate_mesh(paths['obj'].read_text(encoding='utf8'))
            require(set(mesh)=={p['id'] for p in snap['geometry']['components']},'mesh coverage')
            pose_files.append(dict(pose_deg=[q1,q2],mesh_object_count=len(mesh),
                files={k:dict(path=v.relative_to(folder).as_posix(),
                    sha256=hashlib.sha256(v.read_bytes()).hexdigest()) for k,v in paths.items()}))
        cases=[]
        for src in base['cases']:
            fraction=src['rotor_fraction_assumption']
            partition=ilm_partition(motor,fraction)
            require(fraction in (.20,.25) and partition['necessary_condition_met'],'rotor case')
            ledger=replace_rows(src['mass_ledger'],stock)
            alt,u,f=model_from_rows(model,ledger)
            require(close(u[0]+f[0],sum(r['mass_kg'] for r in ledger)),'mass conservation')
            common,detail=evaluate(model,ledger,dict(upper_mass_com_I=list(u),fore_mass_com_I=list(f)),prepared,motion)
            require(detail['matched_cycle_count']==24 and detail['stop_count']==192,'common coverage')
            metrics=summarize(alt,'relative',parent)['metrics']
            force=support_force_reference(alt,motion)
            electric=ilm_electrical(metrics,partition)
            copper=max(r['matched_copper_loss_W'] for r in electric['scenarios'])
            cases.append(dict(scenario_id=cid+'|rotor_fraction='+str(fraction),source_case_digest=digest(src),
                rotor_fraction_assumption=fraction,mass_ledger=ledger,modeled_link_mass_com_inertia=[u,f],
                before_common=src['after_common'],after_common=common,common_comparison_detail=detail,
                modeled_metrics=metrics,electrical_sensitivity=electric,distal_support_force_reference=force,
                retention=retention(u,f,metrics,cfg),contact_sensitivity=contact_sensitivity(
                    metrics['stop_output_torque_triangle_Nm'][1],force['max_witness']['planar_distal_force_triangle_N'],copper),
                actual_feasibility='unknown'))
        require(sorted(c['rotor_fraction_assumption'] for c in cases)==[.20,.25],'rotor coverage')
        out.append(dict(candidate_id=cid,parent_candidate_id=base['candidate_id'],parent_digest=digest(base),
            original_geometry_digest=digest(old),architecture='direct',
            flange_radius_mm=base['flange_radius_mm'],refined_flange_radius_mm=base['flange_radius_mm']+6.,
            replaced_component_ids=sorted(ids),source_positive_witnesses=witnesses,
            matched_clearance=match,stock_mass_ledger=stock,
            gross_replacement_stock_mass_kg=sum(r['mass_kg'] for r in stock),
            stock_mass_delta_kg=sum(r['mass_kg'] for r in stock)-sum(r['mass_kg'] for r in base['cases'][0]['mass_ledger'] if r['name'] in ids),
            mass_scope='Replacement gross stock only; actuator, machining, fasteners and actual installed mass remain unknown.',
            proposed_contacts=contacts,pose_CAD=pose_files,cases=cases,excluded_rotor_fraction=.15,
            physical_tests=gates,RFQs=rfqs(parts),fixture_plan=copy.deepcopy(base['fixture_plan']),
            fault_paths=copy.deepcopy(base['fault_paths']),parent_procurement_leads=copy.deepcopy(base['parent_procurement_leads']),
            acceptance_blockers=copy.deepcopy(base['acceptance_blockers']),
            assembly_order=['Inspect flange and pad stack','Fit outboard posts and reaction ring','Fit output collar and ring','Qualify independent passive brake and containment'],
            elbow_load_path=['link_fore_bridge','ilm_output_bridge','hold_ilm_output_collar','hold_ilm_output_ring',
                'UNRESOLVED_PASSIVE_LOCK','hold_ilm_reaction_ring','hold_ilm_standoff_-1','hold_ilm_standoff_1',
                'ilm_reaction_flange','link_upper_bridge'],
            actual_complete_BOM=None,actual_complete_cost_JPY=None,actual_retention_capacity=None,
            actual_assembled_stiffness_Nm_rad=None,actual_TCP_rms_m=None,actual_thermal_margin_C=None,
            actual_feasibility='unknown',physical_gates='OPEN',hardware_motion_authorized=False,
            procurement_authorized=False,**snap))
    return dict(layouts=out,release_authority=False)
