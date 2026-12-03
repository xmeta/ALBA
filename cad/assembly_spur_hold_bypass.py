"""Rear bypass for the independent elbow holding reaction. Research stock only."""
import copy
from pathlib import Path
from assembly_attachment_study import part, mass_rows, rfqs, snapshot
from assembly_mechanism_mounts import stock_replacement, updated_ledger
from assembly_pair_transition import matched_pairs
from assembly_geometry import ROOT, _source_case
from assembly_improved_comparison import modified_retention
from evidence_contract import digest
from envelope import load_model
from integrated_elbow import model_from_rows
from harmonized_mechanical_front import tracks, canonical_boxes
from four_architecture_front import evaluate
from supported_spur_allocation import support_rows
from spur_elbow_reference import normal, stop
from webbed_spur_reference import mesh_reference
from spur_supported_packaging import support_reference


def bypass_parts(old, x=40., y=80., stiffened=False, lower_wide=False):
    if (x, y) not in ((40.,80.), (55.,80.), (40.,70.)):
        raise ValueError('unregistered rear bypass study')
    if type(stiffened) is not bool or (stiffened and (x,y)!=(40.,80.)):
        raise ValueError('unregistered section')
    if type(lower_wide) is not bool or (lower_wide and not stiffened):
        raise ValueError('wide lower member requires hollow upper member')
    by={p['id']:p for p in old['geometry']['components']}
    contacts=copy.deepcopy(old['proposed_contacts']); parts=[]
    for sign in (-1,1):
        s=str(sign); post='hold_elbow_post_'+s; wing='hold_elbow_wing_'+s
        root='hold_elbow_root_'+s; riser='hold_bypass_riser_'+s
        cross='hold_bypass_root_cross_'+s; bottom='hold_bypass_bottom_'+s
        top='hold_bypass_top_'+s
        if by[post]['reference_center_mm']!=[240.,sign*42.,23.75]:
            raise ValueError('parent post identity')
        contacts=[p for p in contacts if frozenset(p) not in
                  {frozenset((post,root)),frozenset((post,wing))}]
        # The two crosspieces are above and below the fore-link stock;
        # the axial post is behind the sampled folded fore-link sector.
        parts.extend([
            part(riser,'upper','box',[240.,sign*42.,-1.25],[12.,8.,36.5],
                 'Root riser from existing holding seat; real fasteners unresolved'),
            part(cross,'upper','box',[240.,sign*(42.+y)/2,19.],[12.,y-42.+8.,6.],
                 'Lower transverse reaction member; independent mount required'),
            part(bottom,'upper','box',[(240.+x)/2,sign*(y+6. if lower_wide else y),19.],[240.-x+12.,24. if lower_wide else 12.,6.],
                 'Lower longitudinal reaction member; gross stock sensitivity'),
            part(post,'upper','box',[x,sign*y,44.5],[12.,12.,45.],
                 'Rear axial reaction post; no qualified fit or strength'),
            part(top,'upper','box',[(240.+x)/2,sign*y,70.],[240.-x+12.,12.,6.],
                 'Upper longitudinal reaction member; torsion and joint compliance unknown'),
            part(wing,'upper','box',[240.,sign*(20.+y)/2,70.],[12.,y-20.+12.,6.],
                 'Transverse fixed stator wing; actual lock mounting unknown')])
        contacts.extend([[root,riser],[riser,cross],[cross,bottom],[bottom,post]])
        if not stiffened:
            contacts.extend([[post,top],[top,wing]])
            continue
        # Four non-overlapping rectangular tube walls, not a solid proxy.
        # The original narrow post is retained to avoid the folded-tip volume.
        parts=[p for p in parts if p['id']!=top]
        walls=[]
        for a in (-1,1):
            walls.extend([
                part(top+'_flange_'+str(a),'upper','box',[(240.+x)/2,sign*y,70.+9*a],
                     [240.-x+12.,20.,2.],'20x20x2 rectangular hollow stock flange; joint unknown'),
                part(top+'_web_'+str(a),'upper','box',[(240.+x)/2,sign*y+9*a,70.],
                     [240.-x+12.,2.,16.],'20x20x2 rectangular hollow stock web; joint unknown')])
        parts.extend(walls)
        # End adapter joins the hollow tube walls to the 12 mm post/wing.
        # Keep it inside the tube bore, not overlapping the wall volume.
        for label,xx,member in [('rear',x,post),('elbow',240.,wing)]:
            cap=top+'_adapter_'+label
            parts.append(part(cap,'upper','box',[xx,sign*y,70.],[12.,16.,16.],
                              'Tube end insert stock; actual weld/bolts and fatigue unknown'))
            contacts.append([cap,member])
            contacts.extend([[cap,w['id']] for w in walls])
        contacts.extend([[top+'_flange_'+str(a),top+'_web_'+str(b)] for a in (-1,1) for b in (-1,1)])
        # The post and wing can also directly meet the tube walls.
        contacts.extend([[member,w['id']] for member in (post,wing) for w in walls])
    return parts,contacts


def generate(report,sources,directory,stiffened=False,lower_wide=False):
    """One rear bypass per original support arrangement, retaining both spin cases."""
    d=report['drive_improvements']; supported=d['spur_supported_reselection']
    sp=next(a for a in d['spur_alternatives'] if a['id']==supported['parent_candidate_id'])
    src=_source_case(sources,'spur',sp['source_identity'])
    parent=_source_case(sources,'belt',sp['source_identity'][:2]+['G_tip_compact'])
    model=load_model(ROOT/'config/nominal.toml'); prepared,motion=tracks(),canonical_boxes(parent)
    geom=src['geometry']; N=geom['ratio']; motor=sp['motor']; out=[]
    # Keep the shorter existing reaction beam alternative for each parent folder.
    for old in report['mechanism_studies']['spur']['layouts']:
        if old['post_x_mm']!=105.: continue
        # One additional structural alternative, not a repeated sweep of four
        # layouts. Preserve the previously validated solid/tube hypotheses.
        if lower_wide and old['folder']!='spur_gap22_od32': continue
        source,=[r for r in report['next_design_studies']['attachment']['support'] if r['folder']==old['folder']]
        layout,=[l for l in supported['layouts'] if digest(l)==source['source_digest']]
        parts,contacts=bypass_parts(old,stiffened=stiffened,lower_wide=lower_wide); g,removed=stock_replacement(old['geometry'],parts)
        cid=old['candidate_id']+'|hold-rear-bypass-v1:40:80'+(':tube20x20x2' if stiffened else '')+(':lower24x6-outboard' if lower_wide else '')
        snap=snapshot(g,cid,parts,contacts,Path(directory)/old['folder'])
        snap['geometry']['parent_geometry_digest']=digest(old['geometry'])
        snap['geometry']['variant_source_sha256']=digest(dict(
            parent_geometry_digest=digest(old['geometry']),replaced_component_ids=sorted(removed),replacement_parts=parts))
        comparison=matched_pairs(old['geometry'],snap['geometry'],[p['id'] for p in parts],old['proposed_contacts'],contacts,25)
        cases=[]
        if len(old['cases'])!=2 or {c['scenario_id'].rsplit('=',1)[1] for c in old['cases']}!={'0.25','0.75'}:
            raise ValueError('spin case coverage')
        for c in old['cases']:
            frac=float(c['scenario_id'].rsplit('=',1)[1]); ledger=updated_ledger(c['mass_ledger'],removed,parts)
            _,spin=support_rows(layout['cartridge'],layout,frac,supported['bearing_catalogue'])
            J=geom['spin_polar_inertia_kgm2']+layout['shaft']['polar_inertia_kgm2']+spin
            alt,u,f=model_from_rows(model,ledger)
            common,detail=evaluate(model,ledger,dict(upper_mass_com_I=list(u),fore_mass_com_I=list(f)),prepared,motion,(N,J))
            cy=normal(alt,N,J,prepared); st=[stop(alt,b,N,J) for b in motion if b['kind']=='stop']
            T=max(a['transmitted_output_torque_triangle_Nm'] for a in st)
            mesh=mesh_reference(geom,T); react=support_reference(layout['placement'],mesh['normal_force_N'],T/N)
            ret=modified_retention('spur',[u,f],u[0]+f[0])
            demand=max(v['static_relative_elbow_hold_Nm'] for v in ret['modeled_requirements'])
            # Full static torque assigned to ONE wing at its 80mm radius;
            # simple cantilever sensitivity, not a dynamic brake/frame rating.
            F=demand/.08; L=200.; w=12.; h=6.
            Ixy=(20.**4-16.**4)/12 if stiffened else h*w**3/12
            Ixz=Ixy if stiffened else w*h**3/12
            width=20. if stiffened else w; height=20. if stiffened else h
            lw=24. if lower_wide else w
            lower_Ixy=h*lw**3/12; lower_Ixz=lw*h**3/12
            sensitivity=dict(static_elbow_demand_Nm=demand,one_path_force_N=F,
                lever_arm_m=.08,longitudinal_span_mm=L,
                section='20x20x2 hollow' if stiffened else '12x6 solid',
                in_plane_bending_MPa=F*L*width/(2*Ixy),
                out_of_plane_equal_force_MPa=F*L*height/(2*Ixz),
                deflection_mm={str(E):F*L**3/(3*E*Ixy) for E in (60000.,70000.)},
                lower_section_mm=[lw,h],lower_member_sensitivity_MPa=F*L*lw/(2*lower_Ixy),
                lower_member_out_of_plane_equal_force_MPa=F*L*h/(2*lower_Ixz),
                lower_member_deflection_mm={str(E):F*L**3/(3*E*lower_Ixy) for E in (60000.,70000.)},
                lower_member_lateral_eccentricity_mm=6. if lower_wide else 0.,
                lower_member_eccentric_torsion_reference_Nm=F*(.006 if lower_wide else 0.),
                one_path_root_force_reference_N=F,one_path_root_bending_reference_Nm=F*L/1000,
                actual_fastener_preload_N=None,actual_joint_shear_capacity_N=None,
                actual_joint_rotation_rad=None,
                actual_stiffness=None,actual_strength=None,actual_load_distribution=None)
            cases.append(dict(scenario_id=cid+'|bearing_spin_fraction='+str(frac),source_scenario_id=c['scenario_id'],
                source_case_digest=digest(c),mass_ledger=ledger,modeled_link_mass_com_inertia=[u,f],
                before_common=c['stock_only_common_metrics'],stock_only_common_metrics=common,
                common_comparison_detail=detail,mesh_reference=mesh,support_reference=react,
                holding_frame_sensitivity=sensitivity,retention=ret,actual_mount_capacity=None,
                scalar_utilization=[max(a['motor_peak_shaft_Nm'] for a in cy)/motor['peak_torque_Nm'],
                    max(a['motor_rms_shaft_Nm'] for a in cy if a['payload_kg']==a['setting_kg'])/motor['rated_torque_Nm'],
                    max(a['motor_shaft_triangle_Nm'] for a in st)/motor['peak_torque_Nm']]))
        gates=copy.deepcopy(old['physical_tests'])
        if len(gates)!=14 or any(g['status']!='OPEN' for g in gates):
            raise ValueError('physical gate contract')
        for gate in gates: gate['candidate_id']=cid
        out.append(dict(candidate_id=cid,parent_candidate_id=old['candidate_id'],parent_source_digest=digest(old),
            folder=old['folder'],replaced_ids=removed,new_stock_mass_ledger=mass_rows(parts),cases=cases,
            matched_clearance=comparison,proposed_contacts=contacts,RFQs=rfqs(parts),
            reaction_path=old['reaction_path'],elbow_load_path=['link_fore_bridge','positive_fore_extension',
                'hold_output_extension','hold_elbow_rotor','UNRESOLVED_PASSIVE_LOCK','hold_elbow_stator',
                'hold_elbow_wing_±1',('hold_bypass_top_±1_adapter_elbow / walls / adapter_rear' if stiffened else 'hold_bypass_top_±1'),'hold_elbow_post_±1','hold_bypass_bottom_±1',
                'hold_bypass_root_cross_±1','hold_bypass_riser_±1','hold_elbow_root_±1','link_upper_bridge'],
            assembly_order=['Fit load-side rotor extension','Fit roots and lower reaction members',
                'Fit rear posts and upper members','Fit stator and independent lock after qualified fit'],
            architecture='spur',physical_tests=gates,fixture_plan=copy.deepcopy(old['fixture_plan']),
            fault_paths=copy.deepcopy(old['fault_paths']),parent_procurement_leads=copy.deepcopy(old['parent_procurement_leads']),
            acceptance_blockers=copy.deepcopy(old['acceptance_blockers']),
            stock_overlap_policy='Gross individual stock allocation; joint overlaps and weld/bolt/adapter fit are not subtracted or qualified. Actual installed mass and assembled stiffness remain unknown.',
            actual_complete_BOM=None,actual_assembled_stiffness_Nm_rad=None,actual_TCP_rms_m=None,
            actual_thermal_margin_C=None,actual_retention_capacity=None,
            actual_complete_cost_JPY=None,actual_feasibility='unknown',physical_gates='OPEN',
            hardware_motion_authorized=False,procurement_authorized=False,**snap))
    if len(out)!=(1 if lower_wide else 4): raise ValueError('support layout coverage')
    return dict(layouts=out,release_authority=False)
