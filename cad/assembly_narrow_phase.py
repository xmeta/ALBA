"""Analytical nominal primitive diagnostics at sampled poses, not hardware clearance."""
import itertools
import math
from collections import Counter

from assembly_clearance import bounds
from assembly_geometry import joint_limits, pose_assembly

EPS = 1e-7  # numerical ambiguity band in mm, NOT manufacturing tolerance
SEPARATED = 'MODEL_SEPARATED'
POSITIVE = 'MODEL_POSITIVE_VOLUME'
UNKNOWN = 'UNKNOWN_UNSUPPORTED_OR_BOUNDARY'


def _classify(margins):
    """Positive margins mean interior overlap; boundary band remains unknown."""
    if min(margins) < -EPS:
        return SEPARATED
    if min(margins) > EPS:
        return POSITIVE
    return UNKNOWN


def _axes(c):
    t=math.radians(c.get('rotation_z_deg',0.))
    return ((math.cos(t),math.sin(t)),(-math.sin(t),math.cos(t)))


def _dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def primitive_pair(a,b,ba=None,bb=None):
    """Return nominal solid classification; exact analytical tests up to EPS.

    Supported: planar OBBs, parallel z annuli, and horizontal annuli with
    exactly parallel reference directions. Broad-phase disjoint AABBs also
    prove nominal separation. Unsupported intersections remain unknown.
    """
    ba=bounds(a) if ba is None else ba; bb=bounds(b) if bb is None else bb
    if any(min(x[1],y[1])-max(x[0],y[0]) < -EPS for x,y in zip(ba,bb)):
        return SEPARATED
    delta=[y-x for x,y in zip(a['center_mm'],b['center_mm'])]
    if a['shape']==b['shape']=='box':
        aa,ab=_axes(a),_axes(b)
        da,db=a['dimensions_mm'],b['dimensions_mm']
        margins=[(da[2]+db[2])/2-abs(delta[2])]
        for axis in aa+ab:
            margins.append(sum(abs(_dot(axis,u))*h/2 for u,h in zip(aa,da))+
                           sum(abs(_dot(axis,u))*h/2 for u,h in zip(ab,db))-abs(_dot(axis,delta[:2])))
        return _classify(margins)
    if a['shape']==b['shape']=='ring':
        if a['axis']==b['axis']=='z':
            axial=abs(delta[2]); radial=math.hypot(*delta[:2])
        elif a['axis'] in ('x','y') and b['axis'] in ('x','y'):
            ta=a.get('rotation_z_deg',0.)+(90. if a['axis']=='y' else 0.)
            tb=b.get('rotation_z_deg',0.)+(90. if b['axis']=='y' else 0.)
            if (ta-tb)%180. != 0.:
                return UNKNOWN
            t=math.radians(ta); u=(math.cos(t),math.sin(t)); v=(-u[1],u[0])
            axial=abs(_dot(delta[:2],u)); radial=math.hypot(_dot(delta[:2],v),delta[2])
        else:
            return UNKNOWN
        ra,ha,ia=a['dimensions_mm']; rb,hb,ib=b['dimensions_mm']
        # Interiors of two planar annuli intersect iff outer discs overlap
        # and neither outer disc lies wholly within the other's inner hole.
        return _classify([(ha+hb)/2-axial,ra+rb-radial,radial+ra-ib,radial+rb-ia])
    return UNKNOWN


def diagnose(package,max_poses=49):
    """Deterministic adaptive sampling; no inference between evaluated poses.

    Seed 3x3 including limits. Refine cells with changing cross-attachment
    classifications first, then larger cells, then lexical coordinates.
    Each refinement adds cell midpoint and edge midpoints if budget permits.
    """
    if type(max_poses) is not int or not 9<=max_poses<=256:
        raise ValueError('max_poses must be integer in [9,256]')
    assembly=package['geometry']; cid=package['candidate_id']
    if assembly['candidate_id']!=cid:
        raise ValueError('candidate mismatch')
    parts=assembly['components']; ids=[p['id'] for p in parts]
    if len(set(ids))!=len(ids):
        raise ValueError('duplicate component')
    pairs=list(itertools.combinations(range(len(parts)),2))
    interfaces=package.get('nominal_interfaces',{})
    if interfaces.get('candidate_id',cid)!=cid:
        raise ValueError('interface candidate mismatch')
    intended={frozenset((r['male_id'],r['female_id'])) for r in interfaces.get('checks',[])}
    if any(not p<=set(ids) or len(p)!=2 for p in intended):
        raise ValueError('invalid nominal interface')
    limits=joint_limits(); x0,x1=limits['q1_deg']; y0,y1=limits['q2_deg']
    xm=(x0+x1)/2; ym=(y0+y1)/2
    cache={}; counts=Counter(); observed={}
    def sample(x,y):
        if (x,y) in cache:
            return
        posed=pose_assembly(assembly,x,y)['components']; bs=[bounds(c) for c in posed]
        vector=[]
        for i,j in pairs:
            a,b=posed[i],posed[j]; status=primitive_pair(a,b,bs[i],bs[j])
            known=frozenset((ids[i],ids[j])) in intended
            category=('INTENDED_INTERFACE_'+status if known else 'UNCLASSIFIED_'+status)
            counts[category]+=1
            if status!=SEPARATED or known:
                rec=observed.setdefault((i,j),dict(pair=[ids[i],ids[j]],nominal_interface=known,witnesses={},counts={}))
                rec['counts'][status]=rec['counts'].get(status,0)+1
                rec['witnesses'].setdefault(status,[x,y])
            if a['attachment_group']!=b['attachment_group']:
                vector.append(status)
        cache[x,y]=tuple(vector)
    for x,y in itertools.product((x0,xm,x1),(y0,ym,y1)):
        sample(x,y)
    cells=[(a,b,c,d) for (a,b),(c,d) in itertools.product(((x0,xm),(xm,x1)),((y0,ym),(ym,y1)))]
    def priority(cell):
        a,b,c,d=cell
        corners=[cache[x,y] for x,y in itertools.product((a,b),(c,d))]
        change=sum(len(set(v))>1 for v in zip(*corners))
        return (-change,-(b-a)*(d-c),cell)
    while cells and len(cache)<max_poses:
        cell=min(cells,key=priority); cells.remove(cell)
        a,b,c,d=cell; m=(a+b)/2; n=(c+d)/2
        needed=[p for p in ((m,n),(a,n),(b,n),(m,c),(m,d)) if p not in cache]
        remaining=max_poses-len(cache)
        for x,y in needed[:remaining]:
            sample(x,y)
        if len(needed)<=remaining:
            cells.extend((u,v,w,z) for (u,v),(w,z) in itertools.product(((a,m),(m,b)),((c,n),(n,d))))
    # Counts of separated samples omitted from individual unclassified records
    # are recoverable from pose_count minus nonseparated counts.
    for r in observed.values():
        r['counts'][SEPARATED]=len(cache)-sum(v for k,v in r['counts'].items() if k!=SEPARATED)
    return dict(candidate_id=cid,pose_count=len(cache),pair_count=len(pairs),max_poses=max_poses,
                sampled_poses_deg=[list(p) for p in cache],status_counts=dict(sorted(counts.items())),
                observed_pairs=list(observed.values()),numerical_ambiguity_mm=EPS,
                actual_collision_free=None,actual_fit_verified=None,physical_gates='OPEN',hardware_motion_authorized=False,
                limitations=['Analytical nominal primitives only; positive volume is not an actual hardware collision.',
                             'Unknown includes unsupported pairs and numerical boundary contacts; tolerances and fits not certified.',
                             'Nominal interface designation does not excuse positive-volume overlaps.',
                             'Adaptive samples are budget bounded; no between-sample guarantee.'])
