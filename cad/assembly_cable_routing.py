"""Conditional equal-radius opposed tendon routing; never hardware certification."""
import math
import json
import hashlib
from pathlib import Path
from assembly_geometry import pose_assembly, validate_mesh
from assembly_clearance import bounds

EPS=1e-7
L=240.
NEUTRAL=165.


def _number(x, nonnegative=False):
    if type(x) not in (int,float) or not math.isfinite(x) or (nonnegative and x<0):
        raise ValueError('invalid numerical input')
    return x


def _samples(values,limit):
    values=list(values)
    if not values or any(abs(_number(x))>limit for x in values) or len(set(values))!=len(values):
        raise ValueError('invalid or duplicate pose samples')
    return values


def centerlines(variant,q2_deg,q1_deg=0.):
    """Conditional 1:1 absolute drum rotation relative to upper link.

    Both drum frames turn q2 relative to the upper link; this is an imposed
    drive constraint, not a demonstrated coupling. Anchor azimuth in each
    drum frame is constant. External tangency is at opposite radial sides.
    """
    R=variant['pitch_radius_mm']; d=variant['stock']['diameter_mm']
    for x in (R,d,q1_deg,q2_deg): _number(x)
    if not (math.isfinite(R) and math.isfinite(d) and 0<d<2*R<L and abs(q2_deg)<=150 and abs(q1_deg)<=120):
        raise ValueError('routing domain')
    lanes=variant['lane_centers_mm']
    for z in lanes: _number(z)
    if len(lanes)!=2 or lanes[1]-lanes[0]<d+3-EPS:
        raise ValueError('lane clearance')
    result=[]
    for s,z in zip((-1,1),lanes):
        t=90.*s
        # From base anchor to tangent, then straight +x, then output anchor.
        # Both arcs have winding -s (tangent derivative along +x at t).
        direction=-s
        w0=NEUTRAL+s*q2_deg; w1=NEUTRAL-s*q2_deg
        if not 0<w0<360 or not 0<w1<360:
            raise ValueError('wrap travel')
        a0=t-direction*w0; a1=t+direction*w1
        def point(x,a):
            u=math.radians(a); v=math.radians(q1_deg)
            X=x+R*math.cos(u); Y=R*math.sin(u)
            return [X*math.cos(v)-Y*math.sin(v),X*math.sin(v)+Y*math.cos(v),z]
        arcs=[dict(center_mm=point(0,0),start_deg=a0,end_deg=t,wrap_deg=w0),
              dict(center_mm=point(L,0),start_deg=t,end_deg=a1,wrap_deg=w1)]
        for x,arc in zip((0.,L),arcs):
            v=math.radians(q1_deg); arc['center_mm']=[x*math.cos(v),x*math.sin(v),z]
        length=L+R*math.radians(w0+w1)
        result.append(dict(lane_sign=s,z_mm=z,base_anchor_mm=point(0,a0),output_anchor_mm=point(L,a1),
                           tangent_points_mm=[point(0,t),point(L,t)],arcs=arcs,
                           anchor_azimuth_drum_frame_deg=[a0-q2_deg,a1-q2_deg],
                           drum_relative_rotation_deg=q2_deg,length_mm=length))
    return result


def analyze(variant,seed_geometry=None,q2_values=None):
    R=variant['pitch_radius_mm']; d=variant['stock']['diameter_mm']; Q=variant['max_modeled_torque_Nm']; low=variant['assumed_min_span_tension_N']
    for x in (R,d,Q,low,variant['fixed_mean_pretension_reference_N'],variant['single_cable_length_m'],variant['total_cable_length_m'],variant['distal_force_triangle_N'],variant['stock']['minimum_breaking_force_N']): _number(x,True)
    if R<=0 or d<=0: raise ValueError('nonpositive cable dimension')
    q2_values=_samples(range(-150,151,30) if q2_values is None else q2_values,150)
    if not math.isclose(2*variant['single_cable_length_m'],variant['total_cable_length_m'],abs_tol=EPS): raise ValueError('total length discrepancy')
    mean=low+Q/(2*R/1000)
    if not math.isclose(mean,variant['fixed_mean_pretension_reference_N'],abs_tol=EPS):
        raise ValueError('pretension source discrepancy')
    loads=[]
    for torque in (-Q,0.,Q):
        diff=torque/(R/1000); tensions=[mean-diff/2,mean+diff/2]
        loads.append(dict(signed_torque_Nm=torque,tensions_N=tensions,sum_N=sum(tensions)))
    # Drum shell and guide annuli are retained source dimensions. A cable
    # tangent to the shell/guide nominal surfaces has zero fit margin.
    by={a['name']:a for a in variant['drum_annuli']}
    if len(by)!=len(variant['drum_annuli']): raise ValueError('duplicate annulus')
    for a in by.values():
        for k in ('ri','ro','z0','z1'): _number(a[k],k in ('ri','ro'))
        if not (a['ri']<a['ro'] and a['z0']<a['z1']): raise ValueError('invalid annulus')
    shell=by['cable_drum_shell']; reasons=[]
    if abs(shell['ro']-(R-d/2))>EPS: reasons.append('shell pitch discrepancy')
    for s,z in zip((-1,1),variant['lane_centers_mm']):
        for side,edge in [('lower',z-d/2),('upper',z+d/2)]:
            guide=by[f'cable_guide_{s}_{side}']; face=guide['z1' if side=='lower' else 'z0']
            if abs(face-edge)>EPS or guide['z0']<shell['z0']-EPS or guide['z1']>shell['z1']+EPS:
                reasons.append('guide/lane outside source shell: '+guide['name'])
    if not variant['modeled_lane_geometry_screen']: reasons.append('upstream lane screen false')
    samples=[]
    try:
        for q in q2_values:
            lanes=centerlines(variant,q)
            for lane in lanes:
                if not math.isclose(lane['length_mm']/1000,variant['single_cable_length_m'],abs_tol=EPS):
                    raise ValueError('source cable length discrepancy')
            samples.append(dict(q2_deg=q,lanes=lanes))
    except ValueError as e: reasons.append(str(e)); samples=[]
    high=mean+Q/(2*R/1000)
    return dict(candidate_id=variant['id'],conditional_routing_status='BLOCKED' if reasons else 'CONDITIONAL_NOMINAL_ONLY',
                evidence=dict(pitch_diameter_over_rope_diameter=2*R/d,source_diameter_guidance_met=variant['diameter_guidance_met'],
                    minimum_breaking_force_N=variant['stock']['minimum_breaking_force_N'],static_breaking_to_peak_tension_ratio=variant['stock']['minimum_breaking_force_N']/high if high else None,
                    fatigue_life_cycles=None,termination_efficiency=None,actual_anchor_capacity_N=None,actual_support_capacity_N=None,
                    anchor_peak_tension_reference_N=high,drum_radial_tension_sum_upper_reference_N=2*mean,
                    output_support_force_triangle_reference_N=variant['distal_force_triangle_N']+2*mean,
                    required_evidence=['SKU bend fatigue under reversal and groove geometry','termination pullout/proof and efficiency','fixed anchor drawing and load path','bearing and shaft reactions including pretension and dynamic loads','actual tensioner and drive coupling']),
                blockers=reasons,required_fix=['revise lane spacing, guide extent or shell dimensions and recompute routing'] if reasons else [],samples=samples,required_drums_relative_rotation='both +q2 relative to upper link; actual shoulder coupling not established',
                fixed_mean_pretension_N=mean,signed_load_references=loads,
                actual_routing_feasible=None,actual_pretension_stability=None,physical_gates='OPEN',hardware_motion_authorized=False)


def _points(lane,q1=0.):
    R=math.dist(lane['arcs'][0]['center_mm'],lane['base_anchor_mm']); out=[]
    for arc in lane['arcs']:
        a,b=arc['start_deg'],arc['end_deg']; n=math.ceil(abs(b-a)/3)
        x,y,z=arc['center_mm']
        for i in range(n+1):
            t=math.radians(a+(b-a)*i/n+q1)
            out.append([x+R*math.cos(t),y+R*math.sin(t),z])
    return out


def collision_samples(variant,geometry,q1_values=(-120.,0.,120.),q2_values=(-150.,0.,150.)):
    """Sample centerline swept-ball bounds against stock; arc discretization
    sagitta added to outer bound. Never turn an unresolved pair into clearance.
    Exact shell/guide tangencies are reported separately, not mesh collisions.
    """
    q1_values=_samples(q1_values,120); q2_values=_samples(q2_values,150)
    if geometry['candidate_id']!=variant['id']: raise ValueError('candidate geometry mismatch')
    R=variant['pitch_radius_mm']; r=variant['stock']['diameter_mm']/2
    sagitta=R*(1-math.cos(math.radians(1.5)))
    records={}
    for q1 in q1_values:
        for q2 in q2_values:
            parts=pose_assembly(geometry,q1,q2)['components']
            for lane in centerlines(variant,q2,q1):
                pts=_points(lane,q1); s=lane['lane_sign']
                for c in parts:
                    name=c['id']
                    if name.startswith('cable_span_'): continue
                    bb=bounds(c); status='MODEL_BOUND_SEPARATED'
                    for a,b in zip(pts,pts[1:]):
                        if all(max(a[k],b[k])+r+sagitta>=bb[k][0]-EPS and min(a[k],b[k])-r-sagitta<=bb[k][1]+EPS for k in range(3)):
                            status='UNKNOWN_BOUND_OVERLAP'; break
                    # A centerline point strictly inside modeled stock implies
                    # positive-volume overlap with its swept tube, irrespective
                    # of the surrounding broad-phase approximation.
                    angle=math.radians(c.get('rotation_z_deg',0.)); u,v=math.cos(angle),math.sin(angle)
                    for p in pts:
                        x,y,z=[p[k]-c['center_mm'][k] for k in range(3)]
                        x,y=u*x+v*y,-v*x+u*y
                        if c['shape']=='box':
                            inside=all(abs(a)<b/2-EPS for a,b in zip((x,y,z),c['dimensions_mm']))
                        else:
                            ro,h,ri=c['dimensions_mm']; axis='xyz'.index(c['axis']); xyz=(x,y,z)
                            radial=math.hypot(*(a for k,a in enumerate(xyz) if k!=axis))
                            inside=abs(xyz[axis])<h/2-EPS and radial<ro-EPS and (ri==0 or radial>ri+EPS)
                        if inside:
                            status='MODEL_CENTERLINE_INSIDE_STOCK'; break
                    key=(s,name); rec=records.setdefault(key,dict(lane_sign=s,component_id=name,counts={},witnesses={}))
                    rec['counts'][status]=rec['counts'].get(status,0)+1
                    rec['witnesses'].setdefault(status,[q1,q2])
                    if status=='MODEL_CENTERLINE_INSIDE_STOCK':
                        rec.setdefault('intersection_witness_mm',list(p))
                        rec['cause']='nominal wrap or straight centerline strictly inside component stock'
                        rec['required_fix']='reroute cable or redesign component/axial lanes; repeat load and interference evaluation'
                    elif status=='UNKNOWN_BOUND_OVERLAP' and 'cause' not in rec:
                        rec['cause']='outer bounds overlap; exact contact or penetration unresolved'
                        rec['required_fix']='resolve actual shape, groove/anchor geometry and tolerances; narrow-phase check'
    blocked=any(r['counts'].get('MODEL_CENTERLINE_INSIDE_STOCK',0) for r in records.values())
    return dict(sample_count=len(q1_values)*len(q2_values),pairs=list(records.values()),arc_sagitta_bound_mm=sagitta,
                modeled_assembly_routing_status='BLOCKED_BY_MODEL_INTERSECTION' if blocked else 'UNKNOWN',
                nominal_shell_guide_contact='zero radial and axial gap by construction; tolerance unknown',actual_collision_free=None)


def generate(packages,drive_report,directory,q2_values=None):
    variants=drive_report['cable_variants']; selected=drive_report['cable_selected_id']
    if len({v['id'] for v in variants})!=len(variants): raise ValueError('duplicate candidate')
    rows=[analyze(v,q2_values=q2_values) for v in variants]
    out=dict(variants=rows,variant_count=len(rows),selected_id=selected,selected_export=None,physical_gates='OPEN',hardware_motion_authorized=False)
    from assembly_improved_geometry import build_cable_preview
    seed=next(p for p in packages if p['architecture']=='cable')
    for v,r in zip(variants,rows):
        r['collision_samples']=None
        if not r['blockers']:
            geometry=build_cable_preview(seed,v)
            r['collision_samples']=collision_samples(v,geometry,q1_values=(-120.,0.,120.) if v['id']==selected else (0.,))
        r['modeled_assembly_routing_status']='BLOCKED_DIMENSIONAL' if r['blockers'] else r['collision_samples']['modeled_assembly_routing_status']
    if selected is not None:
        v=next(v for v in variants if v['id']==selected); r=next(r for r in rows if r['candidate_id']==selected)
        if not r['blockers']:
            out['selected_collision_samples']=r['collision_samples']
            out['selected_assembly_routing_status']=out['selected_collision_samples']['modeled_assembly_routing_status']
            # Export the obstructed nominal path as a diagnostic witness, not
            # as a feasible routing or installation proposal.
            out['selected_export_scope']='diagnostic witness only; not an admissible installed route'
            out['selected_export']={str(q):export_wrap(v,Path(directory)/('q2_'+str(q)),q) for q in (-150,0,150)}
    return out


def export_wrap(variant,directory,q2_deg=0.):
    r=analyze(variant,q2_values=[q2_deg])
    if r['blockers']: raise ValueError('blocked routing: '+str(r['blockers']))
    directory=Path(directory); directory.mkdir(parents=True,exist_ok=True)
    # Explicit closed tube mesh along smooth planar arc/tangent path.
    radius=variant['stock']['diameter_mm']/2; obj=['# conditional nominal cable centerline tubes']; scad=['// conditional nominal cable centerline tubes']; offset=1
    for lane in r['samples'][0]['lanes']:
        pts=_points(lane); vs=[]; fs=[]; N=16
        for i,p in enumerate(pts):
            a=pts[max(0,i-1)]; b=pts[min(len(pts)-1,i+1)]
            dx,dy=b[0]-a[0],b[1]-a[1]; norm=math.hypot(dx,dy); nx,ny=-dy/norm,dx/norm
            for j in range(N):
                t=2*math.pi*j/N; vs.append([p[0]+radius*nx*math.cos(t),p[1]+radius*ny*math.cos(t),p[2]+radius*math.sin(t)])
        for i in range(len(pts)-1):
            for j in range(N):
                a=i*N+j; b=i*N+(j+1)%N; c=b+N; d=a+N
                fs.extend([(a,b,c),(a,c,d)])
        vs.extend([pts[0],pts[-1]])
        for j in range(N):
            k=(j+1)%N; fs.extend([(len(vs)-2,k,j),(len(vs)-1,(len(pts)-1)*N+j,(len(pts)-1)*N+k)])
        # Orientation of basis (normal, vertical) is tangent-positive;
        # exported directed faces checked by independent mesh parser.
        obj.append('o rope_'+str(lane['lane_sign']))
        obj.extend('v '+' '.join(format(v,'.12g') for v in p) for p in vs)
        obj.extend('f '+' '.join(str(v+offset) for v in f) for f in fs); offset+=len(vs)
        # OpenSCAD polyhedron faces use clockwise exterior convention.
        scad.append('polyhedron(points='+json.dumps(vs)+',faces='+json.dumps([list(reversed(f)) for f in fs])+',convexity=10);')
    obj='\n'.join(obj)+'\n'; scad='\n'.join(scad)+'\n'; stats=validate_mesh(obj)
    files={}
    for name,data in [('routing.obj',obj),('routing.scad',scad)]:
        p=directory/name; p.write_bytes(data.encode()); files[name]=hashlib.sha256(p.read_bytes()).hexdigest()
    return dict(files=files,mesh_validation=stats,conditional_geometry_only=True)
