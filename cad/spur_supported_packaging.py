"""Dimensioned spur shaft/support and retained-stock envelope placement study.

A bounded local packaging hypothesis, not a complete assembly or CAD union.
All dimensions mm, forces N, stresses MPa.
"""
import argparse
import itertools
import json
import math
import sys
from pathlib import Path
from envelope import ROOT
sys.path.insert(0,str(ROOT/'optimization'))
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from coupled_support_lanes import unique_map
from spur_elbow_reference import MOTORS,RATIOS,WIDTHS
from webbed_spur_reference import WEB_THICKNESSES

GEAR_Z=(-36.,-24.,-12.,0.,12.,24.,36.,48.)
SIDES=(-1,1)
GAPS=(22.,30.)
SUPPORT_OD=28.
SUPPORT_WIDTH=8.
SHAFT_D=12.
E=210000.
REMOVED={'rim','web','flange_negative','flange_positive'}
# Envelopes: vertical cylinders/annuli with a common global XY frame at
# elbow origin, or boxes in the fixed upper frame. Fore boxes are bounded
# by their swept outer radius for ALL relative angles, not sampled only.

def interval_gap(a,b):
    return max(a[0]-b[1],b[0]-a[1])

def annular(name,xy,ri,ro,z,owner):
    if len(xy)!=2 or not all(type(x) in (int,float) and math.isfinite(x) for x in (*xy,ri,ro,*z)) or not 0<=ri<ro or not z[0]<z[1]:
        raise ValueError('invalid envelope')
    return dict(name=name,xy=list(xy),ri_mm=ri,ro_mm=ro,z_mm=list(z),owner=owner)

def radial_gap(a,b):
    d=math.dist(a['xy'],b['xy'])
    # Exact planar separation distance for concentric or offset full annuli.
    return max(d-a['ro_mm']-b['ro_mm'],a['ri_mm']-d-b['ro_mm'],b['ri_mm']-d-a['ro_mm'])

def box_gap(a,box):
    x,y=a['xy'];x0,x1,y0,y1,_,_=box
    near=math.hypot(max(x0-x,0.,x-x1),max(y0-y,0.,y-y1))
    far=max(math.hypot(x-u,y-v) for u,v in itertools.product((x0,x1),(y0,y1)))
    return max(near-a['ro_mm'],a['ri_mm']-far)

def pair(a,b):
    axial=interval_gap(a['z_mm'],b['z_mm'])
    radial=radial_gap(a,b)
    return max(axial,radial)

def pair_box(a,b):
    return max(interval_gap(a['z_mm'],b[4:]),box_gap(a,b))

def inventory(parent):
    geo=parent['geometry'];rows=parent['mass_ledger']
    stations=[annular(s['name'],(0.,0.),s['ri'],s['ro'],(s['z0'],s['z1']),s['owner'])
              for s in geo['revised_elbow_annular_stations'] if s['name'] not in REMOVED]
    unique_map(stations,lambda x:x['name'],len(stations))
    fixed=[];swept=[]
    def add_box(name,owner,b):
        if len(b)!=6 or any(not math.isfinite(v) for v in b) or any(b[i]>=b[i+1] for i in (0,2,4)):raise ValueError('invalid box')
        if owner=='upper':
            fixed.append(dict(name=name,box_mm=[b[0]-240,b[1]-240,*b[2:]]))
        elif owner=='fore':
            # Bounding cylinder over all poses, including off-axis corners.
            R=max(math.hypot(x,y) for x,y in itertools.product(b[:2],b[2:4]))
            swept.append(annular(name,(0.,0.),0.,R,b[4:],'fore'))
        else:raise ValueError('box owner')
    for r in rows:
        if 'box_mm' in r and r['owner'] in ('upper','fore'):
            add_box(r['name'],r['owner'],r['box_mm'])
    c=parent['chord_mm'];t=parent['trim_mm'];z=parent['fore_z_mm']
    # Bounding boxes of the retained tubes and laminate web region.
    # Do not claim interference if outer envelope overlap only.
    for sign in (-1,1):
        y=sign*c
        add_box('upper_tube_'+str(sign),'upper',[t,240-t,y-10,y+10,-10,10])
        y=sign*15.
        add_box('fore_tube_'+str(sign),'fore',[48.,188.,y-9,y+9,z-9,z+9])
    # Conservative complete web envelope, not actual laminate shape.
    add_box('upper_web_region','upper',[t,240-t,-c,c,-10,10])
    add_box('fore_web_region','fore',[48.,188.,-15.,15.,z-9,z+9])
    return dict(annuli=stations,fixed_boxes=fixed,swept_fore_envelopes=swept)

def package(g,z,side,gap):
    if z not in GEAR_Z or type(side) is not int or side not in SIDES or gap not in GAPS:raise ValueError('placement domain')
    b=g['wheel']['face_width_mm'];x=-g['center_distance_mm']
    # Side is the direction from gear toward motor; support centers
    # measured from near gear face at +6 and +(gap-6) mm along side.
    face=z+side*b/2
    def interval(center,width):return [center-width/2,center+width/2]
    a=face+side*6.;h=face+side*(gap-6.)
    near=face+side*gap;motor_center=near+side*g['motor_axial_reference_mm']/2
    wheel=annular('wheel_tip_stock',(0.,0.),g['wheel']['bore_radius_mm'],g['wheel']['outer_radius_mm'],interval(z,b),'fore')
    pinion=annular('pinion_tip_stock',(x,0.),g['pinion']['bore_radius_mm'],g['pinion']['outer_radius_mm'],interval(z,b),'spin')
    motor=annular('motor_outer_envelope',(x,0.),0.,g['motor_outer_diameter_mm']/2,interval(motor_center,g['motor_axial_reference_mm']),'upper')
    supports=[annular('support_'+str(i),(x,0.),SHAFT_D/2,SUPPORT_OD/2,interval(v,SUPPORT_WIDTH),'upper') for i,v in enumerate((a,h))]
    shaft=annular('shaft_envelope',(x,0.),0.,SHAFT_D/2,sorted((z-side*b/2,near)),'spin')
    pieces=[wheel,pinion,motor,*supports,shaft]
    return dict(gear_center_z_mm=z,motor_side=side,motor_gap_mm=gap,pieces=pieces,near_support_center_z_mm=a,far_support_center_z_mm=h,
        support_span_mm=abs(h-a),gear_overhang_mm=abs(a-z),
        axial_span_mm=max(v['z_mm'][1] for v in pieces)-min(v['z_mm'][0] for v in pieces),
        actual_shaft_support_geometry=None,actual_mount=None)

def support_reference(p,force,torque):
    # Static overhung load at gear center, ideal pin supports. Ignore
    # motor-side forces, distributed gear face load, shaft inertia, fits.
    if any(type(v) not in (float,int) or not math.isfinite(v) or v<=0 for v in (force,torque)):raise ValueError('load reference')
    a=p['gear_overhang_mm'];L=p['support_span_mm'];d=SHAFT_D
    near=force*(1+a/L);far=-force*a/L
    I=math.pi*d**4/64
    bend=32*force*a/(math.pi*d**3)
    shear=16*1000*torque/(math.pi*d**3)
    return dict(transverse_force_N=force,transmitted_pinion_torque_Nm=torque,near_signed_reaction_N=near,far_signed_reaction_N=far,
        nominal_bending_MPa=bend,nominal_torsional_shear_MPa=shear,nominal_von_mises_MPa=math.hypot(bend,math.sqrt(3)*shear),
        ideal_overhung_deflection_mm=force*a*a*(a+L)/(3*E*I),
        actual_support_capacity=None,actual_shaft_capacity=None,actual_bearing_life=None)

def screen(inv,p):
    checks=[]
    for a in p['pieces']:
        for b in inv['annuli']+inv['swept_fore_envelopes']:
            checks.append(dict(pair=[a['name'],b['name']],reference='swept_outer_envelope' if b in inv['swept_fore_envelopes'] else 'annular_stock',gap_mm=pair(a,b)))
        for b in inv['fixed_boxes']:
            checks.append(dict(pair=[a['name'],b['name']],reference='fixed_box',gap_mm=pair_box(a,b['box_mm'])))
    # Explicit motor/wheel, shaft/wheel, and support/wheel checks.
    # Pinion/wheel tooth engagement and coaxial shaft interfaces are OPEN.
    w,pin,motor,near,far,shaft=p['pieces']
    for a,b in ((w,motor),(w,near),(w,far),(w,shaft),(pin,motor),(pin,near),(pin,far),(motor,near),(motor,far),(near,far)):
        checks.append(dict(pair=[a['name'],b['name']],reference='new_piece_envelopes',gap_mm=pair(a,b)))
    # Wheel bore matches extension/hub nominal OD. Contact area is only
    # axial overlap times circumference; retention, fasteners and fit OPEN.
    hub=next(b for b in inv['annuli'] if b['name']=='rotor_extension')
    if w['ri_mm']!=hub['ro_mm']:raise ValueError('hub radius identity')
    overlap=max(0.,min(w['z_mm'][1],hub['z_mm'][1])-max(w['z_mm'][0],hub['z_mm'][0]))
    # A zero signed separation is a possible contact, NOT a verified gap.
    negative=[c for c in checks if c['gap_mm']<-1e-9]
    touches=[c for c in checks if abs(c['gap_mm'])<=1e-9]
    return dict(pair_count=len(checks),negative_envelope_pair_count=len(negative),negative_envelope_pairs=negative,
        contact_reference_pairs=touches,minimum_signed_envelope_gap_mm=min(c['gap_mm'] for c in checks),
        rotor_extension_axial_overlap_mm=overlap,
        nominal_rotor_extension_contact_area_mm2=2*math.pi*w['ri_mm']*overlap,
        no_negative_represented_envelope_pairs=not negative,actual_full_clearance=None,actual_hub_retention=None)

def report(integrated,web,front):
    if web['study_version']!='alba-webbed-spur-reference-v1' or front['study_version']!='alba-four-architecture-front-v1' or web['integrated_sha256']!=digest(integrated) or front['web_sha256']!=digest(web):raise ValueError('lineage')
    parents=unique_map([x for x in integrated['cases'] if x['architecture']=='cross' and x['design_id']!='control'],lambda x:(x['case_id'],x['design_id']),12)
    cases=unique_map(web['cases'],lambda x:tuple(x['source_identity']),432)
    if set(cases)!={(*k,m,N,b,t) for k in parents for m,N,b in itertools.product(MOTORS,RATIOS,WIDTHS) for t in (*WEB_THICKNESSES,b)}:raise ValueError('population')
    fc=unique_map([x for x in front['candidates'] if x['architecture']=='spur'],lambda x:tuple(x['source_identity']),432)
    if set(fc)!=set(cases) or any(fc[k]['id']!=cases[k]['id'] for k in cases):raise ValueError('front identity')
    inventories={k:inventory(v) for k,v in parents.items()}
    out=[]
    for k in sorted({key[:-1] for key in cases}):
        b=k[-1];group=[cases[(*k,t)] for t in (*WEB_THICKNESSES,b)]
        g=group[-1]['geometry']
        for x in group:_compare(g,x['geometry'],'shared outer geometry')
        # Common conservative load across web thicknesses, with explicit
        # witness; actual gear mesh dynamics are still unknown.
        witness=max(group,key=lambda x:x['mesh_reference']['normal_force_N'])
        mesh=witness['mesh_reference'];force=mesh['normal_force_N'];torque=mesh['output_torque_triangle_Nm']/g['ratio']
        layouts=[]
        for z,side,gap in itertools.product(GEAR_Z,SIDES,GAPS):
            p=package(g,z,side,gap)
            layouts.append(dict(placement=p,screen=screen(inventories[k[:2]],p),support_reference=support_reference(p,force,torque),
                actual_qualified=False))
        out.append(dict(source_identity=list(k),candidate_ids=[x['id'] for x in group],load_witness_id=witness['id'],geometry=g,
            layouts=layouts,actual_complete_BOM=None,actual_support_mass_kg=None,actual_installed_mass_kg=None,actual_complete_cost_JPY=None))
    flat=[x for row in out for x in row['layouts']]
    return dict(study_version='alba-spur-supported-packaging-v1',integrated_sha256=digest(integrated),web_sha256=digest(web),front_sha256=digest(front),
        geometry_count=len(out),represented_candidate_count=len(cases),placement_count=len(flat),
        local_nonnegative_envelope_count=sum(x['screen']['no_negative_represented_envelope_pairs'] for x in flat),
        local_nonnegative_with_hub_overlap_count=sum(x['screen']['no_negative_represented_envelope_pairs'] and x['screen']['rotor_extension_axial_overlap_mm']>0 for x in flat),
        inventories=[dict(source_identity=list(k),**v) for k,v in sorted(inventories.items())],cases=out,
        actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',mass_reference_is_exclusion=False,
        limitations=['Local stock/outer-envelope hypothesis only. Fore boxes/tubes/web are swept outer cylinders across all angles, upper tube/web bounding boxes; pocket cutouts ignored. Negative envelope gap is not proven solid interference, nonnegative gap not full assembly clearance. No base, actual housing, cable routing, brake, encoder, fasteners, full tool, mount or tolerance check.',
            'Retain cross-roller annular stock except removed belt-output rim/web/flanges. Pinion-wheel engagement and coaxial shaft/gear/support interfaces OPEN. Support dimensions 12/28/8 mm are hypothetical, no bearing SKU, seat fit or mount. Shaft terminates at motor near face; rotor coupling not designed. Hub overlap area is not retention strength.',
            'Two ideal pin supports, single transverse gear force at center, transmitted pinion torque only; no actual combined rotor dynamics, shaft steps, fatigue, support stiffness or motor bearing loads. Support and shaft mass not added to existing mass ledger, no full-system reranking.',
            'All 432 spur candidates retained, placement sensitivity is not candidate qualification or cutoff. All physical gates OPEN.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load('cad_integrated_link_allocations.json'),load('cad_webbed_spur_reference.json'),load('cad_four_architecture_front.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
