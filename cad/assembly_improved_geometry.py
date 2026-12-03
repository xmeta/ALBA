"""Geometry-only previews of source-backed drive improvement variants.

Never infer a CAD mass match or installed feasibility from envelope geometry.
"""
import copy
import hashlib
import json
import math
import sys
from pathlib import Path

from assembly_geometry import ROOT, pose_assembly, write_cad, validate_mesh
from assembly_clearance import nominal_interfaces, write_pose_examples
from assembly_narrow_phase import diagnose
from assembly_refinement import correct_geometry, support_interfaces, issues
sys.path.insert(0,str(ROOT/'optimization'))
from evidence_contract import digest


def _variant(seed, cid, source, limitation):
    g=copy.deepcopy(seed['geometry'])
    g['parent_candidate_id']=g['candidate_id']
    g['candidate_id']=cid
    g['source_identity']=[*g['source_identity'],cid]
    g['variant_source_sha256']=digest(source)
    g['modeled_link_mass_com_inertia']=None
    g['actual_CAD_mass_kg']=None
    g['geometry_mass_match_verified']=False
    g['source_geometry_matches']['drive']=False
    g['limitations'].append(limitation)
    return g


def _ring(name, center, dims, group, source, missing, status='SOURCE_MODEL_STOCK', axis='z'):
    ro,h,ri=dims
    if not all(math.isfinite(v) for v in (*center,*dims)) or not (0<=ri<ro and h>0):
        raise ValueError('invalid variant dimensions '+name)
    return dict(id=name,role='remote_drive',shape='ring',axis=axis,center_mm=list(center),
                reference_center_mm=list(center),dimensions_mm=list(dims),rotation_z_deg=0.,
                attachment_group=group,attachment_basis='source envelope owner; internal spin and actual mounting unresolved',
                source=source,geometry_status=status,missing_geometry=missing,actual_geometry_verified=False)


def _envelope(a,name=None,group=None):
    x,y=a['xy']; lo,hi=a['z_mm']
    return _ring(name or a['name'],[240.+x,y,(lo+hi)/2],[a['ro_mm'],hi-lo,a['ri_mm']],
                 group or ('fore' if a['owner']=='fore' else 'upper'),
                 'assembly_drive_improvements supported_spur / '+a['name'],
                 'actual drawing, fits, fasteners, preload and torque transmission unresolved')


def build_supported_spur(spur_preview,supported_report,layout):
    parent=spur_preview['geometry']['candidate_id']
    if parent!=supported_report['parent_candidate_id'] or layout not in supported_report['layouts']:
        raise ValueError('supported spur source identity')
    p=layout['placement']; gap=p['motor_gap_mm']; od=layout['cartridge']['outer_diameter_mm']
    cid=parent+'|supported-spur-v1:'+json.dumps([float(gap),float(od)],separators=(',',':'))
    g=_variant(spur_preview,cid,layout,'Supported spur placement is nominal stock only; rotor spin, cartridge mounting, wheel teeth and load paths remain open.')
    parts=g['components']; by={c['id']:c for c in parts}
    # Preserve the original wheel hub/web/rim partition, not the overlapping
    # full tip-stock envelope used only for the earlier local screen.
    w,pin,motor,near,far,shaft=p['pieces']
    for name in ('spur_wheel_hub','spur_wheel_web','spur_wheel_rim'):
        c=by[name]; c['center_mm'][2]=p['gear_center_z_mm']; c['reference_center_mm']=list(c['center_mm'])
        c['source']+='; supported layout gear center from placement'
    if by['spur_wheel_hub']['dimensions_mm'][2]!=w['ri_mm'] or by['spur_wheel_rim']['dimensions_mm'][0]!=w['ro_mm']:
        raise ValueError('wheel source mismatch')
    parts[:]=[c for c in parts if c['id'] not in ('spur_motor','spur_pinion')]
    parts.extend([_envelope(pin,'spur_pinion','upper'),_envelope(motor,'spur_motor','upper'),
                  _envelope(near,'spur_support_near','upper'),_envelope(far,'spur_support_far','upper'),
                  _envelope(shaft,'spur_supported_shaft','upper'),_envelope(layout['extension']['envelope'])])
    for row in layout['cartridge']['stock_parts']:
        parts.append(_envelope(row['envelope']))
    g['source_sensitivity_cases']=[dict(assumed_bearing_spin_fraction=r['assumed_bearing_spin_fraction'],
                                        modeled_link_mass_com_inertia=r['modeled_link_mass_com_inertia'],
                                        source_case_sha256=digest(r)) for r in layout['scenarios']]
    g['variant_dimensions']=dict(motor_gap_mm=gap,cartridge_outer_diameter_mm=od,gear_center_z_mm=p['gear_center_z_mm'])
    reactions=[]
    for row in layout['scenarios']:
        sr=row['support_reference']
        force=sr['transverse_force_N']; near_force=sr['near_signed_reaction_N']; far_force=sr['far_signed_reaction_N']
        residual=near_force+far_force-force
        moment=far_force*p['support_span_mm']+force*p['gear_overhang_mm']
        if abs(residual)>1e-7 or abs(moment)>1e-5:
            raise ValueError('support equilibrium mismatch')
        reactions.append(dict(scenario_fraction=row['assumed_bearing_spin_fraction'],source_sha256=digest(row),
                              transverse_force_N=force,near_reaction_N=near_force,far_reaction_N=far_force,
                              force_balance_residual_N=residual,moment_balance_residual_Nmm=moment))
    g['support_load_path']=dict(
        transmission=['spur_motor','spur_supported_shaft','spur_pinion','spur_wheel_rim','spur_wheel_web','spur_wheel_hub','positive_fore_extension','elbow_rotor_extension','link_fore_bridge'],
        reaction=['spur_supported_shaft','spur_support_near','spur_support_far','cartridge_outer_sleeve','UNRESOLVED_CARTRIDGE_TO_UPPER_ATTACHMENT'],
        nominal_axial_stack=['spur_pinion','spur_support_near','shaft_inner_spacer','spur_support_far','spur_motor'],
        reaction_cases=reactions,actual_cartridge_fasteners=None,actual_shaft_axial_retention=None,
        actual_load_path_verified=False)
    return pose_assembly(g,0.,0.)


def build_ilm115(direct_seed,large_motor_report):
    motor=large_motor_report['motor']
    if motor['id']!='ilm115x50' or direct_seed['architecture']!='direct':
        raise ValueError('ILM source identity')
    cid=direct_seed['candidate_id']+'|ilm115x50-v1:[]'
    g=_variant(direct_seed,cid,large_motor_report,'ILM115x50 catalogue kit annular envelope centered at elbow z=0 as a placement hypothesis; split rotor/stator, attachment and axial installation unresolved.')
    g['components']=[c for c in g['components'] if c['id'] not in ('direct_rotor','direct_stator','direct_motor_kit')]
    g['components'].append(_ring('direct_motor_kit',[240.,0.,0.],
        [motor['outer_diameter_mm']/2,motor['axial_envelope_reference_mm'],motor['bore_diameter_mm']/2],
        'upper',motor['url'],'actual rotor/stator split, airgap, mounting and thermal path unknown','PROVISIONAL_ENVELOPE'))
    g['source_sensitivity_cases']=[dict(id=r['id'],rotor_fraction_assumption=r['rotor_fraction_assumption'],
                                         modeled_link_mass_com_inertia=r['modeled_link_mass_com_inertia'],
                                         source_case_sha256=digest(r)) for r in large_motor_report['cases']]
    g['variant_dimensions']=dict(motor_id=motor['id'],outer_diameter_mm=motor['outer_diameter_mm'],
                                 bore_diameter_mm=motor['bore_diameter_mm'],axial_mm=motor['axial_envelope_reference_mm'])
    # Drawing 317934.0101 sheets 1,3,4. Nominal annular stock is a separate
    # proposal, not a manufacturer housing and not included in modeled inertia.
    g['mount_reference']=dict(drawing_url=motor['drawing_url'],drawing_sheets=[1,3,4],
        housing_bore_diameter_mm=115.,housing_bore_fit='H7',housing_bore_tolerance_mm=[0.,.035],
        shaft_diameter_mm=74.,shaft_fit='h6',shaft_tolerance_mm=[-.019,0.],
        rotor_bore_fit='H7',recommended_housing_wall_strictly_above_mm=3.5,
        recommended_shaft_wall_strictly_above_mm=4.,wiring_clearance_PCB_mm=[8.,10.],
        wiring_clearance_HD_min_mm=67.9,preferred_mounting_side='A',
        actual_variant_connector_and_fit=None,actual_thermal_interface=None,
        modeled_interface_allowances_kg=[sum(r['mass_kg'] for r in c['mass_ledger']
             if r['name'] in ('ilm_upper_interface','ilm_fore_interface')) for c in large_motor_report['cases']],
        actual_mount_verified=False)
    return pose_assembly(g,0.,0.)


def ilm_mount_study(geometry,directory):
    """Generate a dimensioned stock proposal, separately from the scored model."""
    g=copy.deepcopy(geometry); source=g['mount_reference']; parts={c['id']:c for c in g['components']}
    if parts['direct_motor_kit']['dimensions_mm']!=[57.5,62.6,37.]:
        raise ValueError('motor drawing envelope mismatch')
    rows=[_ring('ilm_housing_stock_proposal',[240.,0.,0.],[61.5,52.4,57.5],'upper',
                source['drawing_url'],'A-side datum, housing bridge, fastening, thermal contact and wiring remain unresolved','PROVISIONAL_ENVELOPE'),
          _ring('ilm_shaft_sleeve_stock_proposal',[240.,0.,0.],[37.,54.2,32.],'fore',
                source['drawing_url'],'Output hub bridge, axial retention, runout and adhesive joint remain unresolved','PROVISIONAL_ENVELOPE')]
    masses=[]
    for c in rows:
        ro,h,ri=c['dimensions_mm']; volume=math.pi*(ro*ro-ri*ri)*h
        masses.append(dict(component_id=c['id'],volume_mm3=volume,assumed_density_kg_m3=2700.,
                           assumed_stock_mass_kg=volume*2700e-9,actual_mass_kg=None))
    g['components'].extend(rows)
    g['limitations'].append('Separate annular mount stock study: unmodeled mass, centered axial hypothesis; not the common dynamics model.')
    g=pose_assembly(g,0.,0.)
    interfaces=nominal_interfaces(g)
    paths=write_cad(g,directory)
    result=dict(candidate_id=g['candidate_id'],geometry=g,nominal_interfaces=interfaces,
                mesh_validation=validate_mesh(paths['obj'].read_text(encoding='utf-8')),
                cad_files={k:dict(path=v.name,sha256=hashlib.sha256(v.read_bytes()).hexdigest()) for k,v in paths.items()},
                narrow_phase=diagnose(dict(candidate_id=g['candidate_id'],geometry=g,nominal_interfaces=interfaces),9),
                stock_mass_references=masses,
                stock_mass_total_kg=sum(x['assumed_stock_mass_kg'] for x in masses),
                existing_interface_allowances_kg=source['modeled_interface_allowances_kg'],
                sleeve_to_existing_output_radial_gap_mm=32.-parts['elbow_rotor_extension']['dimensions_mm'][0],
                actual_bridge_geometry=None,actual_fit=None,actual_mount_capacity=None,
                actual_mass_match_verified=False,included_in_common_dynamics=False,
                physical_gates='OPEN',hardware_motion_authorized=False)
    result['interference_resolution']=issues(result)
    return result


def build_cable_preview(seed,variant):
    if seed['candidate_id']!=variant['parent_candidate_id'] or seed['architecture']!='cable':
        raise ValueError('rope source identity')
    cid=variant['id']
    g=_variant(seed,cid,variant,'Cable geometry uses new output annuli, straight tangent spans and mirrored shoulder drum stock envelopes; wraps, anchors, drive coupling and guide routing unresolved.')
    g['components']=[c for c in g['components'] if not c['id'].startswith(('cable_cable_','cable_drum_','cable_span_'))]
    R=variant['pitch_radius_mm']; d=variant['stock']['diameter_mm']
    for a in variant['drum_annuli']:
        lo,hi=a['z0'],a['z1']; dims=[a['ro'],hi-lo,a['ri']]
        g['components'].append(_ring('cable_'+a['name'],[240.,0.,(lo+hi)/2],dims,'fore',
            'variant drum_annuli','actual groove, anchor and retention unresolved'))
        # Base drum dimensions are extrapolated; no source mass or coupling.
        g['components'].append(_ring('shoulder_'+a['name'],[0.,0.,(lo+hi)/2],dims,'base',
            'mirrored output annuli as provisional base-drum hypothesis','base support, mass, spin, anchor and coupling unresolved','PROVISIONAL_ENVELOPE'))
    for sign,z in zip((-1,1),variant['lane_centers_mm']):
        g['components'].append(_ring('cable_span_'+str(sign),[120.,sign*R,z],[d/2,240.,0.],'upper',
            'variant pitch radius and lane center','wraps, terminations and dynamic cable shape unresolved','SOURCE_MODEL_STOCK','x'))
    g['source_sensitivity_cases']=[dict(id=variant['id'],modeled_link_mass_com_inertia=variant['modeled_link_mass_com_inertia'])]
    g['variant_dimensions']=dict(pitch_radius_mm=R,rope_diameter_mm=d,lane_centers_mm=variant['lane_centers_mm'])
    g['cable_preview_audit']=dict(actual_wrapped_cable_geometry=None,actual_anchor_geometry=None,actual_base_drum_mass=None,
        modeled_total_cable_length_m=variant['total_cable_length_m'],represented_straight_cable_length_m=.48,
        omitted_wrap_length_m=variant['total_cable_length_m']-.48,
        mirrored_base_drum_is_hypothesis=True,actual_clearance=None)
    return pose_assembly(g,0.,0.)


def export_variant(geometry,directory,max_poses=49):
    directory=Path(directory)
    geometry=correct_geometry(geometry)
    interfaces=support_interfaces(geometry,nominal_interfaces(geometry))
    package=dict(candidate_id=geometry['candidate_id'],geometry=geometry,nominal_interfaces=interfaces)
    paths=write_cad(geometry,directory)
    folded=write_pose_examples(geometry,directory/'poses')
    def metadata(p):
        return {k:dict(path=v.relative_to(directory).as_posix(),sha256=hashlib.sha256(v.read_bytes()).hexdigest()) for k,v in p.items()}
    result=dict(package,relative_folder=directory.name,mesh_validation=validate_mesh(paths['obj'].read_text(encoding='utf-8')),
                cad_files=metadata(paths),pose_cad_files={k:metadata(v) for k,v in folded.items()},
                narrow_phase=diagnose(package,max_poses),actual_feasibility='unknown',physical_gates='OPEN',hardware_motion_authorized=False)
    result['interference_resolution']=issues(result)
    if 'mount_reference' in geometry:
        result['mount_study']=ilm_mount_study(geometry,directory/'mount_study')
    return result


def generate(packages,drive_report,directory,max_poses=49):
    by={p['architecture']:p for p in packages}; out=[]; directory=Path(directory)
    supported=drive_report['spur_supported_reselection']
    for layout in supported['layouts'] if supported else []:
        g=build_supported_spur(drive_report['spur_preview'],supported,layout)
        name='spur_gap'+format(g['variant_dimensions']['motor_gap_mm'],'g')+'_od'+format(g['variant_dimensions']['cartridge_outer_diameter_mm'],'g')
        out.append(export_variant(g,directory/name,max_poses))
    out.append(export_variant(build_ilm115(by['direct'],drive_report['direct_large_motor_sensitivity']),directory/'ilm115x50',max_poses))
    selected=drive_report['cable_selected_id']
    if selected is not None:
        variant=next(v for v in drive_report['cable_variants'] if v['id']==selected)
        out.append(export_variant(build_cable_preview(by['cable'],variant),directory/'cable',max_poses))
    return dict(variants=out,variant_count=len(out),physical_gates='OPEN',hardware_motion_authorized=False)
