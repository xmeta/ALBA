"""Deterministic 3D research assembly; dimensions in mm, no release authority.

SCAD and OBJ describe the same stock/envelope primitives at one extended pose.
The mesh is a collection of closed component surfaces, not a boolean union.
"""
import json
import math
import re
import tomllib
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
N = 64
DESIGNS = {'balanced': (16., 52., 33.), 'light': (16., 52., 33.),
           'section': (16., 53., 33.)}

def joint_limits():
    with (ROOT/'config/nominal.toml').open('rb') as f:
        j=tomllib.load(f)['joint']
    return dict(q1_deg=[-120.,120.],q2_deg=[j['q2_min_deg'],j['q2_max_deg']],
                q1_basis='cad/envelope.py provisional screen',q2_basis='config/nominal.toml')


def attachment(c):
    """Owner of the geometric envelope, not a resolved bearing/drive installation."""
    n,r=c['id'],c['role']
    if n in ('J1_lower_bearing','J1_nested_bearing','J2_lower_bearing','J2_upper_bearing'):
        return 'base','coaxial catalogue envelope only; race attachment and relative rotation unresolved'
    if n in ('direct_motor_kit','elbow_bearing','load_retention','elbow_guard'):
        return 'upper','provisional joint envelope; moving internal parts unresolved'
    if n.startswith(('spur_wheel_','cable_cable_','elbow_outer_','elbow_rotor_','elbow_flange_')) or n in ('direct_rotor','remote_pulley_elbow','elbow_web','elbow_output_adapter','cable_drum_elbow') or r in ('fore_link','tool'):
        return 'fore','source fore ownership or provisional tool/output attachment'
    if n.startswith(('spur_motor','spur_pinion','elbow_steel','elbow_inner','remote_belt_span','cable_span','direct_stator')) or r=='upper_link' or n in ('upper_guard','harness','shoulder_shaft','shoulder_pulley_output'):
        return 'upper','source upper ownership or provisional upper attachment'
    return 'base','base-fixed envelope; coaxial spin or flexible motion unresolved'


def pose_assembly(assembly,q1_deg,q2_deg):
    limits=joint_limits()
    for key,value in [('q1_deg',q1_deg),('q2_deg',q2_deg)]:
        if not math.isfinite(value) or not limits[key][0]<=value<=limits[key][1]:
            raise ValueError('pose outside screening range: '+key)
    def rot(x,y,deg):
        t=math.radians(deg); return x*math.cos(t)-y*math.sin(t),x*math.sin(t)+y*math.cos(t)
    elbow=rot(240.,0.,q1_deg)
    parts=[]
    for c in assembly['components']:
        group,basis=attachment(c)
        group=c.get('attachment_group',group); basis=c.get('attachment_basis',basis)
        x,y,z=c.get('reference_center_mm',c['center_mm'])
        angle=0. if group=='base' else q1_deg if group=='upper' else q1_deg+q2_deg
        if group=='fore':
            u,v=rot(x-240.,y,angle); center=[elbow[0]+u,elbow[1]+v,z]
        else:
            u,v=rot(x,y,angle); center=[u,v,z]
        parts.append(dict(c,reference_center_mm=[x,y,z],center_mm=center,rotation_z_deg=angle,
                          attachment_group=group,attachment_basis=basis))
    return dict(assembly,components=parts,pose=dict(q1_deg=q1_deg,q2_deg=q2_deg,axes='x link, y vertical, z joint'),joint_limits=limits)


def _source_case(source_data, name, key):
    if not source_data or name not in source_data:
        return None
    src = source_data[name]
    def identity(r):
        if name == 'integrated':
            return [r['case_id'], r['design_id']]
        if 'source_identity' in r:
            return list(r['source_identity'])
        prefix = [r['case_id'], r['design_id']]
        if name == 'direct':
            p = r.get('package')
            return prefix+[p[x] for x in ('active_package_mass_kg','rotor_mass_fraction','outer_radius_mm')] if p else None
        if name == 'cable':
            return prefix+[r['diameter_mm'],r['shell_wall_mm']]
        if name == 'belt':
            return prefix+[r['scenario']]
        return None
    matches = [r for r in src.get('cases',[src]) if identity(r)==list(key)]
    if len(matches)!=1:
        raise ValueError('missing or duplicate source case: '+name)
    return matches[0]


def build(candidate, source_data=None):
    """Return serializable geometry and preserved source allocation, without mass inference."""
    a, k = candidate['architecture'], candidate['source_identity']
    cid = candidate['id']
    if not isinstance(cid, str) or not cid or a not in ('belt', 'cable', 'direct', 'spur'):
        raise ValueError('candidate identity')
    if len(k) < 3 or k[1] not in DESIGNS:
        raise ValueError('unsupported source design')
    chord, trim, fore_z = DESIGNS[k[1]]
    integrated = _source_case(source_data,'integrated',k[:2])
    kind = candidate.get('kind', a)
    drive_name = 'spur' if a=='spur' else 'catalogue' if kind=='catalogue-ro' else a
    drive = _source_case(source_data,drive_name,k)
    tip = _source_case(source_data,'belt',list(k[:2])+['G_tip_compact']) if a!='belt' and source_data and 'belt' in source_data else drive if a=='belt' else None
    stations = []
    hub = None
    if integrated:
        chord, trim, fore_z = [integrated[x] for x in ('chord_mm','trim_mm','fore_z_mm')]
        stations = integrated['geometry']['revised_elbow_annular_stations']
        hub = next(s['ri'] for s in stations if s['name']=='web')
    components = []
    shoulder = None

    def add(name, role, shape, center, dims, source, missing, axis='z', status='PROVISIONAL_ENVELOPE'):
        if any(not math.isfinite(x) for x in center+dims) or any(x <= 0 for x in (dims if shape=='box' else dims[:2])):
            raise ValueError('invalid dimensions')
        if not re.fullmatch(r'[A-Za-z0-9_-]+',name) or any(c['id']==name for c in components):
            raise ValueError('invalid or duplicate component ID: '+name)
        components.append(dict(id=name, role=role, shape=shape, center_mm=list(center),
                               dimensions_mm=list(dims), axis=axis, geometry_status=status,
                               source=source, missing_geometry=missing, actual_geometry_verified=False))

    def box(name, role, center, size, source='assembly layout hypothesis', missing='holes, fits, fasteners, material'):
        add(name, role, 'box', center, size, source, missing)

    def ring(name, role, center, ro, length, ri=0., source='assembly layout hypothesis',
             missing='actual drawing, fits, fasteners', axis='z', status='PROVISIONAL_ENVELOPE'):
        if not 0 <= ri < ro or length <= 0:
            raise ValueError('invalid ring')
        add(name, role, 'ring', center, (ro, length, ri), source, missing, axis, status)

    def stock(*args, **kwargs):
        ring(*args, **kwargs, status='SOURCE_MODEL_STOCK')

    def source_row(r, prefix, role):
        name = 'tool_interface' if prefix=='tool_' and r['name']=='tip_bridge' else prefix+re.sub(r'[^A-Za-z0-9_-]+','_',r['name'])
        dx = 240. if r['owner']=='fore' else 0.
        source = 'candidate-specific upstream dimensioned stock row '+r['name']
        if 'box_mm' in r:
            b = r['box_mm']
            add(name,role,'box',tuple((b[i]+b[i+1])/2+(dx if i==0 else 0.) for i in (0,2,4)),
                tuple(b[i+1]-b[i] for i in (0,2,4)),source,'holes, pockets, contacts and manufactured geometry',status='SOURCE_MODEL_STOCK')
        elif all(x in r for x in ('x_interval_mm','axis_yz_mm','ri_mm','ro_mm')):
            lo,hi = r['x_interval_mm']; y,z = r['axis_yz_mm']
            stock(name,role,((lo+hi)/2+dx,y,z),r['ro_mm'],hi-lo,r['ri_mm'],axis='x',source=source)

    box('base', 'base', (0., -100., -100.), (300., 20., 230.))
    box('base_frame', 'base', (0., -50., -100.), (110., 80., 100.))
    ring('shoulder_support', 'shoulder', (0., 0., -45.), 40., 90., 15.)
    ring('shoulder_shaft', 'shoulder', (0., 0., -35.), 15., 110.)
    if integrated:
        # integrated_link_allocations.STOCK fixes this support configuration.
        # The sleeve section and bearing stations are modeled stock references.
        components[:] = [c for c in components if c['id'] not in ('shoulder_support','shoulder_shaft')]
        if source_data and 'shoulder' in source_data:
            rows=source_data['shoulder']['stocks']
            matches=[r for r in rows if r['stock_key']==[-125.,26.,'61908-2RS1',-94.,7.,17.]]
            if len(matches)!=1:
                raise ValueError('shoulder stock identity')
            shoulder=matches[0]
        if shoulder:
            rows=[r for r in shoulder['rows'] if r['name']!='J2_sleeve']+shoulder['material_sections']
        else:
            rows=[dict(name='J1_shaft',ri=7.,ro=8.5,z0=-154.5,z1=25.),
                  dict(name='sleeve_long',ri=17.,ro=20.,z0=-101.,z1=4.),
                  dict(name='sleeve_terminal',ri=15.,ro=20.,z0=4.,z1=19.)]
            for name,sku,z in [('J1_lower_bearing','61903-2RS1',-151.),('J1_nested_bearing','61903-2RS1',12.),('J2_lower_bearing','61908-2RS1',-94.),('J2_upper_bearing','61908-2RS1',-36.75)]:
                file='shoulder_bearing_leads.json' if sku=='61903-2RS1' else 'nested_bearing_leads.json'
                b=next(r for r in json.loads((ROOT/'bom'/file).read_text(encoding='utf-8'))['bearings'] if r['sku']==sku)
                rows.append(dict(name=name,sku=sku,ri=b['d']/2,ro=b['D']/2,z0=z-b['B']/2,z1=z+b['B']/2))
        for r in rows:
            name='shoulder_shaft' if r['name']=='J1_shaft' else r['name'] if 'sku' in r else 'shoulder_'+r['name']
            stock(name,'shoulder',(0.,0.,(r['z0']+r['z1'])/2),r['ro'],r['z1']-r['z0'],r['ri'],
                  source='cad/coupled_support_lanes.py stock / integrated_link_allocations.STOCK'+(' / '+r['sku'] if 'sku' in r else ''),
                  missing='catalogue bearing or stock envelope; actual fits, races, fasteners and installation')
            if 'sku' in r:
                components[-1]['catalogue_sku']=r['sku']
    ring('shoulder_motor', 'shoulder_drive', (-100., 0., -125.), 54.15, 28.,
         source='cad/envelope.py nominal motor body; mounting position provisional')
    for name, x, r in [('input', -100., 30*5/(2*math.pi)), ('output', 0., 90*5/(2*math.pi))]:
        ring('shoulder_pulley_'+name, 'shoulder_drive', (x, 0., -100.), r, 25.,
             source='config/nominal.toml primary pitch radius and width; position provisional',
             missing='actual teeth, hub, flange and alignment')
    box('shoulder_transmission', 'shoulder_drive', (-50., 0., -100.), (100., 4., 25.),
        missing='actual belt tangency, wrap and tension')
    for sign, side in [(-1, 'left'), (1, 'right')]:
        stock('upper_tube_'+side, 'upper_link', (120., sign*chord, 0.), 10., 240.-2*trim, 9.,
              source='cad/integrated_link_allocations.py revise/DESIGNS', axis='x',
              missing='laminate and bonded joint details')
        stock('fore_tube_'+side, 'fore_link', (358., sign*15., fore_z), 9., 140., 8.,
              source='cad/evidence_mass_tip.py tip_stock; CPFT1816RC reference', axis='x',
              missing='laminate and bonded joint details')
    for sign, side in [(-1, 'lower'), (1, 'upper')]:
        add('upper_web_'+side, 'upper_link', 'box', (120., 0., sign*9.75),
            (240.-2*trim, 2*chord, .5), 'cad/integrated_link_allocations.py revise; axial placement hypothesis',
            'laminate, joints and axial placement')
        add('fore_web_'+side, 'fore_link', 'box', (358.,0.,fore_z+sign*8.75),
            (140.,30.,.5),'cad/mass_budget.py fore shear web proxy; axial placement hypothesis',
            'laminate, joints and axial placement')
    if integrated:
        for r in integrated['mass_ledger']:
            if r['name'] in ('two trimmed tubes','two shear webs'):
                continue
            source_row(r,'link_',r['owner']+'_link')
        # Non-belt drives replace the original belt output rim, web and flanges.
        for s in stations:
            if a!='belt' and s['name'] in ('rim','web','flange_negative','flange_positive'):
                continue
            name = 'elbow_bearing' if s['name']=='ring_catalogue' else 'remote_pulley_elbow' if s['name']=='rim' else 'elbow_'+s['name']
            stock(name,'remote_drive' if s['name'] in ('rim','web','flange_negative','flange_positive') else 'elbow_support',(240.,0.,(s['z0']+s['z1'])/2),
                  s['ro'],s['z1']-s['z0'],s['ri'],source='integrated candidate revised_elbow_annular_stations',
                  missing='race detail, pockets, exact fits and retention')
    else:
        box('upper_root', 'upper_link', (trim/2, 0., 0.), (trim, 2*chord+20., 20.))
        box('upper_elbow_bridge', 'upper_link', (240.-trim/2, 0., -15.), (trim, 2*chord+20., 6.))
        ring('elbow_bearing', 'elbow_support', (240., 0., 0.), 25., 18., 15.,
             missing='exact candidate bearing drawing, retention, race interfaces')
        ring('elbow_output_adapter', 'elbow_support', (240., 0., fore_z/2), 20., fore_z, 15.)
        box('fore_root', 'fore_link', (264., 0., fore_z+3.), (48., 48., 6.))
    compact = a != 'belt' or k[2] == 'G_tip_compact'
    thickness = 4. if compact else 6. if k[2] == 'G_tip_long' else 18.
    if tip and tip.get('tip_geometry'):
        for r in tip['mass_ledger']:
            if r['name'].startswith('tip_'):
                source_row(r,'tool_','tool')
    else:
        box('tool_interface', 'tool', (434., 0., fore_z), (12., 48., thickness),
        source='cad/evidence_mass_tip.py tip_stock' if compact or k[2]=='G_tip_long' else 'assembly layout hypothesis',
        missing='tool mounting pattern, fasteners and attachment capacity')
    box('balancer_carriage', 'balancer', (0., -60., -170.), (80., 50., 30.),
        missing='carriage lock, spring anchor and 70 mm travel clearance')
    for i, x in enumerate((-30., 30.)):
        ring('balancer_spring_'+str(i), 'balancer', (x, -25., -170.), 10., 70., axis='y',
             missing='spring geometry, preload, anchor and routing')
    box('upper_guard', 'guard', (120., 0., 24.), (200., 80., 3.), missing='guard coverage, attachment and clearance')
    box('harness', 'services', (120., -35., 10.), (200., 8., 8.), missing='actual bend radius and strain relief')
    ring('elbow_guard', 'guard', (240., 0., -28.), 50., 3., missing='guard coverage and actual fasteners')
    ring('load_retention', 'safety', (240., 0., fore_z+15.), 28., 10., missing='independent brake, rated holding torque and mount')
    if a in ('belt', 'cable'):
        ring('remote_motor', 'remote_drive', (100., 0., -125.), 54.15, 28.,
             source='cad/envelope.py nominal motor body; mounting position provisional')
        ring('remote_primary_input', 'remote_drive', (100., 0., -65.), 30*5/(2*math.pi), 25.,
             source='config/nominal.toml primary pitch radius and width; position provisional')
        ring('remote_primary_output', 'remote_drive', (0., 0., -65.), 75*5/(2*math.pi), 25.,
             source='config/nominal.toml J2 pitch radius and width; position provisional')
        box('remote_primary_span', 'remote_drive', (50., 0., -65.), (100., 4., 25.), missing='actual tangency and wrap')
        r = 110/math.pi
        if a == 'belt':
            for name, x in [('shoulder', 0.)] if integrated else [('shoulder', 0.), ('elbow', 240.)]:
                ring('remote_pulley_'+name, 'remote_drive', (x, 0., 0.), r, 25.,
                     source='config/nominal.toml pitch radius and belt width', missing='teeth, bore, flange, retention')
            for s in (-1, 1):
                box('remote_belt_span_'+str(s), 'remote_drive', (120., s*r, 0.), (240., 3.6, 25.),
                    source='config/nominal.toml remote thickness proxy', missing='wrap, teeth, actual belt cross section')
        else:
            d, wall = k[2:4]
            floor = r-d/2
            for x, name in [(0., 'shoulder')] if drive else [(0., 'shoulder'), (240., 'elbow')]:
                ring('cable_drum_'+name, 'remote_drive', (x, 0., 4.25), floor, 28.5, floor-wall,
                     source='cad/tendon_drive_concept.py cable_geometry; shoulder drum extrapolated', missing='grooves, anchors, hub and retention')
            if drive:
                for s in drive['geometry']['drum_annuli']:
                    stock('cable_'+s['name'],'remote_drive',(240.,0.,(s['z0']+s['z1'])/2),s['ro'],s['z1']-s['z0'],s['ri'],
                          source='candidate cable drum_annuli',missing='grooves, anchor and retention')
            for s in (-1, 1):
                stock('cable_span_'+str(s), 'remote_drive', (120., s*r, s*6.), d/2, 240., axis='x',
                      source='cad/tendon_drive_concept.py cable_geometry', missing='wrap, wire strands and termination')
    elif a == 'direct':
        if candidate.get('kind') == 'catalogue-ro':
            obs = _motor(k[2])
            ring('direct_motor_kit', 'remote_drive', (240., 0., 0.), obs['outer_diameter_mm']/2,
                 obs['axial_envelope_reference_mm'], (obs['bore_diameter_mm'] or 0.)/2,
                 source='bom/motor_catalogue_observations.json '+k[2], missing='rotor/stator drawing, bore if unknown, airgap and mount')
        else:
            radius = k[4]
            # Exact hub requires source annular stations. Do not infer from allocation mass.
            hub = hub if hub is not None else 20.5
            mid = (hub+radius)/2
            p = drive['package'] if drive else None
            intervals = [(name,*p[name+'_annulus_mm']) for name in ('rotor','stator')] if p else [('rotor', hub, mid-.25), ('stator', mid+.25, radius)]
            z0,z1 = p['axial_interval_mm'] if p else (-10.,10.)
            for name, ri, ro in intervals:
                ring('direct_'+name, 'remote_drive', (240., 0., (z0+z1)/2), ro, z1-z0, ri,
                     source='candidate direct package' if p else 'cad/direct_drive_reference.py package; hub provisional unless integrated source supplied',
                     missing='electromagnetic geometry and mount',status='SOURCE_MODEL_STOCK' if p else 'PROVISIONAL_ENVELOPE')
    else:
        mid, ratio, width, web = k[2:6]
        obs = _motor(mid)
        g = drive['geometry'] if drive else None
        center = 1000*g['motor_axis_upper_x_m'] if g else 240.-15.*(1+ratio)
        ring('spur_motor', 'remote_drive', (center, 0., -width/2-2-obs['axial_envelope_reference_mm']/2),
             obs['outer_diameter_mm']/2, obs['axial_envelope_reference_mm'],
             source='bom/motor_catalogue_observations.json '+mid, missing='motor bore and mounting geometry')
        pin = g['pinion'] if g else dict(outer_radius_mm=16.5,face_width_mm=width,bore_radius_mm=6.)
        stock('spur_pinion', 'remote_drive', (center, 0., 0.), pin['outer_radius_mm'], pin['face_width_mm'], pin['bore_radius_mm'],
              source='cad/spur_elbow_reference.py gear_blank', missing='actual involute teeth and shaft fit')
        # Preserve source web/face widths. Candidate-specific bore is not encoded in the ID.
        bore, rim, outer = hub if hub is not None else 20.5, 1.5*(20*ratio-2.5)/2-3., 1.5*(20*ratio+2)/2
        annuli = [(x['ri_mm'],x['ro_mm'],x['thickness_mm']) for x in drive['wheel_stock']['annuli']] if drive else [(bore,bore+2.,width),(bore+2.,rim,web),(rim,outer,width)]
        if len(annuli)!=3 or any(not 0<ri<ro or t<=0 for ri,ro,t in annuli) or any(annuli[i][1]!=annuli[i+1][0] for i in (0,1)):
            raise ValueError('invalid spur wheel radial partition')
        for name, (ri, ro, t) in zip(('hub','web','rim'),annuli):
            ring('spur_wheel_'+name, 'remote_drive', (240., 0., 0.), ro, t, ri,
                 source='candidate spur wheel_stock annuli' if drive else 'cad/webbed_spur_reference.py wheel_stock; bore provisional unless integrated source supplied',
                 missing='actual teeth, fillets and fits',status='SOURCE_MODEL_STOCK' if drive else 'PROVISIONAL_ENVELOPE')
    return pose_assembly(dict(candidate_id=cid, architecture=a, source_identity=list(k),
                modeled_link_mass_com_inertia=candidate['modeled_link_mass_com_inertia'],
                components=components, source_geometry_matches=dict(integrated=bool(integrated),drive=bool(drive),tip=bool(tip),shoulder=bool(shoulder)),
                pose=dict(q1_deg=0., q2_deg=0., axes='x link, y vertical, z joint'),
                physical_gates='OPEN', hardware_motion_authorized=False,
                actual_complete_CAD=None, actual_collision_free=None,
                limitations=['Single extended pose; overlapping envelopes and intended contacts not resolved.',
                             'No manufactured geometry, inferred mass, swept clearance or hardware approval.']),0.,0.)


def _motor(mid):
    rows = json.loads((ROOT/'bom/motor_catalogue_observations.json').read_text(encoding='utf-8'))['observations']
    return next(r for r in rows if r['id'] == mid)


def _mesh(c):
    """Triangles with outward orientation, including inner cylindrical faces."""
    d = c['dimensions_mm']
    if c['shape'] == 'box':
        x, y, z = (v/2 for v in d)
        v = [(-x,-y,-z),(x,-y,-z),(x,y,-z),(-x,y,-z),(-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)]
        quads = [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
        faces = [(a,b,c) for a,b,c,e in quads]+[(a,c,e) for a,b,c,e in quads]
    else:
        ro, length, ri = d
        v = [(r*math.cos(2*math.pi*i/N), r*math.sin(2*math.pi*i/N), z)
             for r in ([ro,ri] if ri else [ro]) for z in (-length/2,length/2) for i in range(N)]
        faces = []
        def quad(a,b,c,d):
            faces.extend([(a,b,c),(a,c,d)])
        for i in range(N):
            j = (i+1)%N
            quad(i,j,j+N,i+N)
            if ri:
                quad(i+2*N,i+3*N,j+3*N,j+2*N)
                quad(i,i+2*N,j+2*N,j)
                quad(i+N,j+N,j+3*N,i+3*N)
        if not ri:
            v.extend([(0.,0.,-length/2),(0.,0.,length/2)])
            for i in range(N):
                j = (i+1)%N
                faces.extend([(2*N,j,i),(2*N+1,i+N,j+N)])
    center = c['center_mm']
    def transform(p):
        x,y,z = p
        q = (z,y,-x) if c['axis']=='x' else (x,z,-y) if c['axis']=='y' else p
        t=math.radians(c.get('rotation_z_deg',0.))
        u,v,w=q
        return (u*math.cos(t)-v*math.sin(t)+center[0],u*math.sin(t)+v*math.cos(t)+center[1],w+center[2])
    return [transform(p) for p in v], faces


def obj_text(assembly):
    lines = ['# ALBA research envelopes; mm; candidate '+assembly['candidate_id']]
    offset = 1
    for c in assembly['components']:
        v, f = _mesh(c)
        lines.append('o '+c['id'])
        lines.extend('v '+' '.join(format(x,'.12g') for x in p) for p in v)
        lines.extend('f '+' '.join(str(i+offset) for i in p) for p in f)
        offset += len(v)
    return '\n'.join(lines)+'\n'


def scad_text(assembly):
    lines = ['// ALBA research envelopes, mm; candidate '+assembly['candidate_id'], '$fn=64;']
    for c in assembly['components']:
        d = c['dimensions_mm']
        prefix = 'translate('+str(c['center_mm'])+') rotate([0,0,'+str(c.get('rotation_z_deg',0.))+']) '
        lines.append('// '+c['id']+' '+c['geometry_status'])
        if c['shape']=='box':
            lines.append(prefix+'cube('+str(d)+', center=true);')
        else:
            ro,h,ri = d
            rotation = {'x':'rotate([0,90,0]) ', 'y':'rotate([-90,0,0]) ', 'z':''}[c['axis']]
            outer = f'cylinder(r={ro},h={h},center=true);'
            inner = f'cylinder(r={ri},h={h+2},center=true);'
            lines.append(prefix+rotation+('difference() { '+outer+' '+inner+' }' if ri else outer))
    return '\n'.join(lines)+'\n'


def validate_mesh(obj):
    """Parse exported OBJ; verify each object is a closed, oriented, nonzero solid."""
    vertices, groups = [], {}
    current = None
    for line in obj.splitlines():
        p = line.split()
        if not p or p[0]=='#':
            continue
        if p[0]=='o':
            current = p[1]
            if current in groups:
                raise ValueError('duplicate object')
            groups[current] = [len(vertices), [], []]
        elif p[0]=='v' and current is not None:
            v = tuple(map(float,p[1:]))
            if len(v)!=3 or not all(map(math.isfinite,v)):
                raise ValueError('invalid vertex')
            vertices.append(v)
            groups[current][1].append(v)
        elif p[0]=='f' and current is not None:
            f = tuple(int(i)-1 for i in p[1:])
            if len(f)!=3 or len(set(f))!=3 or any(i<groups[current][0] or i>=len(vertices) for i in f):
                raise ValueError('invalid face')
            groups[current][2].append(f)
        else:
            raise ValueError('unexpected OBJ record')
    if not groups:
        raise ValueError('no objects')
    stats = {}
    for name,(offset,vs,faces) in groups.items():
        if not vs or not faces or set(i for f in faces for i in f)!=set(range(offset,offset+len(vs))):
            raise ValueError('unused vertices or empty mesh')
        edges = Counter()
        volume = 0.
        origin = vs[0]
        for f in faces:
            a,b,c = [tuple(x-y for x,y in zip(vertices[i],origin)) for i in f]
            u,v = [tuple(x-y for x,y in zip(p,a)) for p in (b,c)]
            cross = lambda x,y: (x[1]*y[2]-x[2]*y[1],x[2]*y[0]-x[0]*y[2],x[0]*y[1]-x[1]*y[0])
            if math.hypot(*cross(u,v))<=1e-10:
                raise ValueError('degenerate triangle')
            volume += sum(x*y for x,y in zip(a,cross(b,c)))/6
            edges.update(zip(f, f[1:]+f[:1]))
        if volume<=0 or any(n!=1 or edges[(b,a)]!=1 for (a,b),n in edges.items()):
            raise ValueError('nonclosed or incorrectly oriented mesh')
        stats[name] = dict(vertices=len(vs), triangles=len(faces), volume_mm3=volume,
                           bounds_mm=[[min(p[i] for p in vs),max(p[i] for p in vs)] for i in range(3)])
    return stats


def write_cad(assembly, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    obj = obj_text(assembly)
    validate_mesh(obj)
    paths = {'scad': directory/'assembly.scad', 'obj': directory/'assembly.obj'}
    for kind, content in [('scad', scad_text(assembly)), ('obj', obj)]:
        paths[kind].write_bytes(content.encode('utf-8'))
    return paths
