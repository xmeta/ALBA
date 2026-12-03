"""Follow-up ILM interface stock, contact and independent holding hypotheses."""
import copy
import hashlib
import math
import tomllib
from pathlib import Path

from assembly_attachment_study import part, mass_rows, rfqs, snapshot
from assembly_geometry import ROOT, _source_case, pose_assembly, write_cad, validate_mesh
from assembly_ilm_mount_dynamics import retention, support_force_reference, require, close
from assembly_refinement import ilm_partition, ilm_electrical
from envelope import load_model
from integrated_elbow import model_from_rows
from harmonized_mechanical_front import tracks, canonical_boxes
from four_architecture_front import evaluate
from direct_drive_reference import summarize
from evidence_contract import digest


def interface_parts(radius):
    require(radius in (65.,70.), 'bridge radius')
    parts=[]; contacts=[]
    def add(name,owner,shape,center,dims,reason,*mates):
        parts.append(part(name,owner,shape,center,dims,reason))
        contacts.extend([[name,m] for m in mates])
    # Bolt seats outside the motor envelope; gross stock, bore represented.
    pitch=(radius+57.5)/2
    for sign in (-1,1):
        tag=str(sign)
        add('ilm_flange_seat_'+tag,'upper','ring',[240.,sign*pitch,-34.2],
            [3.5,4.,2.2],'M4-class clearance hypothesis; grade, edge distance, thread engagement and preload unknown',
            'ilm_reaction_flange')
        add('ilm_pad_seat_'+tag,'upper','ring',[195.,sign*18.,-17.5],
            [5.,4.,2.2],'Pad/root fastener seat, actual through hole and reaction path unverified',
            'link_upper_bridge','ilm_reaction_pad_'+tag)
        add('ilm_output_seat_'+tag,'fore','ring',[240.,sign*28.,35.],
            [5.,4.,2.2],'Output bridge fastener seat; actual attachment, runout and fatigue unknown',
            'ilm_output_bridge')
        # Independent brake reaction standoffs to housing flange outside kit.
        add('hold_ilm_standoff_'+tag,'upper','ring',[240.,sign*pitch,8.],
            [3.5,68.,2.2],'Reaction post envelope; independently rated joint and bolt stack required',
            'ilm_reaction_flange','hold_ilm_reaction_ring')
    add('hold_ilm_reaction_ring','upper','ring',[240.,0.,44.],
        [radius,4.,46.],'Independent holding stator mount ring; brake actuator and attachment unknown',
        'hold_ilm_standoff_-1','hold_ilm_standoff_1')
    add('hold_ilm_output_ring','fore','ring',[240.,0.,41.],
        [45.,4.,20.5],'Load-side rotor mount, independently attached to fore structure; friction or latch rating unknown',
        'link_fore_bridge')
    add('hold_ilm_output_collar','fore','ring',[240.,0.,35.],
        [25.,4.,18.],'Output collar stock; independent retention attachment and actual axial lock unknown',
        'ilm_output_bridge','link_fore_bridge')
    return parts,contacts


def contact_sensitivity(torque, force, copper):
    """Hypothetical contact values, no claim of installed stiffness or heat flow."""
    require(all(type(x) in (int,float) and math.isfinite(x) and x>=0
                for x in (torque,force,copper)), 'contact demand')
    return dict(
        structural=[dict(assumed_interface_K_Nm_rad=k, assumed_radial_K_N_m=r,
                         torque_twist_rad=torque/k, force_displacement_m=force/r)
                    for k,r in ((1000.,1e5),(5000.,1e6),(10000.,1e7))],
        thermal=[dict(assumed_winding_to_housing_K_W=a,assumed_housing_to_ambient_K_W=b,
                      copper_only_temperature_rise_K=copper*(a+b))
                 for a in (.1,.5,1.) for b in (.5,1.,2.)],
        assumption='Independent lumped contact hypotheses; thermal sum is a conditional copper-only path, not actual series network or temperature prediction.',
        actual_contact_stiffness=None,actual_contact_thermal_resistance_K_W=None,
        actual_thermal_margin_C=None,actual_fastener_capacity=None)


def generate(report,sources,directory):
    bridge=report['followup_studies']['ilm']['layouts']
    seed,=[p for p in report['packages'] if p['architecture']=='direct']
    motor=report['drive_improvements']['direct_large_motor_sensitivity']['motor']
    parent=_source_case(sources,'belt',seed['source_identity'][:2]+['G_tip_compact'])
    model=load_model(ROOT/'config/nominal.toml')
    with (ROOT/'config/nominal.toml').open('rb') as f: cfg=tomllib.load(f)
    prepared,motion=tracks(),canonical_boxes(parent)
    out=[]
    for base in bridge:
        require(base['actual_feasibility']=='unknown' and base['physical_gates']=='OPEN'
                and base['hardware_motion_authorized'] is False, 'bridge scope')
        gates=copy.deepcopy(base['physical_tests'])
        require(len(gates)==14 and all(x['status']=='OPEN' for x in gates),'physical gates')
        g=base['geometry']
        flange,=[p for p in g['components'] if p['id']=='ilm_reaction_flange']
        radius=flange['dimensions_mm'][0]
        require(g['candidate_id']==base['candidate_id'] and radius in (65.,70.),'bridge identity')
        parts,contacts=interface_parts(radius)
        added=mass_rows(parts)
        cid=base['candidate_id']+'|interface-hold-v1'
        folder=Path(directory)/('R'+str(int(radius)))
        snap=snapshot(g,cid,parts,contacts,folder)
        pose_files=[]
        for i,(q1,q2) in enumerate(snap['sampled_poses_deg']):
            paths=write_cad(pose_assembly(snap['geometry'],q1,q2),folder/('pose_%02d'%i))
            mesh=validate_mesh(paths['obj'].read_text(encoding='utf8'))
            pose_files.append(dict(pose_deg=[q1,q2],mesh_object_count=len(mesh),
                files={k:dict(path=str(v.relative_to(folder)).replace('\\','/'),
                              sha256=hashlib.sha256(v.read_bytes()).hexdigest()) for k,v in paths.items()}))
        cases=[]
        fractions=[]
        for src in base['cases']:
            fraction=float(src['scenario_id'].rsplit('=',1)[1]); fractions.append(fraction)
            require(fraction in (.20,.25) and ilm_partition(motor,fraction)['necessary_condition_met'],'rotor case')
            ledger=copy.deepcopy(src['mass_ledger'])+copy.deepcopy(added)
            require(len({(r['owner'],r['name']) for r in ledger})==len(ledger),'duplicate ledger')
            alt,u,f=model_from_rows(model,ledger)
            require(close(u[0]+f[0],src['after_common']['moving_allocation_kg']+
                          sum(r['mass_kg'] for r in added)),'gross mass conservation')
            metrics=summarize(alt,'relative',parent)['metrics']
            common,detail=evaluate(model,ledger,dict(upper_mass_com_I=list(u),fore_mass_com_I=list(f)),prepared,motion)
            force=support_force_reference(alt,motion)
            electric=ilm_electrical(metrics,ilm_partition(motor,fraction))
            copper=max(r['matched_copper_loss_W'] for r in electric['scenarios'])
            cases.append(dict(scenario_id=cid+'|rotor_fraction='+str(fraction),source_case_digest=digest(src),
                rotor_fraction_assumption=fraction,mass_ledger=ledger,modeled_link_mass_com_inertia=[u,f],
                before_common=src['after_common'],after_common=common,common_comparison_detail=detail,
                modeled_metrics=metrics,electrical_sensitivity=electric,distal_support_force_reference=force,
                retention=retention(u,f,metrics,cfg),contact_sensitivity=contact_sensitivity(
                    metrics['stop_output_torque_triangle_Nm'][1],force['max_witness']['planar_distal_force_triangle_N'],copper),
                actual_feasibility='unknown'))
        require(sorted(fractions)==[.20,.25],'rotor scenario coverage')
        out.append(dict(candidate_id=cid,parent_candidate_id=base['candidate_id'],parent_digest=digest(base),
            flange_radius_mm=radius,stock_mass_ledger=added,
            gross_additional_stock_mass_kg=sum(r['mass_kg'] for r in added),
            mass_scope='Gross separate stock; overlap, holes, actual brake actuator and fastener masses unresolved.',
            proposed_contacts=contacts,pose_CAD=pose_files,cases=cases,excluded_rotor_fraction=.15,
            physical_tests=gates,RFQs=rfqs(parts),actual_complete_BOM=None,actual_complete_cost_JPY=None,
            actual_retention_capacity=None,actual_feasibility='unknown',physical_gates='OPEN',
            hardware_motion_authorized=False,procurement_authorized=False,**snap))
    require(sorted(x['flange_radius_mm'] for x in out)==[65.,70.],'bridge population')
    return dict(layouts=out,release_authority=False)
