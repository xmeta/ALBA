"""Nominal terminal mechanism study; no rated or installed mechanism claim."""
import copy
import hashlib
import math
from collections import Counter
from pathlib import Path

from assembly_next_studies import shifted_cable
from assembly_route_refinement import sockets
from assembly_cable_routing import analyze, centerlines, _points, export_wrap, EPS, collision_samples
from assembly_geometry import obj_text, scad_text, validate_mesh
from assembly_clearance import bounds
from assembly_narrow_phase import primitive_pair, SEPARATED
from evidence_contract import digest


def mechanism(v,g,q1,q2):
    posed,term=sockets(v,g,q1,q2,6.,1.,.25)
    # Replace the straight span surrogate by a separately meshed actual
    # nominal wrap/tangent path. No double representation of rope stock.
    posed['components']=[c for c in posed['components'] if not c['id'].startswith('cable_span_')]
    additions=[]
    for c in term:
        t=math.radians(c['rotation_z_deg']); u=(math.cos(t),math.sin(t)); n=(-u[1],u[0]); p=c['center_mm']; prefix=c['id'].removesuffix('_socket')
        def part(name,along,side,dims,shape='ring',axis='x',z=0.):
            xyz=[p[0]+along*u[0]+side*n[0],p[1]+along*u[1]+side*n[1],p[2]+z]
            a=dict(c,id=prefix+'_'+name,shape=shape,axis=axis,center_mm=xyz,reference_center_mm=xyz,dimensions_mm=dims,
                   source='provisional mechanism stock hypothesis; no catalogue or fit evidence',missing_geometry='wedge contact, threads, fastening, actual tolerances, proof load and fatigue')
            additions.append(a)
        # Sleeve bore = 5.5 mm; a cylindrical wedge-stock proxy occupies
        # its bore without asserting a taper or gripping pressure. It is
        # explicitly NOT a solid wedge with certified gripping geometry.
        part('wedge_stock',0.,0.,[2.75,6.,2.5])
        # Rear screw, coaxial nut and bracket at the rear of the socket.
        part('adjusting_screw',7.,0.,[2.,8.,0.])
        part('lock_nut',7.,0.,[3.5,3.,2.])
        part('anchor_bridge',10.,0.,[4.,10.,7.],'box','z')
        # Radial offset is only a bracket stock proposal; drum-side guide
        # and support connection may conflict with the existing assembly.
        part('guide_saddle',0.,5.,[6.,3.,7.],'box','z')
    posed['components'].extend(additions)
    return posed,term+additions


def _inside(p,c):
    t=math.radians(c['rotation_z_deg']); u,w=math.cos(t),math.sin(t)
    x,y,z=[p[k]-c['center_mm'][k] for k in range(3)]; xyz=(u*x+w*y,-w*x+u*y,z)
    if c['shape']=='box': return all(abs(a)<b/2-EPS for a,b in zip(xyz,c['dimensions_mm']))
    ro,h,ri=c['dimensions_mm']; k='xyz'.index(c['axis']); radial=math.hypot(*(x for i,x in enumerate(xyz) if i!=k))
    return abs(xyz[k])<h/2-EPS and radial<ro-EPS and (ri==0 or radial>ri+EPS)


def inspect(v,posed,terminal,q1,q2):
    rope=[]; stock=[]; free_socket=[]; tail_body=[]; r=v['stock']['diameter_mm']/2; sag=v['pitch_radius_mm']*(1-math.cos(math.radians(1.5)))
    old=[c for c in posed['components'] if c not in terminal]
    def screen(points,c,sagitta):
        bb=bounds(c); status='MODEL_BOUND_SEPARATED'; witness=None
        if any(all(max(a[k],b[k])+r+sagitta>=bb[k][0]-EPS and min(a[k],b[k])-r-sagitta<=bb[k][1]+EPS for k in range(3)) for a,b in zip(points,points[1:])):
            status='UNKNOWN_BOUND_OVERLAP'
        for p in points:
            if _inside(p,c): return 'MODEL_CENTERLINE_INSIDE_STOCK',p
        return status,witness
    for lane in centerlines(v,q2,q1):
        free=_points(lane,q1); pts=list(free)
        # Add the rope tail extending into each socket to the geometric
        # inspection, without changing the source free route length.
        for i,end in enumerate(('base','output')):
            p=lane[end+'_anchor_mm']; c=next(c for c in terminal if c['id']==f'route_{end}_{lane["lane_sign"]}_socket')
            t=math.radians(c['rotation_z_deg']); tail=[p[0]+6*math.cos(t),p[1]+6*math.sin(t),p[2]]
            tailpts=[[a+(b-a)*j/6 for a,b in zip(p,tail)] for j in range(1,7)]
            for b in old:
                status,witness=screen([p]+tailpts,b,0.)
                tail_body.append(dict(lane_sign=lane['lane_sign'],end=end,component_id=b['id'],status=status,
                    centerline_witness_mm=witness,actual_interference=None,
                    required_fix='Verify termination insertion clearance against the actual drum and support geometry'))
            pts=list(reversed(tailpts))+pts if i==0 else pts+tailpts
        for c in terminal:
            status,witness=screen(pts,c,sag)
            if c['id'].endswith('_socket'):
                fs,fw=screen(free,c,sag)
                free_socket.append(dict(lane_sign=lane['lane_sign'],component_id=c['id'],status=fs,centerline_witness_mm=fw))
            rope.append(dict(lane_sign=lane['lane_sign'],component_id=c['id'],status=status,centerline_witness_mm=witness,
                intended_endpoint_interface=c['id'] in {f'route_{e}_{lane["lane_sign"]}_{suffix}' for e in ('base','output') for suffix in ('socket','wedge_stock')},actual_interference=None,
                cause='sampled centerline inside modeled stock' if witness else 'nominal bounds only',required_fix='resolve actual rope grip, anchor and guide geometry/tolerances'))
    for i,a in enumerate(terminal):
        for b in old+terminal[:i]:
            status=primitive_pair(a,b)
            if status!=SEPARATED: stock.append(dict(pair=[a['id'],b['id']],status=status,actual_interference=None,witness_pose_deg=[q1,q2],required_fix='resolve fastening, mounting and interface load transfer'))
    return rope,stock,free_socket,tail_body


def combined_cad(v,posed,folder,q1,q2):
    folder=Path(folder); folder.mkdir(parents=True,exist_ok=True)
    # Reuse existing validated wrap mesh at q1=0, transform every vertex
    # to the actual pose. Add exact straight tail cylinders separately.
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        export_wrap(v,tmp,q2)
        raw=(Path(tmp)/'routing.obj').read_text(encoding='utf-8')
    base=obj_text(posed); offset=sum(line.startswith('v ') for line in base.splitlines()); lines=[]; groups={}; group=None
    t=math.radians(q1); u,w=math.cos(t),math.sin(t)
    for line in raw.splitlines():
        p=line.split()
        if not p or p[0]=='#': continue
        if p[0]=='o': group=p[1]; groups[group]=[[],[]]; lines.append(line)
        elif p[0]=='v':
            x,y,z=map(float,p[1:]); xyz=[u*x-w*y,w*x+u*y,z]; groups[group][0].append(xyz); lines.append('v '+' '.join(format(x,'.12g') for x in xyz))
        elif p[0]=='f':
            ids=[int(i)+offset for i in p[1:]]; lines.append('f '+' '.join(map(str,ids))); groups[group][1].append(ids)
    # Convert global indices to per-group indices in OpenSCAD.
    import json
    scad=scad_text(posed); start=offset+1
    for vs,fs in groups.values():
        scad+='polyhedron(points='+json.dumps(vs)+',faces='+json.dumps([[i-start for i in reversed(f)] for f in fs])+',convexity=10);\n'; start+=len(vs)
    obj=base+'\n'.join(lines)+'\n'
    stats=validate_mesh(obj); files={}
    for name,data in [('assembly.obj',obj),('assembly.scad',scad)]:
        p=folder/name; p.write_bytes(data.encode('utf-8')); files[name.split('.')[-1]]=dict(path=name,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
    return dict(files=files,mesh=stats)


def generate(report,directory):
    drive=report['drive_improvements']; seed=next(p for p in report['packages'] if p['architecture']=='cable'); src=next(v for v in drive['cable_variants'] if v['id']==drive['cable_selected_id'])
    v,g=shifted_cable(seed,src,-30.); parent=v['id']+'|tangent-socket-v1:6:1:0.25'
    parents=[r for r in report['followup_studies']['cable']['layouts'] if r['candidate_id']==parent]
    if len(parents)!=1 or parents[0]['parent_candidate_id']!=v['id']: raise ValueError('parent mismatch')
    cid=parent+'|terminal-mechanism-v1'; v['id']=cid; g['candidate_id']=cid; route=analyze(v)
    if route['blockers']: raise ValueError('route blocked')
    scenarios=[]; all_pairs=[]; all_free=[]; all_tails=[]; folder=Path(directory)/'terminal_mechanism'
    for q1 in (-120.,0.,120.):
        for q2 in (-150.,0.,150.):
            posed,term=mechanism(v,g,q1,q2); pairs,stock,free,tails=inspect(v,posed,term,q1,q2)
            all_pairs.extend(pairs); all_free.extend(free); all_tails.extend(tails); sub=f'q1_{int(q1)}_q2_{int(q2)}'
            # Add explicit rope tails as separate stock cylinders, touching
            # nominal free-route endpoints. Their real grip is unknown.
            for c in term:
                if c['id'].endswith('_socket'):
                    posed['components'].append(dict(c,id=c['id']+'_rope_tail',dimensions_mm=[v['stock']['diameter_mm']/2,6.,0.],source='nominal terminal insertion length hypothesis'))
            cad=combined_cad(v,posed,folder/sub,q1,q2)
            scenarios.append(dict(scenario_id=cid+f'|pose:{q1:g}:{q2:g}',q1_deg=q1,q2_deg=q2,terminal_geometry=term,rope_terminal_pairs=pairs,terminal_stock_pairs=stock,free_route_socket_pairs=free,tail_body_pairs=tails,CAD=cad,CAD_relative_folder=sub))
    stock_ledger=[]
    for c in term:
        dims=c['dimensions_mm']; volume=math.prod(dims) if c['shape']=='box' else math.pi*(dims[0]**2-dims[2]**2)*dims[1]
        stock_ledger.append(dict(component_id=c['id'],attachment_group=c['attachment_group'],
            geometry_scope='pose-specific stock; installed mass properties unknown',
            nominal_stock_volume_mm3=volume,material_density_kg_m3=None,actual_mass_kg=None))
    # Invert the parent rope-only K = 2 EA r²/L model; this is a
    # sensitivity, not an SKU-certified axial stiffness or adjustment stroke.
    elastic=[]
    for factor in (.75,1.,1.25):
        k={s['rope_only_K_Nm_rad'] for s in src['stiffness_scenarios'] if s['EA_factor_assumption']==factor}
        if len(k)!=1: raise ValueError('parent rope stiffness coverage')
        EA=k.pop()*v['single_cable_length_m']/(2*(v['pitch_radius_mm']/1000)**2)
        if not math.isfinite(EA) or EA<=0: raise ValueError('invalid parent EA')
        elastic.append(dict(EA_factor_assumption=factor,inferred_model_EA_N=EA,
            free_span_extension_at_mean_pretension_mm=1000*route['fixed_mean_pretension_N']*v['single_cable_length_m']/EA,
            free_span_extension_at_peak_tension_mm=1000*route['evidence']['anchor_peak_tension_reference_N']*v['single_cable_length_m']/EA,
            actual_required_stroke_mm=None))
    row=dict(candidate_id=cid,parent_candidate_id=parent,parent_source_digest=digest(parents[0]),relative_folder=folder.name,scenarios=scenarios,
        baseline_witness_counts=parents[0]['refined_witness_counts'],refined_witness_counts=dict(Counter(p['status'] for p in all_pairs)),
        comparison_scope='Matched free-route socket pairs exclude tails on both parent and child; tail-inclusive socket and full mechanism counts are separate populations, no clearance claim.',
        matched_free_route_socket_counts=dict(Counter(p['status'] for p in all_free)),
        tail_body_counts=dict(Counter(p['status'] for p in all_tails)),
        socket_only_witness_counts=dict(Counter(p['status'] for p in all_pairs if p['component_id'].endswith('_socket'))),
        nominal_free_length_m=v['single_cable_length_m'],nominal_terminal_insertion_each_end_mm=6.,nominal_full_length_each_rope_m=v['single_cable_length_m']+.012,
        fixed_mean_pretension_N=route['fixed_mean_pretension_N'],signed_load_references=route['signed_load_references'],route=route,inherited_route_collision=collision_samples(v,g),
        load_path=['rope','wedge stock (grip unresolved)','socket','adjusting screw','lock nut','anchor bridge','rotating drum support (connection unresolved)'],
        adjustment=dict(required_stroke_mm=None,actual_stroke_mm=None,nominal_free_path_change_mm=0.,elastic_extension_sensitivity=elastic,required_evidence='rope EA, constructional stretch, tolerance stack, seating and preload; installation adjustment only'),
        mass_ledger=dict(parent_link_components_unchanged=True,parent_socket_stock_retained=True,stock=stock_ledger,additional_rope_length_m=.024,additional_rope_mass_reference_kg=.024*src['stock']['mass_kg_per_m'],actual_complete_mass_kg=None),
        procurement_delta=[dict(part=name,sent=False,required_specification='actual drawing, fit, material, proof load and fatigue evidence',lots={str(n):dict(nominal_quantity=4*n,actual_quote_JPY=None) for n in (1,10,100)}) for name in ('socket','wedge','adjusting_screw','lock_nut','anchor_bridge','guide_saddle')],
        actual_capacity_N=None,actual_fatigue_cycles=None,actual_collision_free=None,actual_feasibility='unknown',physical_gates='OPEN',hardware_motion_authorized=False,
        limitations=['Wedge is annular stock proxy, not taper/grip design; no threaded or bracket-to-drum joint resolved.', 'Nominal tail insertion adds length and mass, actual termination/adjustment unknown. No installed claim.'])
    return dict(layouts=[row],physical_gates='OPEN',hardware_motion_authorized=False,actual_feasibility='unknown')
