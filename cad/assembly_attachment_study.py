"""Dimensioned stock attachment studies, not fabrication or proof-test approval."""
import copy
import hashlib
import math
from pathlib import Path

from assembly_geometry import pose_assembly, write_cad, validate_mesh, _source_case
from assembly_clearance import nominal_interfaces
from assembly_narrow_phase import diagnose, SEPARATED
from assembly_improved_comparison import modified_retention
from envelope import ROOT, load_model
from integrated_elbow import model_from_rows
from four_architecture_front import evaluate
from harmonized_mechanical_front import tracks, canonical_boxes
from supported_spur_allocation import support_rows
from spur_elbow_reference import normal, stop
from spur_supported_packaging import support_reference
from webbed_spur_reference import mesh_reference
from evidence_contract import digest


DENSITY = 2700.  # explicit stock calculation assumption, not purchased material


def part(name, owner, shape, center, dims, reason, mass_stock=True):
    if (owner not in ('base','upper','fore') or shape not in ('box','ring')
            or len(center)!=3 or len(dims)!=3
            or not all(type(x) in (float,int) and math.isfinite(x) for x in (*center,*dims))
            or (shape=='box' and min(dims)<=0)
            or (shape=='ring' and not (0<=dims[2]<dims[0] and dims[1]>0))):
        raise ValueError('invalid attachment stock')
    return dict(id=name,role='safety' if name.startswith('hold_') else 'remote_drive',
                shape=shape,axis='z',center_mm=list(center),reference_center_mm=list(center),
                dimensions_mm=list(dims),rotation_z_deg=0.,attachment_group=owner,
                attachment_basis='proposed stock mounting, not qualified',
                geometry_status='PROVISIONAL_ENVELOPE',source='attachment-study-v1 assumed stock',
                missing_geometry=reason,actual_geometry_verified=False,
                count_in_nominal_stock_mass=mass_stock)


def mass_rows(parts):
    rows=[]
    for c in parts:
        if not c['count_in_nominal_stock_mass']: continue
        owner=c['attachment_group']; x,y,_=c['reference_center_mm']; a,b,d=c['dimensions_mm']
        if c['shape']=='box': volume=a*b*d; r2=(a*a+b*b)/12
        else: volume=math.pi*(a*a-d*d)*b; r2=(a*a+d*d)/2
        m=volume*DENSITY*1e-9
        rows.append(dict(name=c['id'],owner=owner,mass_kg=m,x_m=(x-(240 if owner=='fore' else 0))/1000,
                         y_m=y/1000,I_com_kgm2=m*r2*1e-6,
                         assumed_density_kg_m3=DENSITY,volume_mm3=volume,actual_mass_kg=None))
    return rows


def rfqs(parts):
    return [dict(part=c['id'],source=c['source'],required_specification=c['missing_geometry'],
                 nominal_stock_dimensions_mm=c['dimensions_mm'],actual_SKU=None,
                 lots={str(n):dict(model_envelope_count=n,actual_required_quantity=None,actual_quote_JPY=None)
                       for n in (1,10,100)},sent=False,actual_quote_JPY=None,
                 decision_impact='Resolve geometry, mass, attachment and strength before actual capacity/cost comparison')
            for c in parts]


def snapshot(parent, cid, parts, contacts, directory):
    g=copy.deepcopy(parent); g['parent_candidate_id']=parent['candidate_id']; g['candidate_id']=cid
    g['parent_geometry_digest']=digest(parent)
    g['source_identity']=[*parent['source_identity'],cid]
    g['variant_source_sha256']=digest(dict(parent_geometry_digest=g['parent_geometry_digest'],added_parts=parts))
    g['modeled_link_mass_com_inertia']=None
    g['source_geometry_matches']={k:False for k in g.get('source_geometry_matches',{})}
    if len({c['id'] for c in g['components']+parts})!=len(g['components'])+len(parts):
        raise ValueError('duplicate attachment component')
    g['components'].extend(parts)
    g['actual_CAD_mass_kg']=None; g['geometry_mass_match_verified']=False
    g=pose_assembly(g,0.,0.)
    interfaces=nominal_interfaces(g)
    narrow=diagnose(dict(candidate_id=cid,geometry=g,nominal_interfaces=interfaces),9)
    keys={frozenset(x) for x in contacts}
    newids={c['id'] for c in parts}
    observed=[]
    for r in narrow['observed_pairs']:
        if not newids.intersection(r['pair']): continue
        states={k:v for k,v in r['counts'].items() if k!=SEPARATED and v}
        if not states: continue
        observed.append(dict(pair=r['pair'],counts=states,witnesses=r['witnesses'],
            intended_mount_interface=frozenset(r['pair']) in keys,
            actual_interference=None,required_resolution='Review actual holes, fits, bolt stack and clearance; positive stock overlap is not waived'))
    paths=write_cad(g,directory)
    return dict(geometry=g,nominal_interfaces=interfaces,
                new_pair_diagnostics=observed,pose_count=narrow['pose_count'],
                sampled_poses_deg=narrow['sampled_poses_deg'],
                CAD={k:dict(path=v.name,sha256=hashlib.sha256(v.read_bytes()).hexdigest()) for k,v in paths.items()},
                mesh=validate_mesh(paths['obj'].read_text(encoding='utf8')),
                actual_collision_free=None,actual_fit=None)


def support_geometry(g):
    by={c['id']:c for c in g['components']}
    sleeve=by['cartridge_outer_sleeve']; bridge=by['link_upper_bridge']
    x,y,z=sleeve['reference_center_mm']; ro,h,_=sleeve['dimensions_mm']
    bottom=bridge['center_mm'][2]+bridge['dimensions_mm'][2]/2
    # Collar on the near end of the cartridge, with two long side struts.
    # Stock overlap at mounting interfaces is unresolved; hole machining not modeled.
    top=z-h/2+6.
    if top<=bottom or y!=0 or ro not in (16.,18.): raise ValueError('support source geometry')
    parts=[part('reaction_collar','upper','ring',[x,y,top-3],[ro+8,6,ro],
                'Split collar and flange/fastener drawing; verify hoop load, sleeve fit and axial lock')]
    contacts=[['reaction_collar','cartridge_outer_sleeve']]
    for s in (-1,1):
        tag=str(s); yy=s*(ro+3.)
        parts.append(part('reaction_strut_'+tag,'upper','box',[x,yy,(top-6+bottom)/2],
                          [12.,8.,top-6-bottom],
                          'Machine strut ends, fastener seats, dowel/bearing interfaces and root reinforcement'))
        contacts.extend([['reaction_strut_'+tag,'reaction_collar'],['reaction_strut_'+tag,'link_upper_bridge']])
        for end,zz in [('upper',top-3.),('root',bottom-3.)]:
            k='reaction_fastener_'+end+'_'+tag
            parts.append(part(k,'upper','ring',[x,yy,zz],[3.,12.,0.],
                              'Fastener envelope only; actual grade, hole, engagement, preload and fatigue unknown',False))
            contacts.extend([[k,'reaction_strut_'+tag],[k,'reaction_collar' if end=='upper' else 'link_upper_bridge']])
    return parts,contacts,top-6-bottom


def support_study(report,sources,directory):
    d=report['drive_improvements']; supported=d['spur_supported_reselection']
    sp=next(a for a in d['spur_alternatives'] if a['id']==supported['parent_candidate_id'])
    source=_source_case(sources,'spur',sp['source_identity'])
    parent=_source_case(sources,'belt',sp['source_identity'][:2]+['G_tip_compact'])
    motor=sp['motor']
    geom=source['geometry']; N=geom['ratio']
    model=load_model(ROOT/'config/nominal.toml'); prepared=tracks(); motion=canonical_boxes(parent)
    results=[]
    for variant in report['improved_cad']['variants']:
        g=variant['geometry']; dims=g['variant_dimensions']
        if 'motor_gap_mm' not in dims: continue
        layout,=[l for l in supported['layouts'] if l['placement']['motor_gap_mm']==dims['motor_gap_mm']
                 and l['cartridge']['outer_diameter_mm']==dims['cartridge_outer_diameter_mm']]
        if g['variant_source_sha256']!=digest(layout): raise ValueError('support layout lineage')
        parts,contacts,lever=support_geometry(g); added=mass_rows(parts)
        cid=variant['candidate_id']+'|reaction-mount-stock-v1'
        cases=[]
        for s in layout['scenarios']:
            fraction=s['assumed_bearing_spin_fraction']
            _,spin=support_rows(layout['cartridge'],layout,fraction,supported['bearing_catalogue'])
            J=geom['spin_polar_inertia_kgm2']+layout['shaft']['polar_inertia_kgm2']+spin
            rows=copy.deepcopy(s['mass_ledger'])+added
            alt,u,f=model_from_rows(model,rows)
            common,detail=evaluate(model,rows,dict(upper_mass_com_I=list(u),fore_mass_com_I=list(f)),prepared,motion,(N,J))
            cy=normal(alt,N,J,prepared); st=[stop(alt,b,N,J) for b in motion if b['kind']=='stop']
            T=max(x['transmitted_output_torque_triangle_Nm'] for x in st)
            mesh=mesh_reference(geom,T); react=support_reference(layout['placement'],mesh['normal_force_N'],T/N)
            F=react['transverse_force_N']
            cases.append(dict(scenario_id='bearing_spin_fraction='+str(fraction),source_digest=digest(s),
                before_common=s['modeled_metrics'],after_common=common,common_comparison_detail=detail,
                mass_ledger=rows,modeled_link_mass_com_inertia=[u,f],mesh_reference=mesh,
                support_reference=react,scalar_utilization=[
                    max(x['motor_peak_shaft_Nm'] for x in cy)/motor['peak_torque_Nm'],
                    max(x['motor_rms_shaft_Nm'] for x in cy if x['payload_kg']==x['setting_kg'])/motor['rated_torque_Nm'],
                    max(x['motor_shaft_triangle_Nm'] for x in st)/motor['peak_torque_Nm']],
                strut_single_path_force_reference_N=F,
                strut_root_bending_reference_Nm=F*lever/1000,
                gross_single_strut_bending_MPa=F*lever/(12*8**2/6),
                actual_fastener_capacity=None,actual_mount_capacity=None,
                retention=modified_retention('spur',[u,f],common['moving_allocation_kg'])))
        snap=snapshot(g,cid,parts,contacts,Path(directory)/variant['relative_folder'])
        overlay=copy.deepcopy(snap['geometry'])
        old=[p for p in overlay['components'] if p['id']=='load_retention']
        if len(old)!=1 or old[0]['geometry_status']!='PROVISIONAL_ENVELOPE':
            raise ValueError('support holding placeholder identity')
        overlay['components']=[p for p in overlay['components'] if p['id']!='load_retention']
        hp,hc=retention_geometry(overlay)
        hold_id=cid+'|independent-hold-stock-v1'
        hs=snapshot(overlay,hold_id,hp,hc,Path(directory)/variant['relative_folder']/'holding_overlay')
        hold_stock=mass_rows(hp)
        hold_cases=[]
        for c in cases:
            combined=copy.deepcopy(c['mass_ledger'])+[r for r in hold_stock if r['owner']!='base']
            _,u,f=model_from_rows(model,combined)
            hold_cases.append(dict(scenario_id=c['scenario_id'],moving_stock_sensitivity_ledger=combined,
                modeled_link_mass_com_inertia=[u,f],retention=modified_retention('spur',[u,f],u[0]+f[0])))
        hold=dict(candidate_id=hold_id,parent_candidate_id=cid,
            inherited_support_source_digest=digest(layout),stock_mass_ledger=hold_stock,
            cases=hold_cases,RFQs=rfqs(hp),proposed_contacts=hc,removed_placeholder='load_retention',
            actual_complete_BOM=None,actual_complete_cost_JPY=None,
            actual_feasibility='unknown',mass_included_in_common_dynamics=False,
            physical_gates='OPEN',hardware_motion_authorized=False,procurement_authorized=False,**hs)
        results.append(dict(candidate_id=cid,parent_candidate_id=variant['candidate_id'],source_digest=digest(layout),
             folder=variant['relative_folder'],stock_mass_ledger=added,cases=cases,
             reaction_path=['spur_supported_shaft','spur_support_near','spur_support_far',
                            'cartridge_outer_sleeve','reaction_collar','reaction_strut_-1','reaction_strut_1','link_upper_bridge'],
             assembly_order=['Inspect bridge datum','Fit struts and root attachments','Fit collar and cartridge','Align bearing/shaft stack','Inspect fastener engagement and clearance'],
             proposed_contacts=contacts,RFQs=rfqs(parts),actual_complete_cost_JPY=None,
             holding_overlay=hold,
             actual_feasibility='unknown',physical_gates='OPEN',hardware_motion_authorized=False,
             **snap))
    if len(results)!=4: raise ValueError('support placement coverage')
    return results


def retention_geometry(g):
    by={c['id']:c for c in g['components']}
    shaft=by['shoulder_shaft']; sleeve=by['shoulder_sleeve_terminal']
    z=sleeve['center_mm'][2]+sleeve['dimensions_mm'][1]/2
    rs=sleeve['dimensions_mm'][0]; r=shaft['dimensions_mm'][0]
    bridge=by['link_fore_bridge']; upper=by['link_upper_bridge']
    zf=bridge['center_mm'][2]+bridge['dimensions_mm'][2]/2
    zu=upper['center_mm'][2]+upper['dimensions_mm'][2]/2
    # Separate base/upper and upper/fore reaction members. These stock rings
    # specify interfaces only; they are not a rated brake mechanism.
    reason='Actual normally-applied independent brake, friction/locking surfaces, fit, fasteners, rating and engagement unknown'
    parts=[
        part('hold_shoulder_stator','base','ring',[0.,0.,z-2.5],[40.,5.,rs],reason),
        part('hold_shoulder_rotor','upper','ring',[0.,0.,z+3.5],[30.,6.,r],reason),
        part('hold_elbow_rotor','fore','ring',[240.,0.,zf+3.],[30.,6.,15.],reason),
        part('hold_elbow_stator','upper','ring',[240.,0.,zf+10.],[36.,6.,22.],reason)]
    contacts=[['hold_shoulder_stator','shoulder_sleeve_terminal'],['hold_shoulder_rotor','shoulder_shaft'],
              ['hold_elbow_rotor','link_fore_bridge']]
    # Side ears attach the independent upper-side reaction member to the
    # existing bridge; root/top plates and posts are stock, not final hardware.
    for s in (-1,1):
        name='hold_elbow_post_'+str(s); y=s*28.
        parts.append(part(name,'upper','box',[224.,y,(zu+zf+7)/2],[12.,8.,zf+7-zu],
                          'Independent reaction post: fastener, fatigue and joint strength unknown'))
        ear='hold_elbow_root_'+str(s)
        parts.append(part(ear,'upper','box',[224.,s*23.,zu-2.],[16.,18.,4.],
                          'Root ear overlaps bridge stock; separate machined interface and locking fasteners needed'))
        contacts.extend([[name,ear],[name,'hold_elbow_stator'],[ear,'link_upper_bridge']])
    return parts,contacts


def retention_studies(report,directory):
    out=[]
    model=load_model(ROOT/'config/nominal.toml')
    for p in report['packages']:
        g=copy.deepcopy(p['geometry'])
        # Replace the existing safety placeholder, not an actual part.
        old=[c for c in g['components'] if c['id']=='load_retention']
        if len(old)!=1 or old[0]['geometry_status']!='PROVISIONAL_ENVELOPE':
            raise ValueError('retention placeholder identity')
        g['components']=[c for c in g['components'] if c['id']!='load_retention']
        parts,contacts=retention_geometry(g)
        cid=p['candidate_id']+'|independent-hold-stock-v1'
        detail=report['detail_evidence']['ledger'][p['candidate_id']]
        requirements=p['independent_retention']['modeled_requirements']
        stock=mass_rows(parts)
        ledger=copy.deepcopy(p['mass_ledger'])+[r for r in stock if r['owner']!='base']
        _,u,f=model_from_rows(model,ledger)
        after=modified_retention(p['architecture'],[u,f],u[0]+f[0])
        demands=[dict(payload_kg=r['payload_kg'],
                      shoulder_static_Nm=r['static_relative_shoulder_hold_Nm'],
                      elbow_static_Nm=r['static_relative_elbow_hold_Nm'],
                      whole_kinetic_plus_gravity_J=r['whole_kinetic_plus_gravity_reference_J'],
                      elbow_fixed_shoulder_energy_J=r['fixed_shoulder_elbow_kinetic_plus_gravity_reference_J'],
                      shoulder_tangent_force_reference_N=r['static_relative_shoulder_hold_Nm']/.025,
                      elbow_tangent_force_reference_N=r['static_relative_elbow_hold_Nm']/.025)
                 for r in requirements]
        out.append(dict(candidate_id=cid,parent_candidate_id=p['candidate_id'],architecture=p['architecture'],
            removed_placeholder=old[0]['id'],source_digest=digest(p['independent_retention']),
            stock_mass_ledger=stock,moving_stock_sensitivity_ledger=ledger,
            modeled_link_mass_com_inertia=[u,f],
            retention_after_stock_sensitivity=after,mass_included_in_common_dynamics=False,
            demands_before_stock_addition=demands,assumed_effective_radius_mm=25.,
            shoulder_load_path=['shoulder_shaft','hold_shoulder_rotor','UNRESOLVED_PASSIVE_LOCK','hold_shoulder_stator','shoulder_sleeve_terminal','base_frame'],
            elbow_load_path=['link_fore_bridge','hold_elbow_rotor','UNRESOLVED_PASSIVE_LOCK','hold_elbow_stator',
                             'hold_elbow_post_-1','hold_elbow_post_1','hold_elbow_root_-1','hold_elbow_root_1','link_upper_bridge'],
            common_cause='Base/shaft/bridge failure may defeat both paths; independent containment remains required',
            proposed_contacts=contacts,RFQs=rfqs(parts),fixture_plan=detail['fixture_plan'],
            parent_detail_digest=digest(detail),parent_service_RFQs=detail['service_RFQs'],
            physical_tests=detail['physical_tests'],fault_paths=p['independent_retention']['fault_paths'],
            assembly_order=['Fit separate reaction interfaces','Fit load-side rotor interfaces','Install independent normally-applied mechanism','Verify clearance and independently reviewed fixture'],
            actual_stop_capacity=None,actual_mount_capacity=None,actual_complete_cost_JPY=None,
            actual_feasibility='unknown',physical_gates='OPEN',hardware_motion_authorized=False,
            **snapshot(g,cid,parts,contacts,Path(directory)/p['architecture'])))
    if len(out)!=4: raise ValueError('retention architecture coverage')
    return out


def generate(report,sources,directory):
    return dict(support=support_study(report,sources,Path(directory)/'support'),
                retention=retention_studies(report,Path(directory)/'retention'),
                release_authority=False)
