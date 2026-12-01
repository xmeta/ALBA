"""Reproducible ALBA packaging screen; NOT manufacturing CAD or collision certification.
Coordinates: mm; XY motion plane, Z joint axis. Extruded planar capsules
bound the represented parts. Intended contacts are excluded explicitly by group.
"""
import argparse
import itertools
import json
import math
from dataclasses import dataclass
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'simulation'))
from alba2_model import load_model, solve_center_distance
from scope import validate_scope

@dataclass(frozen=True)
class Part:
    name: str
    group: str
    a: tuple
    b: tuple
    r: float
    z: float
    half: float


def add(a,b): return (a[0]+b[0],a[1]+b[1])
def sub(a,b): return (a[0]-b[0],a[1]-b[1])
def mul(a,s): return (a[0]*s,a[1]*s)
def dot(a,b): return a[0]*b[0]+a[1]*b[1]
def cross(a,b): return a[0]*b[1]-a[1]*b[0]
def length(a): return math.hypot(*a)
def unit(deg): return (math.cos(math.radians(deg)),math.sin(math.radians(deg)))
def normal(a): return (-a[1],a[0])
def point_seg(p,a,b):
    d=sub(b,a); n=dot(d,d)
    t=max(0.,min(1.,dot(sub(p,a),d)/n)) if n else 0.
    return length(sub(p,add(a,mul(d,t))))
def segment_dist(a,b,c,d):
    u=sub(b,a); v=sub(d,c); w=sub(c,a); det=cross(u,v)
    if abs(det)>1e-10:
        t=cross(w,v)/det; s=cross(w,u)/det
        if 0<=t<=1 and 0<=s<=1: return 0.
    return min(point_seg(a,c,d),point_seg(b,c,d),point_seg(c,a,b),point_seg(d,a,b))

def clearance(a,b):
    xy=segment_dist(a.a,a.b,b.a,b.b)-a.r-b.r
    z=abs(a.z-b.z)-a.half-b.half
    # positive is true distance between extruded capsule envelopes;
    # negative is a signed overlap proxy, not penetration depth of real parts.
    return math.hypot(max(0,xy),max(0,z)) if max(xy,z)>0 else max(xy,z)


def assembly(m,q1,q2,forearm_z=0.):
    validate_scope(m)
    thickness=m.geometry.remote_belt_radial_thickness*1000
    primary_half=m.belts.primary_width*500
    remote_half=m.belts.remote_width*500
    # Both belt families use the same provisional thickness proxy, not vendor dimensions.
    radial_allowance=max(3.,thickness)
    p=m.belts.pitch*1000; L1=m.arm.L1*1000; L2=m.arm.L2*1000
    r=lambda n:n*p/(2*math.pi)
    parts=[]; O=(0.,0.); u=unit(q1); v=unit(q1+q2); E=mul(u,L1)
    def capsule(name,group,a,b,rad,z,half):
        parts.append(Part(name,group,a,b,rad,z,half))
    def disk(name,group,c,rad,z,half): capsule(name,group,c,c,rad,z,half)
    # Axial stack and motor azimuths are hypotheses, not released dimensions.
    # Full disks cover both the +3 mm flange proxy and the +thickness wrap
    # envelope; half-width is belt half-width + 4 mm. Same-drive contact excluded.
    for i,large,bl,az,z in [(1,m.belts.j1_large_teeth,m.belts.j1_length,-150,-140),
                             (2,m.belts.j2_large_teeth,m.belts.j2_length,-30,-65)]:
        C=solve_center_distance(bl,m.belts.primary_small_teeth,large,m.belts.pitch)*1000
        direction=unit(az); M=mul(direction,C)
        R=r(large); rs=r(m.belts.primary_small_teeth); g=f'primary{i}'
        disk(g+'_output',g,O,R+radial_allowance,z,primary_half+4)
        disk(g+'_input',g,M,rs+radial_allowance,z,primary_half+4)
        # motor body (108.3 x 28 mm); shaft and actual cartridge omitted.
        disk(f'motor{i}',f'motor{i}',M,108.3/2,z-34.5,14)
        # Exact external tangent direction; belt radial thickness inflated
        # symmetrically about pitch-line for conservative screening.
        for sign in (-1,1):
            d=(R-rs)/C; n=add(mul(direction,d),mul(normal(direction),sign*math.sqrt(1-d*d)))
            capsule(g+f'_span{sign}',g,mul(n,R),add(M,mul(n,rs)),thickness,z,primary_half)
    R=r(m.belts.remote_teeth)
    disk('remote_shoulder_flange','remote_end',O,R+radial_allowance,0,remote_half+4)
    disk('remote_elbow_flange','remote_end',E,R+radial_allowance,0,remote_half+4)
    for sign in (-1,1):
        off=mul(normal(u),sign*R)
        capsule(f'remote_span{sign}','remote_span',off,add(E,off),thickness,0,remote_half)
    # Trim near joints to leave room for hub; actual end blocks/webs omitted.
    for name,origin,d,L,offset,rad,z,start,end in [
        ('upper',O,u,L1,m.geometry.upper_spar_center_offset*1000,m.geometry.upper_spar_radius*1000,0,48,48),('fore',E,v,L2,15,9,forearm_z,48,12)]:
        for sign in (-1,1):
            off=mul(normal(d),sign*offset)
            capsule(name+str(sign),name,add(add(origin,mul(d,start)),off),
                    add(add(origin,mul(d,L-end)),off),rad,z,rad)
    return parts

# Only enumerated interfaces are screened; shared axis/drive contacts are
# deliberate exclusions. No claim about omitted structures or internal drive fit.
PAIRS={frozenset(x) for x in [('primary1','primary2'),('primary1','motor2'),
 ('primary2','motor1'),('motor1','motor2'),('upper','fore'),('upper','remote_end'),
 ('upper','remote_span'),('fore','remote_end'),('fore','remote_span'),
 ('upper','primary1'),('upper','primary2'),('fore','primary1'),('fore','primary2'),
 ('upper','motor1'),('upper','motor2'),('fore','motor1'),('fore','motor2')]}


def screen(m,forearm_z,step=5):
    validate_scope(m)
    threshold=m.geometry.link_belt_separation_min*1000
    worst={}; counts={'poses':0,'overlap_poses':0,'below_3mm_poses':0}; by_q2={}
    # q1 not specified by released spec: explicitly provisional screening range.
    for q2 in range(int(m.joint.q2_min_deg),int(m.joint.q2_max_deg)+1,step):
        row_min=float('inf')
        for q1 in range(-120,121,step):
            parts=assembly(m,q1,q2,forearm_z); minimum=float('inf')
            for a,b in itertools.combinations(parts,2):
                if frozenset((a.group,b.group)) not in PAIRS: continue
                g=clearance(a,b); minimum=min(minimum,g)
                key=' / '.join(sorted((a.name,b.name)))
                candidate=(round(g,4),q1,q2)
                if key not in worst or candidate<worst[key]: worst[key]=candidate
            counts['poses']+=1; counts['overlap_poses']+=minimum<0
            counts['below_3mm_poses']+=minimum<threshold
            row_min=min(row_min,minimum)
        by_q2[str(q2)]=round(row_min,4)
    return {'forearm_axial_offset_mm':forearm_z,'q1_provisional_deg':[-120,120],
            'q2_deg':[m.joint.q2_min_deg,m.joint.q2_max_deg],'step_deg':step,
            **counts,'threshold_mm':threshold,
            'min_gap_mm':min(v[0] for v in worst.values()),
            'pair_minima':[{'pair':k,'gap_mm':v[0],'q1_deg':v[1],'q2_deg':v[2]} for k,v in sorted(worst.items())],
            'worst_pairs':[{'pair':k,'gap_mm':v[0],'q1_deg':v[1],'q2_deg':v[2]} for k,v in sorted(worst.items(),key=lambda kv:(kv[1][0],kv[0]))[:12]],
            'min_gap_by_q2_mm':by_q2,'status':'SCREEN_ONLY_OPEN'}


def scad(parts):
    colors={'upper':'DimGray','fore':'SlateGray','remote_end':'Orange','remote_span':'Gold',
            'primary1':'SteelBlue','primary2':'RoyalBlue','motor1':'Silver','motor2':'Silver'}
    def fmt(v): return f'{0. if abs(v)<.5e-6 else v:.6f}'
    def cylinder(p,r,z,h): return f'translate([{fmt(p[0])},{fmt(p[1])},{fmt(z-h)}]) cylinder(r={fmt(r)},h={fmt(2*h)},$fn=64);'
    lines=['// ALBA envelope screen, mm; not manufacturing geometry.']
    for p in parts:
        lines.append(f'// {p.name}')
        lines.append(f'color("{colors[p.group]}") hull() {{ {cylinder(p.a,p.r,p.z,p.half)} {cylinder(p.b,p.r,p.z,p.half)} }}')
    return '\n'.join(lines)+'\n'


def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--q1',type=float,default=30);ap.add_argument('--q2',type=float,default=-75);ap.add_argument('--forearm-z',type=float,default=0);ap.add_argument('--scad',type=Path);ap.add_argument('--report',type=Path)
    args=ap.parse_args(); m=load_model(ROOT/'config/nominal.toml')
    if args.scad: args.scad.write_text(scad(assembly(m,args.q1,args.q2,args.forearm_z)),encoding='utf-8')
    if args.report:
        report={'scope':'sampled 3D envelope screening only; actual CAD gate OPEN',
                'omitted':['actual teeth and flanges','hub and bearing stacks','end blocks, webs and bond fillets','brakes and balancer','base structure, guards, cable routing and tool/payload','tolerances and belt vibration'],
                'variants':[screen(m,0),screen(m,35)]}
        args.report.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    if not (args.scad or args.report): ap.error('specify --scad and/or --report')

if __name__=='__main__': main()
