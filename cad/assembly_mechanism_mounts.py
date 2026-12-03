"""Conditional reaction mount and spring-applied brake stock alternatives.

All dimensions, material and friction sensitivities are hypotheses, not
manufacturing specifications or safety ratings.
"""
import copy
import math
from pathlib import Path
from assembly_attachment_study import part, mass_rows, rfqs, snapshot
from assembly_geometry import ROOT, _source_case
from assembly_improved_comparison import modified_retention
from assembly_pair_transition import matched_pairs
from assembly_spur_outboard import geometry as prior_spur_parts
from envelope import load_model
from integrated_elbow import model_from_rows
from harmonized_mechanical_front import tracks, canonical_boxes
from supported_spur_allocation import support_rows
from four_architecture_front import evaluate
from spur_elbow_reference import normal, stop
from spur_supported_packaging import support_reference
from webbed_spur_reference import mesh_reference
from evidence_contract import digest


def stock_replacement(g, parts):
    ids={p['id'] for p in parts}
    if len(ids)!=len(parts): raise ValueError('duplicate new stock')
    parent=copy.deepcopy(g)
    removed=[p['id'] for p in parent['components'] if p['id'] in ids]
    parent['components']=[p for p in parent['components'] if p['id'] not in ids]
    return parent,removed


def updated_ledger(old,removed,parts):
    rows=[copy.deepcopy(p) for p in old if p['name'] not in removed]
    rows.extend(r for r in mass_rows(parts) if r['owner']!='base')
    if len({(r['owner'],r['name']) for r in rows})!=len(rows): raise ValueError('duplicate mass row')
    return rows


def comparison(old,snap,parts,before_contacts,contacts):
    return matched_pairs(old['geometry'],snap['geometry'],[p['id'] for p in parts],
                         before_contacts,contacts,25)


def brake_demand(torque,inner,outer,mu,faces=2):
    if any(type(v) not in (int,float) or not math.isfinite(v) or v<=0 for v in (inner,outer,mu)) or not 0<inner<outer or type(faces)!=int or faces<1 or type(torque) not in (int,float) or not math.isfinite(torque) or torque<0:
        raise ValueError('brake sensitivity inputs')
    # Uniform pressure annulus, not a guaranteed friction radius.
    r=2/3*(outer**3-inner**3)/(outer**2-inner**2)/1000
    force=torque/(faces*mu*r)
    return dict(assumed_mu=mu,friction_face_count=faces,uniform_pressure_radius_m=r,
        clamp_force_N=force,nominal_pressure_MPa=force/(math.pi*(outer**2-inner**2)),
        actual_friction_coefficient=None,actual_clamp_force_N=None,actual_capacity_Nm=None)


def belt(report,sources,directory):
    old,=[r for r in report['followup_studies']['belt']['layouts'] if r['outboard_post_center_mm']==42.]
    seed,=[p for p in report['packages'] if p['architecture']=='belt']
    by={p['id']:p for p in old['geometry']['components']}
    if by['hold_elbow_rotor']['dimensions_mm']!=[30.,6.,15.]: raise ValueError('belt rotor source')
    # Two-sided brake: load-side rotor with extension, two stator faces,
    # pressure plate and springs supported by the upper-link frame.
    parts=[part('hold_output_spacer','fore','ring',[240.,0.,45.],[20.5,12.,15.],
                'Provisional independent rotor extension; actual bolts and shear path required'),
           part('hold_elbow_rotor','fore','ring',[240.,0.,54.],[30.,6.,15.],
                'Rotor friction faces; real friction material and attachment unknown'),
           part('hold_elbow_stator','upper','ring',[240.,0.,48.5],[50.,5.,22.],
                'Fixed reaction face; actual friction lining, flatness and strength unknown'),
           part('hold_pressure_plate','upper','ring',[240.,0.,59.],[30.,4.,22.],
                'Axially guided movable pressure plate; closed-position stock only')]
    # #133 belt snapshot did not persist its explicit contact list. Recover
    # exactly the three per-side interfaces constructed in its generator.
    before_contacts=[[a,b] for s in (-1,1) for a,b in (
        ('hold_elbow_post_'+str(s),'hold_elbow_root_'+str(s)),
        ('hold_elbow_post_'+str(s),'hold_elbow_stator'),
        ('hold_elbow_root_'+str(s),'link_upper_bridge'))]
    contacts=copy.deepcopy(before_contacts)
    # Old contact rotor/bridge replaced by the spacer path.
    contacts=[p for p in contacts if set(p)!={'hold_elbow_rotor','link_fore_bridge'}]
    contacts.extend([['hold_output_spacer','link_fore_bridge'],['hold_output_spacer','hold_elbow_rotor'],
        ['hold_elbow_stator','hold_elbow_rotor'],['hold_pressure_plate','hold_elbow_rotor']])
    for s in (-1,1):
        tag=str(s); y=s*42.
        parts.extend([part('hold_pressure_wing_'+tag,'upper','box',[240.,s*35.,59.],[12.,26.,4.],
                           'Pressure plate wing, axial guidance and antirotation required'),
                      part('hold_cap_stock_'+tag,'upper','ring',[240.,y,74.],[8.,4.,2.2],
                           'Fixed reaction cap with nominal central bore; actual release guide and fasteners unresolved'),
                      part('hold_spring_stock_'+tag,'upper','ring',[240.,y,66.5],[5.,11.,2.],
                           'Spring envelope only, no spring rate, preload or travel established',False),
                      part('hold_release_stock_'+tag,'upper','ring',[240.,y,79.],[7.,6.,2.2],
                           'Release actuator envelope only, power-off state and stroke not demonstrated',False)])
        contacts.extend([['hold_pressure_wing_'+tag,'hold_pressure_plate'],
            ['hold_spring_stock_'+tag,'hold_pressure_wing_'+tag],
            ['hold_spring_stock_'+tag,'hold_cap_stock_'+tag],
            ['hold_release_stock_'+tag,'hold_cap_stock_'+tag]])
        for side in (-1,1):
            name='hold_frame_post_'+tag+'_'+str(side)
            wing='hold_cap_wing_'+tag+'_'+str(side)
            parts.extend([part(name,'upper','box',[240.+12*side,y,61.5],[6.,8.,21.],
                              'Fixed frame post outside pressure wing; actual guide and fastening unknown'),
                          part(wing,'upper','box',[240.+10*side,y,74.],[10.,8.,4.],
                              'Cap-to-post reaction wing; actual joint unknown')])
            contacts.extend([[name,'hold_elbow_stator'],[name,wing],[wing,'hold_cap_stock_'+tag]])
    g,removed=stock_replacement(old['geometry'],parts)
    cid=old['candidate_id']+'|spring-clamp-stock-v1'
    snap=snapshot(g,cid,parts,contacts,Path(directory)/'spring_clamp')
    ledger=updated_ledger(old['mass_ledger'],removed,parts)
    model=load_model(ROOT/'config/nominal.toml')
    parent=_source_case(sources,'belt',seed['source_identity'][:2]+['G_tip_compact'])
    _,u,f=model_from_rows(model,ledger)
    common,detail=evaluate(model,ledger,dict(upper_mass_com_I=list(u),fore_mass_com_I=list(f)),tracks(),canonical_boxes(parent))
    ret=modified_retention('belt',[u,f],u[0]+f[0])
    demands=[dict(payload_kg=r['payload_kg'],static_elbow_Nm=r['static_relative_elbow_hold_Nm'],
        dynamic_energy_reference_J=r['fixed_shoulder_elbow_kinetic_plus_gravity_reference_J'],
        whole_energy_reference_J=r['whole_kinetic_plus_gravity_reference_J'],
        friction_sensitivity=[brake_demand(r['static_relative_elbow_hold_Nm'],22.,30.,mu) for mu in (.1,.2,.3)])
        for r in ret['modeled_requirements']]
    row=dict(candidate_id=cid,parent_candidate_id=old['candidate_id'],parent_source_digest=digest(old),
        replaced_ids=removed,new_stock_mass_ledger=mass_rows(parts),mass_ledger=ledger,
        modeled_link_mass_com_inertia=[u,f],before_common=old['stock_only_common_metrics'],
        stock_only_common_metrics=common,common_comparison_detail=detail,retention=ret,brake_demands=demands,
        matched_clearance=comparison(old,snap,parts,before_contacts,contacts),proposed_contacts=contacts,
        elbow_load_path=['link_fore_bridge','hold_output_spacer','hold_elbow_rotor','UNVERIFIED_FRICTION_FACES',
                         'hold_elbow_stator','hold_pressure_plate','hold_elbow_post_-1','hold_elbow_post_1','link_upper_bridge'],
        shoulder_load_path=old['shoulder_load_path'],fault_paths=old['fault_paths'],
        assembly_order=['Install load-side spacer and rotor','Fit fixed reaction plate and guide wings','Install pressure plate, spring and release units','Validate unloaded release/engagement and independently reviewed fixture'],
        RFQs=rfqs(parts),actual_spring_rate=None,actual_engagement_time_s=None,
        actual_complete_cost_JPY=None,actual_feasibility='unknown',physical_gates='OPEN',
        hardware_motion_authorized=False,procurement_authorized=False,**snap)
    return dict(layouts=[row],release_authority=False)


def spur_parts(old,post_x,before_contacts):
    by={p['id']:p for p in old['geometry']['components']}
    collar=by['reaction_collar']; ro,h,ri=collar['dimensions_mm']; z=collar['reference_center_mm'][2]
    if ro not in (24.,26.) or ri not in (16.,18.) or post_x not in (85.,105.): raise ValueError('spur geometry source')
    # Narrow collar to separate the output extension, move vertical load
    # path towards the shoulder-side sector, join via above/below-web beams.
    parts=[part('reaction_collar','upper','ring',[195.,0.,z],[ri+5.,h,ri],
                 'Reduced collar OD, actual hoop stress, split fastening and fit unresolved'),
           part('hold_output_extension','fore','ring',[240.,0.,55.5],[20.5,9.,18.],
                'Axially extended independent load-side adapter; actual fastening and shear unknown'),
           part('hold_elbow_rotor','fore','ring',[240.,0.,63.],[26.,6.,18.],
                'Raised holding rotor envelope; actual passive lock and friction face unknown'),
           part('hold_elbow_stator','upper','ring',[240.,0.,70.],[26.,6.,22.],
                'Raised holding reaction envelope; motor clearance and actual lock unknown')]
    contacts=copy.deepcopy(before_contacts)
    for s in (-1,1):
        tag=str(s); y=s*48.; col='reaction_strut_'+tag; wing='reaction_wing_'+tag; ear='reaction_root_ear_'+tag
        # Old column and bolts are relocated: those four old direct
        # interfaces are no longer intended on the new design.
        stale={frozenset(p) for p in ((col,wing),(col,ear),
            ('reaction_fastener_upper_'+tag,wing),('reaction_fastener_root_'+tag,ear))}
        contacts=[p for p in contacts if frozenset(p) not in stale]
        # Maintain former cross-wings/root seats; add longitudinal beams.
        L=195.-post_x; top=z-10.; bottom=22.
        parts.extend([part(col,'upper','box',[post_x,y,(top+bottom)/2],[20.,12.,top-bottom],
                    'Relocated support column, material and fastening unknown'),
            part(wing,'upper','box',[195.,s*(48.+ri+5.-3.)/2,z],[20.,48.-ri-5.+15.,6.],
                    'Collar cross-wing stock; bolt seats and stiffness unknown'),
            part('reaction_top_beam_'+tag,'upper','box',[(195.+post_x)/2,y,z],[L+20.,16.,20.],
                    'Longitudinal reaction beam; actual bending/torsion and joints unresolved'),
            part('reaction_bottom_beam_'+tag,'upper','box',[(195.+post_x)/2,y,19.],[L+20.,30.,6.],
                    'Root beam above base top and below fore web; actual local load transfer unknown'),
            part('reaction_root_riser_'+tag,'upper','box',[195.,y,-1.75],[20.,12.,35.5],
                    'Short root riser to former ear; actual fastening and stress concentration unknown'),
            part('reaction_fastener_upper_'+tag,'upper','ring',[post_x,y,z],[3.,6.,0.],
                    'Fastener envelope only',False),
            part('reaction_fastener_root_'+tag,'upper','ring',[post_x,y,19.],[3.,6.,0.],
                    'Fastener envelope only',False),
            part('hold_elbow_post_'+tag,'upper','box',[240.,s*42.,23.75],[12.,8.,86.5],
                    'Extended holding reaction post; actual mount and fatigue unknown'),
            part('hold_elbow_wing_'+tag,'upper','box',[240.,s*32.5,70.],[12.,27.,6.],
                    'Raised stator wing stock; actual mount unknown')])
        contacts.extend([[col,'reaction_top_beam_'+tag],[col,'reaction_bottom_beam_'+tag],
            [wing,'reaction_top_beam_'+tag],[ear,'reaction_root_riser_'+tag],
            ['reaction_root_riser_'+tag,'reaction_bottom_beam_'+tag],
            ['reaction_fastener_upper_'+tag,'reaction_top_beam_'+tag],
            ['reaction_fastener_root_'+tag,'reaction_bottom_beam_'+tag]])
    return parts,contacts


def spur(report,sources,directory):
    d=report['drive_improvements']; supported=d['spur_supported_reselection']
    sp=next(a for a in d['spur_alternatives'] if a['id']==supported['parent_candidate_id'])
    src=_source_case(sources,'spur',sp['source_identity']); parent=_source_case(sources,'belt',sp['source_identity'][:2]+['G_tip_compact'])
    model=load_model(ROOT/'config/nominal.toml'); prepared,motion=tracks(),canonical_boxes(parent)
    geom=src['geometry']; N=geom['ratio']; motor=sp['motor']; out=[]
    for old in report['followup_studies']['spur']['layouts']:
        source,=[r for r in report['next_design_studies']['attachment']['support'] if r['folder']==old['folder']]
        layout,=[l for l in supported['layouts'] if digest(l)==source['source_digest']]
        # Reconstruct the actual #133 generator's contact design from the
        # source-bound holding overlay (not a missing proposed_contacts key).
        _,before_contacts,_,_=prior_spur_parts(source['holding_overlay']['geometry'])
        expected={frozenset(p) for p in before_contacts}
        if any(r['intended_mount_interface'] != (frozenset(r['pair']) in expected)
               for r in old['new_pair_diagnostics']):
            raise ValueError('prior explicit contact evidence mismatch')
        if len(old['cases'])!=2 or {c['source_scenario_id'] for c in old['cases']}!={'bearing_spin_fraction=0.25','bearing_spin_fraction=0.75'}: raise ValueError('scenario coverage')
        # Two alternative post locations on same full four placement set.
        for x in (85.,105.):
            parts,contacts=spur_parts(old,x,before_contacts); g,removed=stock_replacement(old['geometry'],parts)
            cid=old['candidate_id']+'|relocated-reaction-v1:'+str(x)
            snap=snapshot(g,cid,parts,contacts,Path(directory)/old['folder']/str(int(x)))
            cases=[]
            for c in old['cases']:
                frac=float(c['source_scenario_id'].rsplit('=',1)[1])
                ledger=updated_ledger(c['mass_ledger'],removed,parts)
                _,spin=support_rows(layout['cartridge'],layout,frac,supported['bearing_catalogue'])
                J=geom['spin_polar_inertia_kgm2']+layout['shaft']['polar_inertia_kgm2']+spin
                alt,u,f=model_from_rows(model,ledger)
                common,detail=evaluate(model,ledger,dict(upper_mass_com_I=list(u),fore_mass_com_I=list(f)),prepared,motion,(N,J))
                cy=normal(alt,N,J,prepared); st=[stop(alt,b,N,J) for b in motion if b['kind']=='stop']
                T=max(a['transmitted_output_torque_triangle_Nm'] for a in st)
                mesh=mesh_reference(geom,T); react=support_reference(layout['placement'],mesh['normal_force_N'],T/N)
                F=react['transverse_force_N']; L=195.-x
                # New longitudinal beam single-path cantilever sensitivity,
                # intentionally separate from the former column calculation.
                cases.append(dict(scenario_id=cid+'|bearing_spin_fraction='+str(frac),source_scenario_id=c['scenario_id'],
                    source_case_digest=digest(c),mass_ledger=ledger,modeled_link_mass_com_inertia=[u,f],
                    before_common=c['stock_only_common_metrics'],stock_only_common_metrics=common,common_comparison_detail=detail,
                    mesh_reference=mesh,support_reference=react,
                    single_beam_bending_MPa=F*L/(20*16**2/6),
                    beam_sensitivity=[dict(member=name,section_width_y_mm=w,section_height_z_mm=h,
                        in_plane_bending_MPa=F*L/(h*w**2/6),
                        out_of_plane_equal_force_sensitivity_MPa=F*L/(w*h**2/6),
                        in_plane_deflection_mm={str(E):F*L**3/(3*E*(h*w**3/12)) for E in (60000.,70000.)},
                        actual_force_distribution=None,actual_strength=None)
                        for name,w,h in [('top',16.,20.),('bottom',30.,6.)]],
                    scalar_utilization=[max(a['motor_peak_shaft_Nm'] for a in cy)/motor['peak_torque_Nm'],
                    max(a['motor_rms_shaft_Nm'] for a in cy if a['payload_kg']==a['setting_kg'])/motor['rated_torque_Nm'],
                    max(a['motor_shaft_triangle_Nm'] for a in st)/motor['peak_torque_Nm']],
                    retention=modified_retention('spur',[u,f],u[0]+f[0]),actual_mount_capacity=None))
            out.append(dict(candidate_id=cid,parent_candidate_id=old['candidate_id'],parent_source_digest=digest(old),
                folder=old['folder'],post_x_mm=x,replaced_ids=removed,new_stock_mass_ledger=mass_rows(parts),
                cases=cases,matched_clearance=comparison(old,snap,parts,before_contacts,contacts),proposed_contacts=contacts,
                RFQs=rfqs(parts),reaction_path=['cartridge_outer_sleeve','reaction_collar','reaction_wing_±1','reaction_top_beam_±1','reaction_strut_±1','reaction_bottom_beam_±1','reaction_root_riser_±1','reaction_root_ear_±1','link_upper_bridge'],
                elbow_load_path=old['elbow_load_path'],assembly_order=old['assembly_order'],
                actual_complete_cost_JPY=None,actual_feasibility='unknown',physical_gates='OPEN',hardware_motion_authorized=False,procurement_authorized=False,**snap))
    if len(out)!=8: raise ValueError('spur coverage')
    return dict(layouts=out,release_authority=False)
