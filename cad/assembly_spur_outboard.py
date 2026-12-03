"""Outboard reaction support and axially separated holding stock for four spur layouts."""
import copy
import math
from pathlib import Path
from assembly_attachment_study import part, mass_rows, rfqs, snapshot
from assembly_geometry import ROOT, _source_case
from assembly_improved_comparison import modified_retention
from assembly_narrow_phase import POSITIVE
from envelope import load_model
from integrated_elbow import model_from_rows
from harmonized_mechanical_front import tracks, canonical_boxes
from supported_spur_allocation import support_rows
from four_architecture_front import evaluate
from spur_elbow_reference import normal, stop
from spur_supported_packaging import support_reference
from webbed_spur_reference import mesh_reference
from evidence_contract import digest


def geometry(g):
    by={c['id']:c for c in g['components']}
    sleeve=by['cartridge_outer_sleeve']; collar=by['reaction_collar']
    x,_,z=collar['reference_center_mm']; ro=collar['dimensions_mm'][0]
    top=z-3.; bottom=-19.5
    if x!=195. or ro not in (24.,26.) or sleeve['dimensions_mm'][0] not in (16.,18.):
        raise ValueError('source support dimensions')
    parts=[]; contacts=[]; replaced=set()
    # Preserve collar, move the two load-carrying columns outside the guard.
    # Wings meet collar and root bridge; gross stock, not finished union.
    for s in (-1,1):
        tag=str(s); y=48.
        names=[f'reaction_strut_{tag}',f'reaction_fastener_upper_{tag}',f'reaction_fastener_root_{tag}']
        replaced.update(names)
        parts.extend([part(names[0],'upper','box',[x,s*y,(bottom+top)/2],[20.,12.,top-bottom],
                    'Outboard stock; material, fasteners, shear and fatigue not qualified'),
            part('reaction_wing_'+tag,'upper','box',[x,s*(y+ro-3.)/2,z],[20.,y-ro+15.,6.],
                    'Machine collar/wing joint; actual overlap removal and fastening unknown'),
            part('reaction_root_ear_'+tag,'upper','box',[x,s*(y+18.)/2,-22.5],[20.,y-18.+12.,6.],
                    'Machine root seat to bridge; verify anchor shear, local stress and bolt pattern'),
            part(names[1],'upper','ring',[x,s*y,z],[3.,6.,0.],
                    'Fastener envelope only; size/grade/preload unknown',False),
            part(names[2],'upper','ring',[x,s*y,-22.5],[3.,6.,0.],
                    'Fastener envelope only; size/grade/preload unknown',False)])
        contacts.extend([[names[0],'reaction_wing_'+tag],['reaction_wing_'+tag,'reaction_collar'],
            [names[0],'reaction_root_ear_'+tag],['reaction_root_ear_'+tag,'link_upper_bridge'],
            [names[1],'reaction_wing_'+tag],[names[2],'reaction_root_ear_'+tag]])
    # Move both holding faces above the gear. Extend fore attachment directly
    # from the existing output extension, not through the gear teeth.
    extension=by['positive_fore_extension']; end=extension['reference_center_mm'][2]+extension['dimensions_mm'][1]/2
    if end!=51.: raise ValueError('source output extension')
    replaced.update(('hold_elbow_rotor','hold_elbow_stator'))
    parts.extend([part('hold_output_extension','fore','ring',[240.,0.,52.5],[20.5,3.,18.],
                'Separate output extension joint; actual fasteners, strength and runout unknown'),
        part('hold_elbow_rotor','fore','ring',[240.,0.,57.],[26.,6.,18.],
                'Load-side rotor stock; actual lock/friction face and independent attachment unknown'),
        part('hold_elbow_stator','upper','ring',[240.,0.,64.],[26.,6.,22.],
                'Separated stator stock; actual lock fit, heat and torque capacity unknown')])
    contacts.extend([['hold_output_extension','positive_fore_extension'],['hold_output_extension','hold_elbow_rotor']])
    for s in (-1,1):
        tag=str(s); post='hold_elbow_post_'+tag; root='hold_elbow_root_'+tag
        replaced.update((post,root))
        parts.extend([part(post,'upper','box',[240.,s*42.,20.75],[12.,8.,80.5],
                    'Outboard holding reaction post; actual stiffness/fatigue and fasteners unknown'),
            part(root,'upper','box',[240.,s*30.,-21.5],[16.,32.,4.],
                    'Root mounting ear; actual joint strength unknown'),
            part('hold_elbow_wing_'+tag,'upper','box',[240.,s*32.5,64.],[12.,27.,6.],
                    'Top reaction wing; actual joint to stator and lock clearances unknown')])
        contacts.extend([[post,root],[root,'link_upper_bridge'],[post,'hold_elbow_wing_'+tag],
                         ['hold_elbow_wing_'+tag,'hold_elbow_stator']])
    if not replaced<=set(by): raise ValueError('replacement identity')
    return parts,contacts,replaced,top-bottom


def count(rows,ids=None):
    return sum(r['counts'].get(POSITIVE,0) for r in rows if not r['intended_mount_interface']
               and (ids is None or ids.intersection(r['pair'])))


def generate(report,sources,directory):
    d=report['drive_improvements']; supported=d['spur_supported_reselection']
    sp=next(a for a in d['spur_alternatives'] if a['id']==supported['parent_candidate_id'])
    src=_source_case(sources,'spur',sp['source_identity'])
    parent=_source_case(sources,'belt',sp['source_identity'][:2]+['G_tip_compact'])
    model=load_model(ROOT/'config/nominal.toml'); prepared=tracks(); motion=canonical_boxes(parent)
    geom=src['geometry']; N=geom['ratio']; motor=sp['motor']
    out=[]
    for r in report['next_design_studies']['attachment']['support']:
        h=r['holding_overlay']; old=h['geometry']; parts,contacts,replaced,L=geometry(old)
        cid=h['candidate_id']+'|outboard-separated-v1'
        g=copy.deepcopy(old); g['components']=[c for c in g['components'] if c['id'] not in replaced]
        snap=snapshot(g,cid,parts,contacts,Path(directory)/r['folder'])
        layout,=[l for l in supported['layouts'] if digest(l)==r['source_digest']]
        newstock=mass_rows(parts)
        cases=[]
        for original,hold in zip(r['cases'],h['cases']):
            frac=float(original['scenario_id'].rsplit('=',1)[1])
            if hold['scenario_id']!=original['scenario_id']: raise ValueError('scenario mismatch')
            ledger=[a for a in hold['moving_stock_sensitivity_ledger'] if a['name'] not in replaced]
            ledger+=newstock
            if len({(a['owner'],a['name']) for a in ledger})!=len(ledger): raise ValueError('duplicate ledger')
            _,spin=support_rows(layout['cartridge'],layout,frac,supported['bearing_catalogue'])
            J=geom['spin_polar_inertia_kgm2']+layout['shaft']['polar_inertia_kgm2']+spin
            alt,u,f=model_from_rows(model,ledger)
            common,detail=evaluate(model,ledger,dict(upper_mass_com_I=list(u),fore_mass_com_I=list(f)),prepared,motion,(N,J))
            cy=normal(alt,N,J,prepared); st=[stop(alt,b,N,J) for b in motion if b['kind']=='stop']
            T=max(a['transmitted_output_torque_triangle_Nm'] for a in st)
            mesh=mesh_reference(geom,T); react=support_reference(layout['placement'],mesh['normal_force_N'],T/N)
            F=react['transverse_force_N']; I=20*12**3/12
            ret=modified_retention('spur',[u,f],u[0]+f[0])
            cases.append(dict(scenario_id=cid+'|bearing_spin_fraction='+str(frac),
                source_scenario_id=original['scenario_id'],source_case_digest=digest(hold),
                mass_ledger=ledger,modeled_link_mass_com_inertia=[u,f],
                before_moving_stock_sensitivity_kg=sum(a[0] for a in hold['modeled_link_mass_com_inertia']),
                stock_only_common_metrics=common,common_comparison_detail=detail,
                mesh_reference=mesh,support_reference=react,scalar_utilization=[
                    max(a['motor_peak_shaft_Nm'] for a in cy)/motor['peak_torque_Nm'],
                    max(a['motor_rms_shaft_Nm'] for a in cy if a['payload_kg']==a['setting_kg'])/motor['rated_torque_Nm'],
                    max(a['motor_shaft_triangle_Nm'] for a in st)/motor['peak_torque_Nm']],
                previous_single_strut_bending_MPa=original['gross_single_strut_bending_MPa'],
                single_strut_bending_MPa=F*L/(20*12**2/6),
                single_strut_deflection_mm={str(E):F*L**3/(3*E*I) for E in (60000.,70000.)},
                fastener_group_reference=dict(assumed_two_paths_force_each_N=F/2,
                    single_path_force_N=F,root_bending_moment_Nm=F*L/1000,
                    actual_bolt_tension_N=None,actual_fastener_capacity=None),
                retention=ret,actual_assembled_stiffness_Nm_rad=None,actual_capacity=None))
        old_pairs=r['new_pair_diagnostics']+h['new_pair_diagnostics']
        # Prior two diagnostics have disjoint changed sets except cross pairs;
        # deduplicate by pair and preserve the hold overlay's later observation.
        old_pairs=list({tuple(sorted(a['pair'])):a for a in old_pairs}.values())
        out.append(dict(candidate_id=cid,parent_candidate_id=h['candidate_id'],folder=r['folder'],
            parent_study_digest=digest(h),original_geometry_digest=digest(old),
            replaced_component_ids=sorted(replaced),new_stock_mass_ledger=newstock,
            before_unclassified_positive=count(old_pairs,replaced),
            after_unclassified_positive=count(snap['new_pair_diagnostics']),
            count_scope='Same nine poses; before changed IDs, after changed plus added parts; not a continuous clearance guarantee.',
            cases=cases,RFQs=rfqs(parts),assembly_order=['Fit outboard root ears and columns','Fit wings and collar/bearing stack','Fit output extension and rotor','Fit independent stator wings and lock','Inspect actual fit, preload, strength and swept clearances'],
            reaction_path=['cartridge_outer_sleeve','reaction_collar','reaction_wing_-1','reaction_wing_1','reaction_strut_-1','reaction_strut_1','reaction_root_ear_-1','reaction_root_ear_1','link_upper_bridge'],
            elbow_load_path=['link_fore_bridge','positive_fore_extension','hold_output_extension','hold_elbow_rotor','UNRESOLVED_PASSIVE_LOCK','hold_elbow_stator','hold_elbow_wing_-1','hold_elbow_wing_1','hold_elbow_post_-1','hold_elbow_post_1','hold_elbow_root_-1','hold_elbow_root_1','link_upper_bridge'],
            common_cause='Output extension and bridge remain shared structural failure paths; independent containment required',
            actual_complete_BOM=None,actual_complete_cost_JPY=None,actual_feasibility='unknown',
            physical_gates='OPEN',hardware_motion_authorized=False,procurement_authorized=False,**snap))
    if len(out)!=4: raise ValueError('layout coverage')
    return dict(layouts=out,release_authority=False)
