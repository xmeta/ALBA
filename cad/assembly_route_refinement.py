"""Conditional tangent socket layouts for the -30 mm cable study."""
import copy
import math
from pathlib import Path
from collections import Counter

from assembly_next_studies import shifted_cable, endpoint_layout, cad_snapshot
from assembly_geometry import pose_assembly
from assembly_cable_routing import centerlines, analyze, _points, collision_samples, EPS, export_wrap
from assembly_narrow_phase import primitive_pair, SEPARATED
from assembly_clearance import bounds
from evidence_contract import digest


def sockets(v,g,q1,q2,length,wall,clearance):
    """Socket starts at anchor and extends away from the cable path.
    Axis x, rotated to true tangent. Open bore is only an envelope, not a
    termination mechanism. The terminal load transfer remains unknown.
    """
    if any(type(x) not in (int,float) or not math.isfinite(x) or x<=0 for x in (length,wall,clearance)):
        raise ValueError('invalid socket dimensions')
    if g['candidate_id']!=v['id']: raise ValueError('geometry identity mismatch')
    posed=pose_assembly(g,q1,q2); parts=[]
    r=v['stock']['diameter_mm']/2; ri=r+clearance; ro=ri+wall
    for lane in centerlines(v,q2,q1):
        s=lane['lane_sign']
        for i,end in enumerate(('base','output')):
            arc=lane['arcs'][i]; p=lane[end+'_anchor_mm']
            a=math.radians((arc['start_deg'] if i==0 else arc['end_deg'])+q1)
            # Cable derivative is -s*e_theta. Outward from start is +s,
            # outward from end is -s. Do not extend into the wrap.
            sign=s if i==0 else -s
            u=(-sign*math.sin(a),sign*math.cos(a))
            c=[p[0]+length/2*u[0],p[1]+length/2*u[1],p[2]]
            parts.append(dict(id=f'route_{end}_{s}_socket',role='terminal_layout',shape='ring',axis='x',
                center_mm=c,reference_center_mm=c,dimensions_mm=[ro,length,ri],rotation_z_deg=math.degrees(math.atan2(u[1],u[0])),
                attachment_group='base' if i==0 else 'fore',attachment_basis='pose-specific rotating drum snapshot; support not designed',
                source='tangent socket dimensional hypothesis',geometry_status='PROVISIONAL_ENVELOPE',actual_geometry_verified=False,
                missing_geometry='termination wedge, drum bracket, adjustment/lock, retention and fatigue capacity'))
    posed['components'].extend(parts)
    return posed,parts


def inspect(v,posed,parts,q1,q2):
    records=[]; radius=v['stock']['diameter_mm']/2
    sag=v['pitch_radius_mm']*(1-math.cos(math.radians(1.5)))
    for lane in centerlines(v,q2,q1):
        pts=_points(lane,q1)
        for c in parts:
            bb=bounds(c); status='MODEL_BOUND_SEPARATED'; witness=None
            if any(all(max(a[k],b[k])+radius+sag>=bb[k][0]-EPS and min(a[k],b[k])-radius-sag<=bb[k][1]+EPS for k in range(3)) for a,b in zip(pts,pts[1:])):
                status='UNKNOWN_BOUND_OVERLAP'
            t=math.radians(c['rotation_z_deg']); u,w=math.cos(t),math.sin(t)
            ro,h,ri=c['dimensions_mm']
            for p in pts:
                x,y,z=[p[k]-c['center_mm'][k] for k in range(3)]
                axial=u*x+w*y; radial=math.hypot(-w*x+u*y,z)
                if abs(axial)<h/2-EPS and ri+EPS<radial<ro-EPS:
                    status='MODEL_CENTERLINE_INSIDE_STOCK'; witness=p; break
            records.append(dict(lane_sign=lane['lane_sign'],component_id=c['id'],status=status,centerline_witness_mm=witness,
                intended_endpoint_interface=c['id'] in {f'route_{end}_{lane["lane_sign"]}_socket' for end in ('base','output')},actual_interference=None,
                cause='centerline inside annular stock' if witness is not None else 'conservative outer bounds; socket opening does not prove fit' if status!='MODEL_BOUND_SEPARATED' else 'sampled enclosing bounds separated',
                required_fix='resolve socket termination, fit, support and tolerances; reroute any confirmed intersection'))
    stock=[]
    for i,a in enumerate(parts):
        for b in [c for c in posed['components'] if c not in parts]+parts[:i]:
            status=primitive_pair(a,b)
            if status!=SEPARATED: stock.append(dict(pair=[a['id'],b['id']],status=status,actual_interference=None,cause='nominal primitive overlap or unsupported pair',required_fix='resolve bracket, socket and drum interface geometry and tolerances'))
    return records,stock


def generate(report,directory):
    drive=report['drive_improvements']; seed=next(p for p in report['packages'] if p['architecture']=='cable')
    src=next(v for v in drive['cable_variants'] if v['id']==drive['cable_selected_id'])
    v,g=shifted_cable(seed,src,-30.); parent=v['id']; route=analyze(v)
    parent_rows=[r for r in report['next_design_studies']['cable']['layouts'] if r['candidate_id']==parent]
    if len(parent_rows)!=1 or parent_rows[0]['parent_candidate_id']!=src['id']:
        raise ValueError('wrong or duplicate parent layout')
    parent_digest=digest(parent_rows[0])
    if route['blockers']: raise ValueError('parent routing invalid')
    poses=[(a,b) for a in (-120.,0.,120.) for b in (-150.,0.,150.)]
    before=[]
    for a,b in poses:
        _,_,pairs=endpoint_layout(v,g,a,b)
        before.extend(dict(p,q1_deg=a,q2_deg=b) for p in pairs)
    base_counts=dict(Counter(p['status'] for p in before)); out=[]
    for length,wall,clearance in ((6.,1.,.25),(10.,1.,.25),(6.,2.,.5),(10.,2.,.5)):
        cid=parent+f'|tangent-socket-v1:{length:g}:{wall:g}:{clearance:g}'
        folder=Path(directory)/f'socket_{length:g}_{wall:g}_{clearance:g}'
        vv=copy.deepcopy(v); vv['id']=cid; gg=copy.deepcopy(g); gg['candidate_id']=cid
        scenarios=[]; after=[]
        for a,b in poses:
            posed,parts=sockets(vv,gg,a,b,length,wall,clearance)
            pairs,stock=inspect(vv,posed,parts,a,b)
            after.extend(dict(p,q1_deg=a,q2_deg=b) for p in pairs)
            cad=cad_snapshot(posed,folder/f'q1_{int(a)}_q2_{int(b)}')
            scenarios.append(dict(scenario_id=cid+f'|pose:{a:g}:{b:g}',q1_deg=a,q2_deg=b,rope_terminal_pairs=pairs,terminal_stock_pairs=stock,terminal_geometry=parts,CAD=cad,CAD_relative_folder=f'q1_{int(a)}_q2_{int(b)}'))
        counts=dict(Counter(p['status'] for p in after)); r=src['stock']['diameter_mm']/2
        vol=4*math.pi*((r+clearance+wall)**2-(r+clearance)**2)*length
        out.append(dict(candidate_id=cid,parent_candidate_id=parent,parent_source_digest=parent_digest,relative_folder=folder.name,
            design_parameters=dict(socket_length_mm=length,wall_mm=wall,radial_clearance_mm=clearance),scenarios=scenarios,
            baseline_witness_counts=base_counts,refined_witness_counts=counts,
            baseline_pair_count=len(before),refined_pair_count=len(after),
            baseline_intrusion_fraction=base_counts.get('MODEL_CENTERLINE_INSIDE_STOCK',0)/len(before),refined_intrusion_fraction=counts.get('MODEL_CENTERLINE_INSIDE_STOCK',0)/len(after),
            comparison_scope='baseline two stock pieces per endpoint; refinement one open socket per endpoint; compare rates as well as counts; removed adjuster function unresolved',
            baseline_witnesses=[p for p in before if p['status']=='MODEL_CENTERLINE_INSIDE_STOCK'],
            refined_witnesses=[p for p in after if p['status']=='MODEL_CENTERLINE_INSIDE_STOCK'],
            inherited_route_collision=collision_samples(vv,gg),route=route,
            mass_ledger=dict(parent_components_unchanged=True,removed_parent_terminal_stock_mass_kg=None,added_socket_stock_volume_mm3=vol,added_socket_stock_mass_kg=None,actual_complete_mass_kg=None),
            procurement_delta=[dict(part=n,required_specification=s,sent=False,lots={str(k):dict(nominal_quantity=q*k,actual_quote_JPY=None) for k in (1,10,100)}) for n,s,q in [('socket','four tangent bore envelopes; actual wedge and fatigue design required',4),('anchor_support','rotating drum bracket and lock, proof load and adjustment stroke',4),('drum_support','extended shaft/bearing and coupling; overhang load verification',2)]],
            additional_overhang_moment_reference_Nm=.03*route['evidence']['drum_radial_tension_sum_upper_reference_N'],
            actual_feasibility='unknown',actual_collision_free=None,actual_complete_cost_JPY=None,actual_support_capacity=None,physical_gates='OPEN',hardware_motion_authorized=False,
            limitations=['Open socket envelope does not retain rope or establish force transfer; bracket, lock, tolerances and termination length unknown.', 'No parent stock mass removed or invented; no installed comparison or between-pose guarantee.']))
    return dict(layouts=out,parent_candidate_id=parent,physical_gates='OPEN',hardware_motion_authorized=False,actual_feasibility='unknown')
