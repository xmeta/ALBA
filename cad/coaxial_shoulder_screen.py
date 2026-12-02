"""Independent fixed-base coaxial shoulder support stock hypothesis.

Two independent rotors, not actual fit/retention, capacity or fabrication CAD.
"""
import argparse
import itertools
import json
import math
from pathlib import Path
from shoulder_root_lightweight import geometry
from envelope import ROOT,load_model,point_seg
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from domestic_axial_trade import stack_parts

VERSION='alba-coaxial-shoulder-screen-v1'
J1_CENTRES=((-115.,-104.),(-116.,-102.))
J2_CENTRES=(-90.,-36.75)
MATERIALS={'steel':(7850.,200000.,77000.),'aluminium':(2810.,70000.,26000.)}

def ann(name,owner,ri,ro,z0,z1,rho):
    if not all(type(v) in (int,float) and math.isfinite(v) for v in (ri,ro,z0,z1)) or not 0<=ri<ro or not z0<z1 or (rho is not None and (type(rho) not in (int,float) or not math.isfinite(rho) or rho<=0)):raise ValueError('annulus geometry')
    kg=None if rho is None else math.pi*(ro**2-ri**2)*(z1-z0)*rho*1e-9
    return dict(name=name,owner=owner,ri=ri,ro=ro,z0=z0,z1=z1,density=rho,mass_kg=kg,
        polar_mass_inertia_kgm2=None if kg is None else kg*(ri**2+ro**2)/2e6)

def catalogue(e):
    if e['schema']!='alba-shoulder-bearing-leads-v1' or e['observed_date']!='2026-12-02':raise ValueError('schema/date')
    by={x['sku']:x for x in e['bearings']}
    expected={'61903-2RS1':(17,30,7,2550,.017),'61905-2RS1':(25,42,9,4300,.043),'61906-2RS1':(30,47,9,4550,.047)}
    if len(e['bearings'])!=3 or set(by)!=set(expected):raise ValueError('bearing population')
    for sku,x in by.items():
        item={'61903-2RS1':'1440865','61905-2RS1':'1440868','61906-2RS1':'1440869'}[sku]
        rating='https://jp.rs-online.com/web/p/ball-bearings/'+item
        mass=rating if sku=='61903-2RS1' else 'https://www.emarketplace.in.skf.com/deep-groove-ball-bearing/'+sku.lower()
        if x['rating_url']!=rating or x['mass_url']!=mass:raise ValueError('bearing source')
        if tuple(x[k] for k in ('d','D','B','C0_N','mass_kg'))!=expected[sku] or any(type(x[k]) not in (float,int) for k in ('d','D','B','C0_N','mass_kg')):raise ValueError('catalogue reference')
    return by

def stock(inner,outer,centres,material,shaft_bore_radius=6.,shaft_lower=-156.5):
    rho,E,G=MATERIALS[material]
    # J1 solid or hollow shaft? Here one ID12 steel shaft, terminal
    # face at z25. Independent sleeve ends at z19, bore ID20.
    rows=[ann('J1_shaft','J1',shaft_bore_radius,8.5,shaft_lower,25.,7850.),
          ann('J2_sleeve','J2',10.,outer['d']/2,-96.5,19.,rho)]
    for rotor,cat,zs in (('J1',inner,centres),('J2',outer,J2_CENTRES)):
        for side,z in zip(('lower','upper'),zs):
            a,b=z-cat['B']/2,z+cat['B']/2
            rows.append(dict(ann(rotor+'_bearing_'+side,'bearing',cat['d']/2,cat['D']/2,a,b,None),
                catalogue_mass_kg=cat['mass_kg'],sku=cat['sku'],supported_rotor=rotor))
            rows.append(ann(rotor+'_seat_'+side,'base',cat['D']/2,cat['D']/2+3,a,b,2810.))
    pairs=[]
    for a,b in itertools.combinations(rows,2):
        dr=min(a['ro'],b['ro'])-max(a['ri'],b['ri']);dz=min(a['z1'],b['z1'])-max(a['z0'],b['z0'])
        gap=math.hypot(max(0.,-dr),max(0.,-dz))
        names={a['name'],b['name']}
        intended=any(names=={rotor+'_bearing_'+side,rotor+('_shaft' if rotor=='J1' else '_sleeve')} or names=={rotor+'_bearing_'+side,rotor+'_seat_'+side} for rotor,side in itertools.product(('J1','J2'),('lower','upper')))
        rel='FIT_OPEN' if intended else ('ROTATING_INTERNAL_CLEARANCE_OPEN' if names=={'J1_shaft','J2_sleeve'} else 'SEPARATION_REQUIRED')
        pairs.append(dict(pair=sorted(names),relation=rel,gap_mm=gap,positive_volume_overlap=dr>0 and dz>0,actual_fit=None))
    return rows,pairs

def proxy_checks(m,rows,centre,parts=None):
    # Primary pulley and remote pulley are coarse filled proxy disks.
    # Shaft/sleeve penetrations are explicitly unresolved bore hypotheses.
    if parts is None:parts=stack_parts(m,0.,0.,centre,22.,-3.,-3.,31.)
    out=[]
    for a,p in itertools.product(rows,parts):
        zlo,zhi=p.z-p.half,p.z+p.half
        E=m.arm.L1*1000
        if p.group=='fore':
            far=max(math.hypot(p.a[0]-E,p.a[1]),math.hypot(p.b[0]-E,p.b[1]))+p.r
            lo=max(0.,E-far);hi=E+far
        else:
            lo=max(0.,point_seg((0.,0.),p.a,p.b)-p.r);hi=max(math.hypot(*p.a),math.hypot(*p.b))+p.r
        gap=math.hypot(max(0.,lo-a['ro'],a['ri']-hi),max(0.,zlo-a['z1'],a['z0']-zhi))
        intended=(a['name']=='J1_shaft' and p.name in ('primary1_output','primary2_output','remote_shoulder_flange')) or (a['name']=='J2_sleeve' and p.name in ('primary2_output','remote_shoulder_flange'))
        out.append(dict(pair=[a['name'],p.name],relation='PULLEY_BORE_OR_COUPLING_OPEN' if intended else 'SEPARATION_REQUIRED',lower_mm=gap,actual_clearance=None))
    return out

def shaft_demand(a,supports,forces,Q,cat,E,G):
    """Simply supported beam with independent transverse point-force bounds.
    Reaction and bending triangle sums; no bearing stiffness or actual load path.
    """
    z1,z2=supports;span=z2-z1;ro,ri=a['ro'],a['ri']
    if not all(type(v) in (int,float) and math.isfinite(v) for v in (z1,z2,ro,ri,a['z0'],a['z1'],Q,E,G,cat['C0_N'])) or not (a['z0']<=z1<z2<=a['z1'] and 0<=ri<ro and Q>=0 and min(E,G,cat['C0_N'])>0):raise ValueError('invalid shaft support or material')
    if not forces or any(not all(type(v) in (int,float) and math.isfinite(v) for v in (z,F)) or not (a['z0']<=z<=a['z1'] and F>=0) for z,F in forces):raise ValueError('invalid point loads')
    I=math.pi*(ro**4-ri**4)/4;J=2*I
    R1=sum(abs((z2-z)/span)*F for z,F in forces)
    R2=sum(abs((z-z1)/span)*F for z,F in forces)
    # Per-force signed reaction and section moment; sum magnitudes.
    # Piecewise linear convex envelope: maximum at breakpoint.
    def moment(z):
        return sum(F*abs((z2-x)/span*max(0.,z-z1)+(x-z1)/span*max(0.,z-z2)-max(0.,z-x)) for x,F in forces)
    cuts=sorted({a['z0'],a['z1'],z1,z2,*(x for x,_ in forces)})
    M=max(moment(z) for z in cuts)
    return dict(support_z_mm=list(supports),point_force_hypotheses=[list(x) for x in forces],
        radial_reaction_triangle_N=[R1,R2],minimum_C0_radial_reference_ratio=cat['C0_N']/max(R1,R2) if max(R1,R2)>0 else None,
        section_I_mm4=I,section_J_mm4=J,max_bending_moment_triangle_Nmm=M,
        unnotched_bending_MPa=M*ro/I,full_torque_torsion_MPa=1000*Q*ro/J,
        full_length_pure_torsion_rotation_rad=1000*Q*(a['z1']-a['z0'])/(G*J),
        assumed_E_MPa=E,assumed_G_MPa=G,actual_capacity=None,actual_shaft_deflection=None)

def report(m,root,axial,e):
    cat=catalogue(e)
    if root['study_version']!='alba-shoulder-root-lightweight-v2' or len(root['cases'])!=32 or len({(x['architecture'],x['case_id'],x['variant']) for x in root['cases']})!=32:raise ValueError('root report identity')
    selected=[x for x in root['cases'] if x['variant']=='combined']
    if len(selected)!=8 or len({(x['architecture'],x['case_id']) for x in selected})!=8:raise ValueError('root population')
    gs=[g for g in axial['cases'] if g['candidate_id'] in ('G-J1-530','G-J1-545') and g['remote_end_full_width_mm']==44 and g['shoulder_proxy_center_z_mm']==g['elbow_proxy_center_z_mm']==-3 and g['adjusted']['fore_z_mm']==31]
    if len(gs)!=2:raise ValueError('J1 geometry')
    out=[]
    for sku,centres,material in itertools.product(('61905-2RS1','61906-2RS1'),J1_CENTRES,MATERIALS):
        inner,outer=cat['61903-2RS1'],cat[sku]
        rows,pairs=stock(inner,outer,centres,material);a,b=rows[:2]
        checks=[dict(candidate_id=g['candidate_id'],pairs=proxy_checks(m,rows,g['j1_center_mm'])) for g in gs]
        for x in checks:x['unresolved_separation_pairs']=[p['pair'] for p in x['pairs'] if p['relation']=='SEPARATION_REQUIRED' and p['lower_mm']<4.]
        # J1 terminal face joins the existing combined bridge bottom at z25;
        # check every represented box, not assume shaft penetration approved.
        rr,_=geometry('combined');boxes=[]
        for x,y in itertools.product(rows,[x for x in rr if 'box_mm' in x]):
            x0,x1,y0,y1,z0,z1=y['box_mm'];near=lambda l,h:0. if l<=0<=h else min(abs(l),abs(h))
            lo=math.hypot(near(x0,x1),near(y0,y1));hi=max(math.hypot(i,j) for i,j in itertools.product((x0,x1),(y0,y1)))
            gap=math.hypot(max(0.,lo-x['ro'],x['ri']-hi),max(0.,z0-x['z1'],x['z0']-z1))
            boxes.append(dict(pair=[x['name'],y['name']],lower_mm=gap,relation='TERMINAL_JOIN_OPEN' if (x['name'],y['name'])==('J1_shaft','shoulder_bridge') else 'SEPARATION_REQUIRED'))
        demands=[]
        for c in selected:
            loads=c['normal_root_loads']+[x['root_load'] for x in c['stops']]
            F=max(x['planar_moving_mass_force_triangle_N'] for x in loads)
            Q1=max(x['gross_first_absolute_generalized_torque_triangle_Nm'] for x in loads)
            Q2=max(x['gross_second_absolute_generalized_torque_triangle_Nm'] for x in loads)
            # Primary proof reaction is independent exploratory force, not
            # operating preload. Remote mean 400 N -> 800 N reaction proxy.
            # Actual balancer and support-force routing are unknown.
            demand1=shaft_demand(a,centres,[(-140.,m.belts.primary_proof_reaction),(25.,F)],Q1,inner,200000.,77000.)
            demand2=shaft_demand(b,J2_CENTRES,[(-65.,m.belts.primary_proof_reaction),(0.,800.)],Q2,outer,*MATERIALS[material][1:])
            demands.append(dict(architecture=c['architecture'],case_id=c['case_id'],parent_variant=c['variant'],
                parent_allocated_mass_kg=c['total_allocated_mass_kg'],J1=demand1,J2=demand2,
                # Distinct arithmetic scopes: no double-booking J2 rotor
                # into moving links or replacing unknown base inertia.
                shaft_only_carrier_replacement_kg=c['total_allocated_mass_kg']-.05+a['mass_kg'],
                actual_revised_arm_mass_kg=None,actual_revised_dynamics=None))
        out.append(dict(design=dict(J1_bearing=inner['sku'],J2_bearing=sku,J1_support_z_mm=list(centres),J2_support_z_mm=list(J2_CENTRES),sleeve_material_hypothesis=material),
            annuli=rows,internal_pairs=pairs,proxy_screens=checks,attachment_box_screens=boxes,
            rotating_shaft_mass_kg=a['mass_kg']+b['mass_kg'],bearing_catalogue_mass_kg=2*(inner['mass_kg']+outer['mass_kg']),
            fixed_seat_stock_mass_kg=sum(x['mass_kg'] for x in rows if x['owner']=='base'),
            J1_shaft_inertia_kgm2=a['polar_mass_inertia_kgm2'],J2_sleeve_inertia_kgm2=b['polar_mass_inertia_kgm2'],
            demands=demands,actual_qualified=False))
    return dict(study_version=VERSION,root_parent_sha256=digest(root),bearing_leads_sha256=digest(e),
        J1_reference_below_one_count=sum(d['J1']['minimum_C0_radial_reference_ratio']<1 for c in out for d in c['demands']),
        case_count=len(out),demand_count=sum(len(x['demands']) for x in out),cases=out,
        actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Independent fixed-base supports: local seats only, no connecting base housing, axial retention, shoulder abutments, fit, fasteners or assembly sequence. Actual pulley bores unknown. Internal running gap is nominal only.',
        'Independent primary proof forces and gross moving-mass shoulder force/torques with hypothetical routing and remote reaction at pitch lane. Not actual operating or proof capacity; no balancer, brake, axial or out-of-plane force path. Reference C0 ratios are not safety factors.',
        'Full-length pure torsion assumes whole torque throughout; not actual stiffness. No combined stress, fatigue, shaft flex, material grade or bearing life.',
        'Mass scopes separate: stock shaft/sleeve, catalog bearings, fixed local seats; shaft-only carrier replacement arithmetic is incomplete, no actual mass or dynamics changed. No price or manufacturing release.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_shoulder_root_lightweight.json'),load('cad_domestic_axial_trade.json'),read_json(ROOT/'bom/shoulder_bearing_leads.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
