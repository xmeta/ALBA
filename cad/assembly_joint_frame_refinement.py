"""New stock joint geometry, not a manufactured connection or proof load."""
import copy
import hashlib
import math
from pathlib import Path

from assembly_attachment_study import part, mass_rows, rfqs, snapshot
from assembly_mechanism_mounts import stock_replacement, updated_ledger
from assembly_pair_transition import matched_pairs
from assembly_narrow_phase import POSITIVE
from assembly_improved_comparison import modified_retention, require
from assembly_geometry import ROOT, _source_case, pose_assembly, write_cad, validate_mesh
from assembly_ilm_interface import contact_sensitivity
from assembly_ilm_mount_dynamics import retention, support_force_reference
from assembly_refinement import ilm_partition, ilm_electrical
from evidence_contract import digest
from envelope import load_model
from integrated_elbow import model_from_rows
from harmonized_mechanical_front import tracks, canonical_boxes
from four_architecture_front import evaluate
from supported_spur_allocation import support_rows
from spur_elbow_reference import normal, stop
from spur_supported_packaging import support_reference
from webbed_spur_reference import mesh_reference
from direct_drive_reference import summarize


def box_joint(a,b):
    """Unposed, common-owner axis-aligned box stock: exact modeled volume/face.

    A zero-volume face joint remains boundary UNKNOWN; no weld/hole or fit proof.
    """
    require(a['shape']==b['shape']=='box' and a['attachment_group']==b['attachment_group']
        and a['rotation_z_deg']==b['rotation_z_deg']==0.,'axis-aligned box joint required')
    margins=[min(x+u/2,y+v/2)-max(x-u/2,y-v/2) for u,v,x,y in zip(a['dimensions_mm'],b['dimensions_mm'],a['reference_center_mm'],b['reference_center_mm'])]
    volume=math.prod(max(0.,x) for x in margins)
    face=0.
    if min(margins)>=-1e-8 and sum(abs(x)<=1e-8 for x in margins)==1:
        face=math.prod(x for x in margins if x>1e-8)
    return dict(overlap_lengths_mm=margins,intersection_volume_mm3=volume,nominal_face_area_mm2=face,
        actual_contact_area_mm2=None,actual_joint_capacity_N=None,actual_interference=None)


def spur_parts(base):
    require(base['candidate_id'].endswith(':lower24x6-outboard'),'wide lower parent')
    by={p['id']:p for p in base['geometry']['components']}; new=[]; joint_pairs=[]
    contacts={tuple(sorted(p)) for p in base['proposed_contacts']}
    for s in (-1,1):
        tag=str(s); riser='hold_bypass_riser_'+tag; cross='hold_bypass_root_cross_'+tag
        lower='hold_bypass_bottom_'+tag; post='hold_elbow_post_'+tag; wing='hold_elbow_wing_'+tag
        top='hold_bypass_top_'+tag
        require(by[lower]['dimensions_mm']==[212.,24.,6.] and by[post]['dimensions_mm']==[12.,12.,45.], 'parent frame stock')
        # Trim the actual modeled overlapping solids to the adjacent face.
        # All 4 new boxes preserve the existing exterior load path; intended
        # weld or bolted connection is not fabricated or qualified here.
        for k,c,d,why in ((riser,[240.,s*42.,-1.75],[12.,8.,35.5],'Riser trimmed to cross underside z16'),
                          (cross,[240.,s*56.,19.],[12.,36.,6.],'Cross ends at lower beam inward face |y|74'),
                          (post,[40.,s*80.,41.],[12.,12.,38.],'Post stops at hollow flange underside z60'),
                          (wing,[240.,s*42.,70.],[12.,56.,6.],'Wing ends at inner web face |y|70')):
            new.append(part(k,'upper','box',c,d,why+'; proposed butt joint, weld/bolt seat and fatigue unresolved'))
        inner=top+'_web_'+str(-s); flange=top+'_flange_-1'
        # Remove now-mediated direct adapter contacts, not the pair records.
        for member,cap in ((post,'rear'),(wing,'elbow')):
            contacts.discard(tuple(sorted((member,top+'_adapter_'+cap))))
        joint_pairs.extend([(riser,cross),(cross,lower),(post,flange),(wing,inner)])
    after=dict(by,**{p['id']:p for p in new})
    joints=[]
    for a,b in joint_pairs:
        before=box_joint(by[a],by[b]); now=box_joint(after[a],after[b])
        require(now['intersection_volume_mm3']==0. and now['nominal_face_area_mm2']>0.,'face joint geometry')
        joints.append(dict(pair=[a,b],owner='upper',before=before,after=now,
            joint_hypothesis='Butt contact at nominal geometry; structural joining mechanism unresolved',
            tolerance_sensitivity=[dict(assumed_normal_gap_mm=g,ideal_face_contact=(g==0.),
                actual_gap_mm=None) for g in (-.25,-.1,0.,.1,.25)],actual_fastener_or_weld_capacity=None))
    return new,[list(x) for x in sorted(contacts)],joints


def setup(base, parts, contacts, directory, suffix):
    cid=base['candidate_id']+suffix; g,removed=stock_replacement(base['geometry'],parts)
    snap=snapshot(g,cid,parts,contacts,Path(directory))
    snap['geometry']['parent_geometry_digest']=digest(base['geometry'])
    snap['geometry']['variant_source_sha256']=digest(dict(parent_geometry_digest=digest(base['geometry']),replaced_component_ids=sorted(removed),replacement_parts=parts))
    match=matched_pairs(base['geometry'],snap['geometry'],[p['id'] for p in parts],base['proposed_contacts'],contacts,25,
        extra_poses=base['matched_clearance']['poses_deg'])
    require(set(map(tuple,base['matched_clearance']['poses_deg']))<=set(map(tuple,match['poses_deg'])),'prior pose coverage')
    pose_files=[]
    for q1,q2 in ((-120.,-150.),(120.,150.)):
        require([q1,q2] in match['poses_deg'],'witness pose missing')
        folder=Path(directory)/f'q1_{int(q1)}_q2_{int(q2)}'
        paths=write_cad(pose_assembly(snap['geometry'],q1,q2),folder)
        mesh=validate_mesh(paths['obj'].read_text(encoding='utf8'))
        require(set(mesh)=={p['id'] for p in snap['geometry']['components']},'posed mesh identity')
        pose_files.append(dict(pose_deg=[q1,q2],mesh_object_count=len(mesh),files={k:dict(path=v.relative_to(directory).as_posix(),sha256=hashlib.sha256(v.read_bytes()).hexdigest()) for k,v in paths.items()}))
    gates=copy.deepcopy(base['physical_tests'])
    require(len(gates)==14 and all(g['status']=='OPEN' and g['authorized'] is False for g in gates),'physical gate scope')
    for g in gates: g['candidate_id']=cid
    return dict(candidate_id=cid,parent_candidate_id=base['candidate_id'],parent_source_digest=digest(base),
        relative_folder=Path(directory).name,replaced_ids=removed,new_stock_mass_ledger=mass_rows(parts),pose_CAD=pose_files,
        matched_clearance=match,proposed_contacts=contacts,physical_tests=gates,RFQs=rfqs(parts),
        fixture_plan=copy.deepcopy(base['fixture_plan']),fault_paths=copy.deepcopy(base['fault_paths']),
        parent_procurement_leads=copy.deepcopy(base['parent_procurement_leads']),
        acceptance_blockers=copy.deepcopy(base['acceptance_blockers']),
        actual_complete_BOM=None,actual_complete_cost_JPY=None,actual_assembled_stiffness_Nm_rad=None,
        actual_TCP_rms_m=None,actual_thermal_margin_C=None,actual_retention_capacity=None,
        actual_feasibility='unknown',physical_gates='OPEN',hardware_motion_authorized=False,procurement_authorized=False,
        **snap)


def spur(report,sources,directory):
    base,=[r for r in report['clearance_studies']['spur']['layouts'] if r['candidate_id'].endswith(':lower24x6-outboard')]
    parts,contacts,joints=spur_parts(base)
    row=setup(base,parts,contacts,Path(directory)/'spur_butt_joint','|butt-joint-stock-v1')
    d=report['drive_improvements']; supported=d['spur_supported_reselection']
    sp=next(a for a in d['spur_alternatives'] if a['id']==supported['parent_candidate_id'])
    src=_source_case(sources,'spur',sp['source_identity']); parent=_source_case(sources,'belt',sp['source_identity'][:2]+['G_tip_compact'])
    source,=[r for r in report['next_design_studies']['attachment']['support'] if r['folder']==base['folder']]
    layout,=[l for l in supported['layouts'] if digest(l)==source['source_digest']]
    model=load_model(ROOT/'config/nominal.toml'); prepared,motion=tracks(),canonical_boxes(parent)
    geom=src['geometry']; N=geom['ratio']; motor=sp['motor']; cases=[]
    for c in base['cases']:
        frac=float(c['scenario_id'].rsplit('=',1)[1]); require(frac in (.25,.75),'spin fraction')
        ledger=updated_ledger(c['mass_ledger'],row['replaced_ids'],parts)
        _,spin=support_rows(layout['cartridge'],layout,frac,supported['bearing_catalogue'])
        J=geom['spin_polar_inertia_kgm2']+layout['shaft']['polar_inertia_kgm2']+spin
        alt,u,f=model_from_rows(model,ledger)
        common,detail=evaluate(model,ledger,dict(upper_mass_com_I=list(u),fore_mass_com_I=list(f)),prepared,motion,(N,J))
        require(detail['matched_cycle_count']==24 and detail['stop_count']==192,'common coverage')
        cy=normal(alt,N,J,prepared); st=[stop(alt,b,N,J) for b in motion if b['kind']=='stop']; T=max(a['transmitted_output_torque_triangle_Nm'] for a in st)
        mesh=mesh_reference(geom,T); react=support_reference(layout['placement'],mesh['normal_force_N'],T/N)
        ret=modified_retention('spur',[u,f],u[0]+f[0]); F=max(v['static_relative_elbow_hold_Nm'] for v in ret['modeled_requirements'])/.08
        cases.append(dict(scenario_id=row['candidate_id']+'|bearing_spin_fraction='+str(frac),source_case_digest=digest(c),
            mass_ledger=ledger,modeled_link_mass_com_inertia=[u,f],before_common=c['stock_only_common_metrics'],stock_only_common_metrics=common,
            common_comparison_detail=detail,mesh_reference=mesh,support_reference=react,retention=ret,
            inherited_beam_section_sensitivity=copy.deepcopy(c['holding_frame_sensitivity']),
            joint_traction_sensitivity=[dict(pair=j['pair'],one_path_force_N=F,assumed_area_mm2=j['after']['nominal_face_area_mm2'],
                uniform_average_traction_MPa=F/j['after']['nominal_face_area_mm2'],actual_stress_MPa=None,actual_capacity_N=None) for j in joints],
            scalar_utilization=[max(a['motor_peak_shaft_Nm'] for a in cy)/motor['peak_torque_Nm'],max(a['motor_rms_shaft_Nm'] for a in cy if a['payload_kg']==a['setting_kg'])/motor['rated_torque_Nm'],max(a['motor_shaft_triangle_Nm'] for a in st)/motor['peak_torque_Nm']]))
    row.update(architecture='spur',cases=cases,joint_geometry=joints,
        assembly_order=['Fit load-side rotor extension and independent brake only after qualified fit',
            'Fit roots, trimmed risers, crosspieces and wide lower beams; qualify butt joints',
            'Fit shortened posts, hollow upper beams and inserts; qualify flange load transfer',
            'Fit trimmed stator wings to inner tube webs; qualify web load transfer and containment'],
        elbow_load_path=['link_fore_bridge','positive_fore_extension','hold_output_extension','hold_elbow_rotor','UNRESOLVED_PASSIVE_LOCK','hold_elbow_stator',
            'hold_elbow_wing_±1','hold_bypass_top_±1_inner_web / tube walls','hold_bypass_top_±1_lower_flange','hold_elbow_post_±1',
            'hold_bypass_bottom_±1','hold_bypass_root_cross_±1','hold_bypass_riser_±1','hold_elbow_root_±1','link_upper_bridge'],reaction_path=copy.deepcopy(base['reaction_path']),
        mass_scope='Removed overlapped gross stock from four boxes per side; no added joint hardware assumed. Actual weld/fastener mass and assembled load path unknown.')
    return dict(layouts=[row],release_authority=False)


def ilm_parts(base):
    R=base['flange_radius_mm']; require(R in (65.,70.),'flange radius')
    p=R+2.; by={c['id']:c for c in base['geometry']['components']}; new=[]
    for name in ('ilm_reaction_flange','hold_ilm_reaction_ring'):
        c=by[name]; a,h,i=c['dimensions_mm'];require(a==p+4.,'flange stock')
        new.append(part(name,'upper','ring',c['reference_center_mm'],[p+6.,h,i],'Widen 2 mm radial stock for larger standoff seat; actual holes/edge ligament unqualified'))
    for s in (-1,1):
        for prefix in ('ilm_flange_seat_','hold_ilm_standoff_'):
            name=prefix+str(s); c=by[name]; a,h,i=c['dimensions_mm'];require((a,i)==(3.5,2.2),'post stock')
            new.append(part(name,'upper','ring',c['reference_center_mm'],[4.5,h,i],'9 mm OD hollow support stock, 4.4 mm bore; actual fastener/fit, preload and fatigue unknown'))
    return new,copy.deepcopy(base['proposed_contacts'])


def ilm(report,sources,directory):
    import tomllib
    seed,=[p for p in report['packages'] if p['architecture']=='direct']; parent=_source_case(sources,'belt',seed['source_identity'][:2]+['G_tip_compact'])
    motor=report['drive_improvements']['direct_large_motor_sensitivity']['motor']; model=load_model(ROOT/'config/nominal.toml')
    with (ROOT/'config/nominal.toml').open('rb') as f: cfg=tomllib.load(f)
    prepared,motion=tracks(),canonical_boxes(parent); out=[]
    for base in report['clearance_studies']['ilm']['layouts']:
        R=base['flange_radius_mm']; parts,contacts=ilm_parts(base)
        row=setup(base,parts,contacts,Path(directory)/('ilm_R'+str(int(R))),'|standoff-od9-v1')
        cases=[]; L=79.2
        for c in base['cases']:
            frac=c['rotor_fraction_assumption']; partition=ilm_partition(motor,frac)
            require(frac in (.20,.25) and partition['necessary_condition_met'],'rotor fraction')
            ledger=updated_ledger(c['mass_ledger'],row['replaced_ids'],parts); alt,u,f=model_from_rows(model,ledger)
            common,detail=evaluate(model,ledger,dict(upper_mass_com_I=list(u),fore_mass_com_I=list(f)),prepared,motion)
            require(detail['matched_cycle_count']==24 and detail['stop_count']==192,'common coverage')
            metrics=summarize(alt,'relative',parent)['metrics']; force=support_force_reference(alt,motion); electric=ilm_electrical(metrics,partition)
            copper=max(r['matched_copper_loss_W'] for r in electric['scenarios']); ret=retention(u,f,metrics,cfg)
            F=max(v['static_relative_elbow_hold_Nm'] for v in ret['payload_cases'])/((R+2.)/1000)
            sens=[]
            for rad in (3.5,4.5):
                I=math.pi*(rad**4-2.2**4)/4; A=math.pi*(rad**2-2.2**2)
                for E in (60000.,70000.):
                    sens.append(dict(outer_radius_mm=rad,inner_radius_mm=2.2,assumed_E_MPa=E,area_mm2=A,I_mm4=I,one_path_force_N=F,
                        cantilever_deflection_mm=F*L**3/(3*E*I),cantilever_stress_MPa=F*L*rad/I,
                        ideal_pinned_axial_euler_load_N=math.pi**2*E*I/L**2,actual_stiffness=None,actual_strength=None))
            cases.append(dict(scenario_id=row['candidate_id']+'|rotor_fraction='+str(frac),source_case_digest=digest(c),rotor_fraction_assumption=frac,
                mass_ledger=ledger,modeled_link_mass_com_inertia=[u,f],before_common=c['after_common'],after_common=common,common_comparison_detail=detail,
                modeled_metrics=metrics,electrical_sensitivity=electric,distal_support_force_reference=force,retention=ret,
                contact_sensitivity=contact_sensitivity(metrics['stop_output_torque_triangle_Nm'][1],force['max_witness']['planar_distal_force_triangle_N'],copper),
                standoff_sensitivity=sens,actual_feasibility='unknown'))
        row.update(architecture='direct',flange_radius_mm=R,excluded_rotor_fraction=.15,cases=cases,
            support_geometry=dict(standoff_outer_diameter_mm=9.,bore_mm=4.4,length_mm=L,flange_outer_radius_mm=R+8.,
                nominal_radial_margin_to_outer_edge_mm=1.5,nominal_gap_to_housing_mm=R+2.-4.5-61.5,
                actual_hole_ligament_mm=None,actual_fastener_preload_N=None,actual_thermal_contact_resistance=None),
            elbow_load_path=copy.deepcopy(base['elbow_load_path']),assembly_order=copy.deepcopy(base['assembly_order']),
            mass_scope='Larger annular stock only; actual fastener/thread fit and mass unknown.')
        out.append(row)
    require(len(out)==2,'ILM population')
    return dict(layouts=out,release_authority=False)
