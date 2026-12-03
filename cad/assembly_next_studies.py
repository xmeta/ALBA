"""Additional, explicitly unqualified layout and mass-replacement studies.

Do not substitute these for the frozen 822-design comparison: mounting,
support masses and physical feasibility are not yet closed.
"""
import copy
import hashlib
import math
from pathlib import Path

from assembly_geometry import pose_assembly, write_cad, validate_mesh, _source_case
from assembly_cable_routing import analyze, collision_samples, centerlines, export_wrap, _points, EPS
from assembly_clearance import nominal_interfaces, bounds
from assembly_narrow_phase import diagnose, primitive_pair, SEPARATED
from assembly_improved_geometry import build_cable_preview
from assembly_ilm_mount_dynamics import ilm_study
from assembly_attachment_study import generate as attachment_studies
from robust_pareto import rank, ISSUE_GROUPS
from evidence_contract import digest


def cad_snapshot(geometry, directory):
    paths = write_cad(geometry, directory)
    return dict(files={k: dict(path=v.name, sha256=hashlib.sha256(v.read_bytes()).hexdigest())
                       for k,v in paths.items()},
                mesh=validate_mesh(paths['obj'].read_text(encoding='utf-8')))


def shifted_cable(seed, source, offset):
    if type(offset) not in (int,float) or not math.isfinite(offset) or abs(offset)>100:
        raise ValueError('invalid axial study offset')
    v=copy.deepcopy(source)
    v['id']=source['id']+'|axial-offset-mm:'+str(float(offset))
    v['lane_centers_mm']=[z+offset for z in v['lane_centers_mm']]
    for a in v['drum_annuli']:
        a['z0']+=offset; a['z1']+=offset
    g=build_cable_preview(seed,v)
    g['layout_study_id']=v['id']
    g['parent_candidate_id']=source['id']
    return v,g


def endpoint_layout(variant, geometry, q1, q2):
    """Explicit adjustable terminal stock at each endpoint in its drum frame.

    The two pieces are nominal solid envelopes, not designed rope sockets.
    Their contact with the rope and drum is intentional but not qualified.
    Tangential adjustment is an installation-only degree of freedom.
    """
    g=pose_assembly(geometry,q1,q2)
    original=list(g['components'])
    new=[]
    for lane in centerlines(variant,q2,q1):
        for i,(end,field) in enumerate((('base','base_anchor_mm'),('output','output_anchor_mm'))):
            p=lane[field]
            arc=lane['arcs'][i]
            angle=arc['start_deg'] if i==0 else arc['end_deg']
            # Mount a clamp along the actual local tangent. Terminal and
            # adjustment carriage overlap is an unresolved interface.
            t=math.radians(angle+q1)
            direction=lane['lane_sign'] if i==0 else -lane['lane_sign']
            tangent=(-direction*math.sin(t),direction*math.cos(t))
            for name,delta,dims in [('terminal',0.,[12.,8.,7.]),('adjuster',10.,[16.,10.,7.])]:
                center=[p[0]+delta*tangent[0],p[1]+delta*tangent[1],p[2]]
                new.append(dict(id=f'route_{end}_{lane["lane_sign"]}_{name}',
                    role='terminal_layout',shape='box',axis='z',center_mm=center,
                    reference_center_mm=center,dimensions_mm=dims,
                    rotation_z_deg=angle+q1+90.,
                    attachment_group='base' if i==0 else 'fore',
                    attachment_basis='snapshot of conditional rotating drum; not a generic poseable attachment',
                    source='assumed terminal and adjustment stock, no catalogue SKU',
                    geometry_status='PROVISIONAL_ENVELOPE',actual_geometry_verified=False,
                    missing_geometry='rope socket, groove, fasteners, screw, lock, stroke and fatigue capacity'))
    observed=[]
    for a in new:
        for b in original+new:
            if a['id']==b['id'] or (b in new and a['id']>b['id']): continue
            status=primitive_pair(a,b)
            if status!=SEPARATED:
                observed.append(dict(pair=[a['id'],b['id']],status=status,
                    actual_interference=None,required_evidence='terminal/adjuster fastening, actual groove, tolerance and load rating'))
    # The envelope CAD's straight spans do not represent the wraps. Check
    # the actual sampled wrap/tangent paths separately against terminal stock.
    rope_pairs=[]
    radius=variant['stock']['diameter_mm']/2
    sagitta=variant['pitch_radius_mm']*(1-math.cos(math.radians(1.5)))
    for lane in centerlines(variant,q2,q1):
        pts=_points(lane,q1)
        for c in new:
            bb=bounds(c)
            status='MODEL_BOUND_SEPARATED'; witness=None
            for a,b in zip(pts,pts[1:]):
                if all(max(a[k],b[k])+radius+sagitta>=bb[k][0]-EPS and
                       min(a[k],b[k])-radius-sagitta<=bb[k][1]+EPS for k in range(3)):
                    status='UNKNOWN_BOUND_OVERLAP'; break
            t=math.radians(c['rotation_z_deg']); u,v=math.cos(t),math.sin(t)
            for p in pts:
                x,y,z=[p[k]-c['center_mm'][k] for k in range(3)]
                local=(u*x+v*y,-v*x+u*y,z)
                if all(abs(a)<b/2-EPS for a,b in zip(local,c['dimensions_mm'])):
                    status='MODEL_CENTERLINE_INSIDE_STOCK'; witness=p; break
            own=c['id'] in {f'route_{end}_{lane["lane_sign"]}_{kind}'
                           for end in ('base','output') for kind in ('terminal','adjuster')}
            rope_pairs.append(dict(lane_sign=lane['lane_sign'],component_id=c['id'],status=status,
                intended_endpoint_interface=own,centerline_witness_mm=witness,actual_interference=None,
                required_resolution='Actual socket/groove and cable OD tolerance; own endpoint contact is not automatic clearance'))
    g['components'].extend(new)
    return g,observed,rope_pairs


def cable_study(report, directory):
    """Move both coaxial drums, guides and spans, not the link obstacles.

    Axial translation preserves analytic wrap length. It adds an unqualified
    bearing/shaft overhang; no source mass or actual tensioner capacity assumed.
    """
    drive=report['drive_improvements']
    seed=next(p for p in report['packages'] if p['architecture']=='cable')
    src=next(v for v in drive['cable_variants'] if v['id']==drive['cable_selected_id'])
    before=report['cable_routing']['selected_collision_samples']
    witnesses={r['component_id'] for r in before['pairs']
               if r['counts'].get('MODEL_CENTERLINE_INSIDE_STOCK',0)}
    if not witnesses: raise ValueError('missing baseline obstruction')
    rows=[]
    for offset in (-60.,-45.,-30.,30.,45.,60.):
        v,g=shifted_cable(seed,src,offset)
        route=analyze(v)
        if route['blockers']: raise ValueError('shift altered nominal routing contract')
        coll=collision_samples(v,g)
        counts={}
        for r in coll['pairs']:
            for k,n in r['counts'].items(): counts[k]=counts.get(k,0)+n
        remaining=sorted({r['component_id'] for r in coll['pairs']
                          if r['counts'].get('MODEL_CENTERLINE_INSIDE_STOCK',0)})
        interfaces=nominal_interfaces(g)
        narrow=diagnose(dict(candidate_id=g['candidate_id'],geometry=g,nominal_interfaces=interfaces),9)
        folder=Path(directory)/('offset_'+str(int(offset)))
        # Endpoint hardware is a placement reference only. A rotating shoulder
        # coupling is not represented by pose_assembly's base-fixed group.
        anchors=[]
        for q in (-150.,0.,150.):
            for lane in centerlines(v,q):
                for end,key in [('base','base_anchor_mm'),('output','output_anchor_mm')]:
                    anchors.append(dict(q2_deg=q,lane=lane['lane_sign'],end=end,
                        center_mm=lane[key],drum_frame_azimuth_deg=lane['anchor_azimuth_drum_frame_deg'][0 if end=='base' else 1],
                        adjustment_direction='tangent at anchor; adjust before loading',
                        required_tension_N=route['evidence']['anchor_peak_tension_reference_N'],
                        actual_adjustment_range_mm=None,actual_anchor_capacity_N=None))
        rows.append(dict(layout_study_id=g['layout_study_id'],candidate_id=g['candidate_id'],parent_candidate_id=src['id'],
            axial_offset_mm=offset,baseline_witness_parts=sorted(witnesses),
            remaining_centerline_intersection_parts=remaining,
            removed_baseline_witness_parts=sorted(witnesses-set(remaining)),
            sampled_route_counts=counts,route=route,collision_samples=coll,
            assembly_narrow_phase=narrow,anchors=anchors,
            additional_radial_load_overhang_moment_reference_Nm=abs(offset)/1000*route['evidence']['drum_radial_tension_sum_upper_reference_N'],
            assembly_CAD=cad_snapshot(g,folder/'assembly'),
            wrapped_CAD={str(q):export_wrap(v,folder/('wrap_'+str(q)),q) for q in (-150,0,150)},
            terminal_snapshots=[terminal_snapshot(v,g,q1,q2,folder)
                for q1 in (-120.,0.,120.) for q2 in (-150.,0.,150.)],
            actual_tensioner_geometry=None,actual_base_drive_coupling=None,
            actual_support_capacity=None,actual_collision_free=None,
            actual_complete_cost_JPY=None,actual_feasibility='unknown',
            source_geometry_digest=digest(g),
            procurement_delta=[dict(part=name,required_specification=spec,source='conditional offset geometry',
                lots={str(n):dict(actual_required_quantity=None,actual_quote_JPY=None) for n in (1,10,100)},
                sent=False,actual_SKU=None,actual_quote_JPY=None,
                decision_impact='Resolve installation and full mass before comparing common performance and cost')
                for name,spec in [('drum_and_guide_mounts','Extended shafts/bearings, drive coupling, overhang, actual grooves'),
                    ('terminals_and_adjusters','Four rope endpoints; socket, screw, locking, stroke, fatigue and preload'),
                    ('rope','Verify same SKU and nominal path length; actual terminated length and fatigue'),
                    ('guards_and_retention','Independent holding and guards matched to revised axial envelope')]],
            included_in_common_comparison=False,physical_gates='OPEN',hardware_motion_authorized=False))
    return dict(parent_candidate_id=src['id'],source_digest=digest(src),layouts=rows,
                actual_feasibility='unknown',release_authority=False)


def terminal_snapshot(v,g,q1,q2,folder):
    posed,observed,rope_pairs=endpoint_layout(v,g,q1,q2)
    # Only export the q1=0 snapshots. All nine poses retain the pair evidence.
    files=cad_snapshot(posed,folder/('terminal_'+str(int(q2)))) if q1==0 else None
    return dict(q1_deg=q1,q2_deg=q2,observed_pairs=observed,CAD=files,
                terminal_geometry=[c for c in posed['components'] if c['id'].startswith('route_')],
                rope_terminal_pairs=rope_pairs,
                actual_adjustment_range_mm=None,actual_collision_free=None)


def augmented_comparison(intake, report, study):
    """Retain the full baseline and append distinct studies, not scenarios.

    Unclosed mass/geometry remains unknown, even in the mechanical profile.
    Finite scenario intervals are only conditional observations, never
    guaranteed hardware intervals or safety-qualified feasibility.
    """
    objectives=report['combined_finite_mechanical_comparison']['profile']['objectives']
    population={c['id']:[c['modeled_metrics']] for c in intake['candidates']}
    for cid,r in report['improved_comparison']['ledger'].items():
        if cid in population: continue
        population[cid]=[s['common_modeled_metrics'] for s in r['model_scenarios']
            if s['model'].get('rotor_partition_check',{}).get('necessary_condition_met',True)]
        if not population[cid]: raise ValueError('no valid baseline observations')
    proposed={}
    def add(cid,parent,observations,missing):
        if cid in population or cid in proposed or (parent not in population and parent not in proposed):
            raise ValueError('study identity or parent')
        if any(set(m)!=set(objectives) for m in observations):
            raise ValueError('study objective scope')
        proposed[cid]=dict(parent_candidate_id=parent,observations=observations,
                           missing_evidence=missing,actual_feasibility='unknown')
    for r in study['cable']['layouts']:
        add(r['candidate_id'],r['parent_candidate_id'],[],['extended support mass, coupling, terminations, fatigue and route clearance'])
    ilm=study['ilm']
    add(ilm['study_id'],ilm['parent_candidate_id'],[r['after_common'] for r in ilm['cases']],
        ['mount bridge and fastening, actual thermal/retention/fit capacity'])
    for r in study['attachment']['support']:
        add(r['candidate_id'],r['parent_candidate_id'],[c['after_common'] for c in r['cases']],
            ['actual fastener mass, strength, fit, load transfer and retained safety'])
        h=r['holding_overlay']
        add(h['candidate_id'],h['parent_candidate_id'],[],['combined support/holding geometry, actual lock and fastener mass, common dynamics'])
    for r in study['attachment']['retention']:
        add(r['candidate_id'],r['parent_candidate_id'],[],['actual lock, fasteners, strength, mass and drive re-evaluation'])
    all_observations=dict(population,**{k:v['observations'] for k,v in proposed.items()})
    profile=dict(id='augmented-finite-mechanical-v1',evidence_level='CALCULATED_FINITE_HYPOTHESES',objectives=objectives)
    def row(cid,values,profile):
        return dict(id=cid,profile=profile['id'],evidence_level=profile['evidence_level'],
            feasibility='feasible' if values else 'unknown',
            intervals={k:[min(v[k] for v in values),max(v[k] for v in values)] if values else None for k in profile['objectives']},
            physical_issue_groups={i:'OPEN' for i in ISSUE_GROUPS})
    rows=[row(k,v,profile) for k,v in sorted(all_observations.items())]
    result=rank(profile,rows)
    installed=dict(report['combined_installed_comparison']['profile'],id='augmented-installed-v1')
    installed_rows=[row(k,[],installed) for k in sorted(all_observations)]
    installed_rank=rank(installed,installed_rows)
    return dict(profile=profile,baseline_count=len(population),candidate_count=len(rows),study_count=len(proposed),
                observation_count=sum(len(v) for v in all_observations.values()),studies=proposed,
                input_sha256=digest(rows),complete_ranking_sha256=digest(result),
                ranking={k:v for k,v in result.items() if k not in ('witnesses','dominated_by','unresolved_competitors')},
                one_dominance_witness={k:v[0] for k,v in result['witnesses'].items()},
                installed_profile=installed,installed_ranking=installed_rank,
                scope='Finite model evaluability only; safety and actual feasibility unknown. Incomplete layouts are not discarded.',
                release_authority=False)


def generate(report,sources,directory,intake):
    out=dict(cable=cable_study(report,Path(directory)/'cable'),
                ilm=ilm_study(report,sources),attachment=attachment_studies(report,sources,Path(directory)/'attachments'),
                release_authority=False)
    for r in out['cable']['layouts']+out['attachment']['support']+out['attachment']['retention']+[out['ilm']]:
        parent=report['detail_evidence']['ledger'][r['parent_candidate_id']]
        r['parent_detail_digest']=digest(parent)
        r['parent_procurement_scope']='Inherited lead references only; revalidate unchanged stock and do not sum incomplete totals'
        r['parent_service_RFQs']=parent['service_RFQs']
        r['actual_complete_BOM']=None
        r['procurement_authorized']=False
    for r in out['attachment']['support']:
        h=r['holding_overlay']; parent=report['detail_evidence']['ledger'][r['parent_candidate_id']]
        h['parent_detail_digest']=digest(parent)
        h['parent_service_RFQs']=parent['service_RFQs']
        h['physical_tests']=parent['physical_tests']
        h['fixture_plan']=parent['fixture_plan']
        h['parent_support_candidate_id']=r['candidate_id']
    out['ilm']['procurement_delta']=[dict(part=r['name'],nominal_mass_kg=r['mass_kg'],source='ILM drawing-linked stock proposal',
        required_specification='Housing/sleeve fit drawing, machining, fastening and thermal interface',
        lots={str(n):dict(actual_required_quantity=None,actual_quote_JPY=None) for n in (1,10,100)},sent=False)
        for r in out['ilm']['cases'][0]['added_stock']]
    out['comparison']=augmented_comparison(intake,report,out)
    return out
