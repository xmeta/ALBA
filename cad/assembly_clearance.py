"""Conservative sampled envelope diagnostics, never a collision certification."""
import itertools
import math
from pathlib import Path

from assembly_geometry import joint_limits, pose_assembly, write_cad


def bounds(c):
    """Analytic AABB of full enclosing box/cylinder, including unsampled circle arcs."""
    d=c['dimensions_mm']; t=math.radians(c.get('rotation_z_deg',0.))
    u,v=abs(math.cos(t)),abs(math.sin(t))
    if c['shape']=='box':
        x,y,z=(k/2 for k in d)
        half=(u*x+v*y,v*x+u*y,z)
    else:
        r,h,_=d; h/=2
        axis=c['axis']
        if axis=='z':
            half=(r,r,h)
        elif axis=='x':
            half=(u*h+v*r,v*h+u*r,r)
        elif axis=='y':
            half=(v*h+u*r,u*h+v*r,r)
        else:
            raise ValueError('unknown axis')
    return [(x-h,x+h) for x,h in zip(c['center_mm'],half)]


def pair_relation(a,b):
    ids={a['id'],b['id']}
    if ids=={'spur_pinion','spur_wheel_rim'}:
        return 'INTENDED_MESH_UNVERIFIED'
    if ids in ({'direct_rotor','direct_stator'},):
        return 'SEPARATION_REQUIRED'
    if a['attachment_group']==b['attachment_group']:
        return 'SAME_ATTACHMENT_UNCLASSIFIED'
    return 'CROSS_ATTACHMENT_UNCLASSIFIED'


def pair_diagnostic(a,b,ba=None,bb=None):
    ba=bounds(a) if ba is None else ba; bb=bounds(b) if bb is None else bb
    gaps=[max(x[0]-y[1],y[0]-x[1]) for x,y in zip(ba,bb)]
    positive=[max(0.,g) for g in gaps]
    # Coaxial annuli permit a stronger radial lower bound than enclosing boxes.
    if a['shape']==b['shape']=='ring' and a['axis']==b['axis']=='z' and math.dist(a['center_mm'][:2],b['center_mm'][:2])<=1e-9:
        ar,_,ai=a['dimensions_mm']; br,_,bi=b['dimensions_mm']
        radial=max(ai-br,bi-ar)
        if radial>1e-9 or gaps[2]>1e-9:
            return 'SEPARATED_ENVELOPES',math.hypot(max(0.,radial),max(0.,gaps[2]))
        if radial>=-1e-9 or gaps[2]>=-1e-9:
            return 'ENVELOPE_CONTACT_POSSIBLE',0.
    if max(gaps)>1e-9:
        return 'SEPARATED_ENVELOPES',math.hypot(*positive)
    if max(gaps)>=-1e-9:
        return 'ENVELOPE_CONTACT_POSSIBLE',0.
    return 'ENVELOPE_OVERLAP_POSSIBLE',max(gaps)


def sweep(assembly,q1_values=None,q2_values=None):
    """Cartesian sample grid; retain every pair, including intended and static pairs."""
    limits=joint_limits()
    q1=list(range(-120,121,30)) if q1_values is None else list(q1_values)
    q2=list(range(-150,151,30)) if q2_values is None else list(q2_values)
    if not q1 or not q2 or len(set(q1))!=len(q1) or len(set(q2))!=len(q2):
        raise ValueError('empty or duplicate pose samples')
    records={}
    for x,y in itertools.product(q1,q2):
        posed=pose_assembly(assembly,x,y)
        parts=posed['components']; boxes=[bounds(c) for c in parts]
        for i,j in itertools.combinations(range(len(parts)),2):
            a,b=parts[i],parts[j]; key=(a['id'],b['id'])
            status,gap=pair_diagnostic(a,b,boxes[i],boxes[j])
            if key not in records:
                records[key]=dict(pair=list(key),attachment_groups=[a['attachment_group'],b['attachment_group']],relation=pair_relation(a,b),
                                  separated_samples=0,contact_possible_samples=0,overlap_possible_samples=0,minimum_signed_envelope_proxy_mm=None,witness=None)
            r=records[key]
            r[{'SEPARATED_ENVELOPES':'separated_samples','ENVELOPE_CONTACT_POSSIBLE':'contact_possible_samples','ENVELOPE_OVERLAP_POSSIBLE':'overlap_possible_samples'}[status]]+=1
            if r['minimum_signed_envelope_proxy_mm'] is None or gap<r['minimum_signed_envelope_proxy_mm']:
                r['minimum_signed_envelope_proxy_mm']=gap
                r['witness']=dict(q1_deg=x,q2_deg=y,status=status)
    return dict(candidate_id=assembly['candidate_id'],joint_limits=limits,q1_samples_deg=q1,q2_samples_deg=q2,
                pose_count=len(q1)*len(q2),pair_count=len(records),pairs=list(records.values()),
                physical_gates='OPEN',actual_collision_free=None,hardware_motion_authorized=False,
                limitations=['Conservative AABB enclosing primitives; negative proxy is not penetration depth.',
                             'Sampled poses only, no between-sample guarantee; missing part geometry, tolerance, cable deformation and intended contacts unresolved.'])


def write_pose_examples(assembly,directory):
    out={}
    for name,q1,q2 in [('extended',0.,0.),('folded',30.,-150.)]:
        out[name]=write_cad(pose_assembly(assembly,q1,q2),Path(directory)/name)
    return out


def nominal_interfaces(assembly):
    """Dimension checks on source-model mating surfaces, not manufacturing fits."""
    parts={c['id']:c for c in assembly['components']}
    if len(parts)!=len(assembly['components']) or assembly['pose']['q1_deg']!=0 or assembly['pose']['q2_deg']!=0:
        raise ValueError('unique extended reference components required')
    checks=[]
    def mate(male,female,role):
        a,b=parts[male],parts[female]
        if a['shape']!='ring' or b['shape']!='ring' or a['axis']!=b['axis']:
            raise ValueError('expected coaxial cylindrical interface')
        k='xyz'.index(a['axis'])
        off=math.hypot(*(a['center_mm'][i]-b['center_mm'][i] for i in range(3) if i!=k))
        ma,mb=a['dimensions_mm'],b['dimensions_mm']
        gap=2*(mb[2]-ma[0])
        lo=max(a['center_mm'][k]-ma[1]/2,b['center_mm'][k]-mb[1]/2)
        hi=min(a['center_mm'][k]+ma[1]/2,b['center_mm'][k]+mb[1]/2)
        checks.append(dict(male_id=male,female_id=female,interface=role,
                           nominal_male_diameter_mm=2*ma[0],nominal_female_diameter_mm=2*mb[2],
                           nominal_diametral_gap_mm=gap,nominal_axis_offset_mm=off,
                           nominal_axial_engagement_mm=max(0.,hi-lo),
                           nominal_contact_only=abs(gap)<1e-9 and off<1e-9 and hi>lo,
                           male_tolerance_mm=None,female_tolerance_mm=None,assembly_temperature_C=None,
                           worst_case_fit_interval_mm=None,actual_fit_verified=False,
                           required_evidence='manufacturing drawing, actual part tolerances, fit/retention selection, inspection and independent review'))
    for male,female in [('shoulder_shaft','J1_lower_bearing'),('shoulder_shaft','J1_nested_bearing'),
                        ('J1_lower_bearing','shoulder_J1_lower_seat'),('J1_nested_bearing','shoulder_sleeve_terminal'),
                        ('shoulder_sleeve_long','J2_lower_bearing'),('shoulder_sleeve_long','J2_upper_bearing'),
                        ('J2_lower_bearing','shoulder_J2_lower_seat'),('J2_upper_bearing','shoulder_J2_upper_seat'),
                        ('elbow_steel_stub','elbow_bearing'),('elbow_bearing','elbow_outer_seat')]:
        mate(male,female,'bearing nominal seat')
    for sign,side in [('-1','left'),('1','right')]:
        for prefix,link in [('link_shoulder_','upper'),('link_','fore')]:
            tube=link+'_tube_'+side
            adhesive=prefix+'adhesive'+sign
            for tag in ('plug_root','plug_hollow'):
                mate(prefix+tag+sign,adhesive,'insert to modeled adhesive')
            mate(adhesive,tube,'modeled adhesive to tube bore')
    return dict(candidate_id=assembly['candidate_id'],checks=checks,
                check_count=len(checks),actual_assembly_fit_verified=None,physical_gates='OPEN',
                limitations=['Nominal geometry only; zero diametral gap is an intended reference boundary, not a specified fit.',
                             'No worst-case tolerance calculation until tolerance ranges are obtained.',
                             'Contact, adhesives and retention must be verified with actual drawings, load and process evidence.'])
