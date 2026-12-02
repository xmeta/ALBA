"""Shoulder root attachment envelope and annular preform material trade.

No coaxial drive release, real stock availability, assembly or manufacturing approval.
"""
import argparse
import itertools
import json
import math
from pathlib import Path
from stock_elastic_handoff import blank
from envelope import ROOT,load_model,point_seg
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from integrated_elbow import rectangle,model_from_rows
from domestic_axial_trade import stack_parts

VERSION='alba-shoulder-preform-trade-v1'
RHO=2810.
ADHESIVE=1200.
KERF_MM=2.
LOTS=(1,10)
BRIDGE_LANES=(22.,25.,28.)
BORES=(0.,6.)
BRIDGE_WIDTHS=(44.,52.)

def preform(b,lot):
    """Ideal dimension-matched tube/ring blank, not an available SKU.
    1 mm radial allowance on inner/outer surfaces, 2 mm total end allowance.
    One batch per identical station, explicit kerf between pieces only.
    """
    if type(lot) is not int or lot not in LOTS:raise ValueError('unsupported lot')
    D=b['solid_blank_OD_mm'];L=b['solid_blank_length_mm'];ID=b['finished_envelope_ID_mm'];OD=b['finished_envelope_OD_mm'];H=b['finished_envelope_length_mm'];rho=b['density_hypothesis_kg_m3']
    if not all(type(x) in (int,float) and math.isfinite(x) for x in (D,L,ID,OD,H,rho)) or not (0<=ID<OD and H>0 and rho>0 and D==OD+2 and L==H+2):raise ValueError('invalid preform geometry')
    _compare(b['nominal_annular_volume_mm3'],math.pi*(OD**2-ID**2)*H/4,'preform net')
    di=max(0.,ID-2.)
    length=lot*L+(lot-1)*KERF_MM
    area=math.pi*(D**2-di**2)/4
    solid=math.pi*D**2/4*length;gross=area*length
    net=lot*b['nominal_annular_volume_mm3'];rho=b['density_hypothesis_kg_m3']
    return dict(name=b['name'],owner=b['owner'],lot=lot,preform_OD_mm=D,preform_ID_mm=di,
        piece_blank_length_mm=L,batch_length_mm=length,kerf_mm=KERF_MM,
        net_volume_mm3=net,solid_route_gross_volume_mm3=solid,preform_gross_volume_mm3=gross,
        preform_arithmetic_removed_mm3=gross-net,solid_route_gross_mass_kg=solid*rho*1e-9,
        preform_gross_mass_kg=gross*rho*1e-9,ideal_material_saving_kg=(solid-gross)*rho*1e-9,
        actual_stock_sku=None,actual_availability=None,actual_price_JPY=None)

def root_attachment(z,width,bore,chord=17.,trim=51.,post_start=43.):
    if any(type(v) not in (int,float) for v in (z,width,bore)) or z not in BRIDGE_LANES or width not in BRIDGE_WIDTHS or bore not in BORES:raise ValueError('unsupported root geometry')
    if type(chord) not in (int,float) or type(trim) not in (int,float) or chord not in (16.,16.5,17.) or trim not in (51.,52.,53.):raise ValueError('unsupported root chord/trim')
    if type(post_start) not in (int,float) or post_start not in (43.,43.5,44.) or trim-post_start<8.:raise ValueError('unsupported post start/ligament')
    # Full flat bridge, shoulder-axis center pad represented as stock (no
    # bore or fasteners booked). J1 terminal coupling is not specified.
    # Tubes start x51, y +/-17, z0, OD20/ID18. Posts end at x51 and
    # cover the tube face; plugs enter existing tube bores.
    rows=[rectangle('shoulder_bridge','upper',-15.,post_start,-width/2,width/2,z,z+6.)]
    for sign in (-1,1):
        y=sign*chord
        rows.append(rectangle('shoulder_post_'+str(sign),'upper',post_start,trim,y-9.,y+9.,-9.,z+6.))
        def add(name,ri,ro,x0,x1,rho):
            L=x1-x0;mass=math.pi*(ro**2-ri**2)*L*rho*1e-9
            rows.append(dict(name=name+str(sign),owner='upper',x_interval_mm=[x0,x1],axis_yz_mm=[y,0.],ri_mm=ri,ro_mm=ro,density_kg_m3=rho,
                mass_kg=mass,x_m=(x0+x1)/2000,y_m=y/1000,I_com_kgm2=mass*(L**2/12+(ro**2+ri**2)/4)/1e6))
        if bore:
            add('shoulder_plug_root',0.,8.8,trim,trim+5.,RHO)
            add('shoulder_plug_hollow',bore,8.8,trim+5.,trim+40.,RHO)
        else:add('shoulder_plug_solid',0.,8.8,trim,trim+40.,RHO)
        add('shoulder_adhesive',8.8,9.,trim,trim+40.,ADHESIVE)
    return rows

def radial_interval(box):
    x0,x1,y0,y1,_,_=box
    nearest=lambda a,b:0. if a<=0<=b else min(abs(a),abs(b))
    return math.hypot(nearest(x0,x1),nearest(y0,y1)),max(math.hypot(x,y) for x,y in itertools.product((x0,x1),(y0,y1)))

def attachment_checks(m,rows,j1,parts=None):
    if parts is None:parts=stack_parts(m,0.,0.,j1,22.,-3.,-3.,31.)
    out=[]
    for row in rows:
        if 'box_mm' not in row:continue
        box=row['box_mm'];r0,r1=radial_interval(box);z0,z1=box[4:]
        for p in parts:
            # Capsule radius interval about shoulder O is invariant for
            # fixed and common-rigid parts. For fore use reverse triangle
            # over all relative angles and conservative outer bound.
            if p.group=='fore':
                E=m.arm.L1*1000
                far=max(math.hypot(p.a[0]-E,p.a[1]),math.hypot(p.b[0]-E,p.b[1]))+p.r
                low=max(0.,E-far);high=E+far
                # Nominal finite relative range, x in [48,188], y=+/-15.
                # For |q2|<=150 deg the minimum x cos(q2)-y sin(q2)
                # is at an endpoint (opposite vector angle is outside).
                if (m.joint.q2_min_deg,m.joint.q2_max_deg)==(-150.,150.) and E==240. and {p.a[0]-E,p.b[0]-E}=={48.,188.} and abs(p.a[1])==15. and p.a[1]==p.b[1] and p.r==9.:
                    low=max(low,math.sqrt(E**2+188**2+15**2+2*E*(-math.sqrt(3)/2*188-7.5))-9.)
            else:
                low=max(0.,point_seg((0.,0.),p.a,p.b)-p.r);high=max(math.hypot(*p.a),math.hypot(*p.b))+p.r
            radial=max(0.,low-r1,r0-high);axial=max(0.,p.z-p.half-z1,z0-p.z-p.half)
            # Common-rotation remote span and root post may have
            # tighter lateral separation; retain conservative interval.
            lower=math.hypot(radial,axial)
            if p.group in ('upper','remote_span'):
                # Co-rotation about O: distance between planar enclosing AABBs
                # of the rectangle and capsule is a lower bound.
                x0,x1,y0,y1=box[:4];px0=min(p.a[0],p.b[0])-p.r;px1=max(p.a[0],p.b[0])+p.r;py0=min(p.a[1],p.b[1])-p.r;py1=max(p.a[1],p.b[1])+p.r
                dx=max(0.,x0-px1,px0-x1);dy=max(0.,y0-py1,py0-y1)
                lower=max(lower,math.sqrt(dx*dx+dy*dy+axial*axial))
            relation='TUBE_JOIN_OPEN' if row['name'] in ('shoulder_post_-1','shoulder_post_1') and p.name=='upper'+row['name'].split('_')[-1] else 'SEPARATION_REQUIRED'
            out.append(dict(pair=[row['name'],p.name],lower_mm=lower,relation=relation,
                actual_clearance=None))
    return out

def report(m,stock,light,cross,axial):
    by={(x['architecture'],x['case_id'],x['variant']):x for x in stock['cases']}
    src={('paired',x['parent_case_id'],x['variant']):x for x in light['cases'] if x['variant'] in ('control','pockets_shaft')}
    src.update({('cross',x['case_id'],'cross'):x for x in cross['cases']})
    if len(by)!=28 or len(stock['cases'])!=28 or set(by)!=set(src):raise ValueError('population mismatch')
    preforms=[]
    for key,c in sorted(by.items()):
        p=src[key];stations=p['annular_stations'] if key[0]=='cross' else p['geometry']['active_annular_stations']
        expected={(a['owner'],a['name']):a for a in stations if a['density'] is not None}
        if len(expected)!=len(c['annular_stock']) or len({(b['owner'],b['name']) for b in c['annular_stock']})!=len(expected):raise ValueError('stock identity')
        for b in c['annular_stock']:
            a=expected[b['owner'],b['name']];q=blank(a)
            _compare(q,{k:b[k] for k in q},'stock geometry')
        _compare(c['total_allocated_mass_kg'],p['total_allocated_mass_kg'],'stock mass')
        for lot in LOTS:
            pieces=[preform(b,lot) for b in c['annular_stock']]
            preforms.append(dict(architecture=key[0],case_id=key[1],variant=key[2],lot=lot,parts=pieces,
                solid_route_gross_mass_kg=sum(x['solid_route_gross_mass_kg'] for x in pieces),
                preform_gross_mass_kg=sum(x['preform_gross_mass_kg'] for x in pieces),
                ideal_material_saving_kg=sum(x['ideal_material_saving_kg'] for x in pieces),
                actual_total_material_cost_JPY=None))
    # Separate the shoulder attachment from still-unallocated coaxial
    # J1/J2 shafts, bearings, retention and housing. Existing 45 g root
    # block/insert is replaced; retain 50 g carrier/bearing allowance.
    # Recompute candidate-local mass properties only; not revised dynamics.
    gs=[g for g in axial['cases'] if g['candidate_id'] in ('G-J1-530','G-J1-545') and g['remote_end_full_width_mm']==44 and g['shoulder_proxy_center_z_mm']==g['elbow_proxy_center_z_mm']==-3 and g['adjusted']['fore_z_mm']==31]
    if len(gs)!=2:raise ValueError('shoulder focus geometry')
    # Eight paired light variants plus six distinct cross geometries x two
    # J1 IDs remain in full stock study; shoulder sensitivity applied to all.
    attachments=[]
    for z,width,bore in itertools.product(BRIDGE_LANES,BRIDGE_WIDTHS,BORES):
        new=root_attachment(z,width,bore)
        mass=sum(x['mass_kg'] for x in new)
        checks=[dict(candidate_id=g['candidate_id'],checks=attachment_checks(m,new,g['j1_center_mm'])) for g in gs]
        for a in checks:
            sep=[x for x in a['checks'] if x['relation']=='SEPARATION_REQUIRED']
            a['unresolved_separation_pairs']=[x['pair'] for x in sep if x['lower_mm']<3.]
            a['minimum_separation_lower_mm']=min(x['lower_mm'] for x in sep)
            a['unresolved_after_1mm_debit']=[x['pair'] for x in sep if x['lower_mm']<4.]
        cases=[]
        for key,p in sorted(src.items()):
            ledger=p['mass_ledger'] if key[0]=='cross' else p['geometry']['revised_mass_ledger']
            old=[x for x in ledger if x['owner']=='upper' and x['name']=='root block/insert']
            if len(old)!=1 or old[0]['mass_kg']!=.045:raise ValueError('root allocation mismatch')
            updated=[x for x in ledger if x not in old]+new
            _,u,f=model_from_rows(m,updated)
            _compare(list(f),p['fore_mass_com_I'],'unchanged fore')
            cases.append(dict(architecture=key[0],case_id=key[1],variant=key[2],upper_mass_com_I=list(u),fore_mass_com_I=list(f),
                revised_allocation_kg=u[0]+f[0],gap_to_target_kg=u[0]+f[0]-m.arm.moving_arm_mass_target,
                retained_carrier_bearings_allocation_kg=.05,actual_revised_mass_kg=None,actual_dynamics=None))
        attachments.append(dict(bridge_bottom_z_mm=z,bridge_width_mm=width,plug_bore_radius_mm=bore,attachment_rows=new,
            attachment_mass_kg=mass,delta_from_45g_root_allocation_kg=mass-.045,
            proxy_checks=checks,case_sensitivities=cases,
            unresolved_drive_interfaces=['J1 inner shaft/terminal coupling','J2 independent outer rotor and drive pulley','base bearing/retention/housing','bridge fastening and load transfer'],
            actual_qualified=False))
    return dict(study_version=VERSION,stock_parent_sha256=digest(stock),preform_case_count=len(preforms),
        attachment_geometry_count=len(attachments),attachment_mass_case_count=sum(len(x['case_sensitivities']) for x in attachments),
        preform_cases=preforms,attachment_cases=attachments,actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Preform dimensions are ideal custom blanks, not purchased tube sizes; separate per-station batch, no cross-station nesting or machining cost. Actual material specification and availability unknown.',
        'Shoulder attachment is dimensioned stock only, fixed tube start and nominal tube-face contact. Retain the 50g carrier/bearings allocation; J1/J2 coaxial coupling, holes, preload, fasteners, load path and complete clearance unresolved.',
        'Radial/axial interval lower bounds for boxes versus represented proxy capsules only, not collision witnesses; tube joins open, plugs inside tube bores not a bond qualification. No upper/elbow attachment or guard/housing complete clearance.',
        'Mass moment sensitivity only; no revised force, dynamics, structural stiffness or actual mass claim. No selection, fabrication or motion.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_stock_elastic_handoff.json'),load('cad_lightweight_subset.json'),load('cad_cross_roller_handoff.json'),load('cad_domestic_axial_trade.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
