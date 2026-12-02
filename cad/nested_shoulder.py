"""Coupled nested shoulder support hypothesis, not physical qualification."""
import argparse
import itertools
import json
import math
from pathlib import Path
from bracketed_shoulder import report as regenerate,PRIMARY
from coaxial_shoulder_screen import ann,catalogue,proxy_checks,shaft_demand,J2_CENTRES
from envelope import ROOT,load_model
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from shoulder_root_lightweight import geometry

VERSION='alba-nested-shoulder-v1'
LOWER=-164.
NESTED=(8.,12.)
BORES=(6.,7.)

def nested_catalogue(e):
    if e['schema']!='alba-nested-bearing-leads-v1' or e['observed_date']!='2026-12-02':raise ValueError('source identity')
    by={a['sku']:a for a in e['bearings']}
    expected={'61808-2RS1':(40,52,7,3650,3750,.03),'61908-2RS1':(40,62,12,10000,None,.11)}
    if len(e['bearings'])!=2 or set(by)!=set(expected):raise ValueError('source population')
    for k,a in by.items():
        if any(type(a[v]) not in (int,float) or not math.isfinite(a[v]) or a[v]<=0 for v in ('d','D','B','C0_N','mass_kg')):raise ValueError('source numeric type')
        listing='https://www.acorn-ind.co.uk/p/skf/single-row-deep-groove-ball-bearings/'+k.lower()+'-skf/'
        rating='https://www.skf.com/dk/products/rolling-bearings/ball-bearings/deep-groove-ball-bearings/productid-61808-2RS1?failover=true' if k=='61808-2RS1' else listing
        if a['listing_url']!=listing or a['rating_url']!=rating or a['alternate_manufacturer_mass_kg']!=(.031 if k=='61808-2RS1' else None):raise ValueError('source provenance')
        if tuple(a[x] for x in ('d','D','B','C0_N','alternate_C0_N','mass_kg'))!=expected[k]:raise ValueError('source dimensions')
    return by

def stock(inner,outer,z,ri,lower=LOWER,j2_supports=J2_CENTRES,sleeve_lower=-96.5):
    rows=[ann('J1_shaft','J1',ri,8.5,lower-3.5,25.,7850.),
          ann('J2_sleeve','J2',15.,20.,sleeve_lower,19.,2810.)]
    fits=set()
    def bearing(name,cat,c,shaft,seat=None):
        lo=c-cat['B']/2;hi=c+cat['B']/2
        a=ann(name,'bearing',cat['d']/2,cat['D']/2,lo,hi,None)
        rows.append(dict(a,sku=cat['sku'],catalogue_mass_kg=cat['mass_kg']))
        fits.add(frozenset((name,shaft)))
        if seat:
            rows.append(ann(seat,'base',cat['D']/2,cat['D']/2+3,lo,hi,2810.))
            fits.add(frozenset((name,seat)))
    bearing('J1_lower_bearing',inner,lower,'J1_shaft','J1_lower_seat')
    bearing('J1_nested_bearing',inner,z,'J1_shaft')
    fits.add(frozenset(('J1_nested_bearing','J2_sleeve')))
    for tag,c in zip(('lower','upper'),j2_supports):
        bearing('J2_'+tag+'_bearing',outer,c,'J2_sleeve','J2_'+tag+'_seat')
    by={a['name']:a for a in rows}
    for a,b in fits:
        x,y=by[a],by[b]
        # Both fit annuli must meet radially and overlap axially.
        if not (min(x['ro'],y['ro'])==max(x['ri'],y['ri']) and min(x['z1'],y['z1'])>max(x['z0'],y['z0'])):raise ValueError('invalid intended fit')
        if x['owner']=='bearing' and y['owner']!='bearing':x,y=y,x
        if not x['z0']<=y['z0']<y['z1']<=x['z1']:raise ValueError('bearing not contained')
    pairs=[]
    for a,b in itertools.combinations(rows,2):
        dr=min(a['ro'],b['ro'])-max(a['ri'],b['ri']);dz=min(a['z1'],b['z1'])-max(a['z0'],b['z0'])
        names=frozenset((a['name'],b['name']))
        relation='FIT_OPEN' if names in fits else 'SEPARATION_REQUIRED'
        if names==frozenset(('J1_shaft','J2_sleeve')):relation='INTERNAL_RUNNING_CLEARANCE_OPEN'
        pairs.append(dict(pair=sorted(names),relation=relation,gap_mm=math.hypot(max(0.,-dr),max(0.,-dz)),positive_volume_overlap=dr>0 and dz>0,actual_fit=None))
    return rows,pairs

def response(a,supports,x,at,E):
    """Signed deflection per unit signed transverse force; ideal pin supports."""
    lo,hi=supports
    if not all(type(v) in (int,float) and math.isfinite(v) for v in (lo,hi,x,at,E,a['z0'],a['z1'],a['ro'],a['ri'])) or not (a['z0']<=lo<hi<=a['z1'] and a['z0']<=x<=a['z1'] and a['z0']<=at<=a['z1'] and E>0 and 0<=a['ri']<a['ro']):raise ValueError('invalid response geometry')
    I=math.pi*(a['ro']**4-a['ri']**4)/4
    r1=(hi-x)/(hi-lo);r2=(x-lo)/(hi-lo)
    raw=lambda q:(r1*max(0.,q-lo)**3+r2*max(0.,q-hi)**3-max(0.,q-x)**3)/6
    return (raw(at)-raw(lo)-(raw(hi)-raw(lo))*(at-lo)/(hi-lo))/(E*I)

def coupled(a,b,z,primary,F,remote,inner,outer,Q1,Q2):
    if not all(type(v) in (int,float) and math.isfinite(v) and v>=0 for v in (primary,F,remote,Q1,Q2)):raise ValueError('invalid coupled force/torque')
    supports=(LOWER,z)
    # Independent scalar force magnitudes in any transverse directions.
    # Signed transfer coefficient at J1 upper bearing acts on J2 sleeve.
    # Preserve each original load's coefficient when combining displacements.
    inputs=[('J1_primary',-140.,primary,True),('moving_force',25.,F,True),
            ('J2_primary',-65.,primary,False),('remote',0.,remote,False)]
    coeff=lambda x:(x-LOWER)/(z-LOWER)
    transfer=sum(abs(coeff(x))*v for _,x,v,j1 in inputs if j1)
    h1=shaft_demand(a,supports,[(-140.,primary),(25.,F)],Q1,inner,200000.,77000.)
    h2=shaft_demand(b,J2_CENTRES,[(-65.,primary),(0.,remote),(z,transfer)],Q2,outer,70000.,26000.)
    def influence(x,j1,at,which):
        # At J1 upper support, displacement equals local sleeve displacement.
        # J1 displacement is fixed-support beam response plus affine support
        # settlement; nested bearing is ideal radial pin, not a third pin.
        y=z if j1 else x;f=coeff(x) if j1 else 1.
        settlement=f*response(b,J2_CENTRES,y,z,70000.)
        u=(response(a,supports,x,at,200000.) if j1 else 0.)+(at-LOWER)/(z-LOWER)*settlement
        if which=='J1':return u
        v=f*response(b,J2_CENTRES,y,at,70000.)
        return u-v if which=='relative' else v
    def point(at,which):
        return sum(abs(influence(x,j1,at,which))*v for _,x,v,j1 in inputs)
    # The nested bearing interval is filled, not a free running gap.
    # Sample only free shaft/sleeve overlap outside its envelope.
    sample=sorted({b['z0'],b['z1'],-90.,-65.,-36.75,0.,z-3.5,z+3.5})
    sample=[x for x in sample if b['z0']<=x<=b['z1'] and not z-3.5<x<z+3.5]
    relative=[dict(z_mm=x,relative_deflection_triangle_mm=point(x,'relative'),
        nominal_free_radial_gap_mm=b['ri']-a['ro'],
        illustrative_gap_less_model_deflection_mm=b['ri']-a['ro']-point(x,'relative')) for x in sample]
    return dict(J1=h1,J2=h2,nested_transfer_triangle_N=transfer,
        nested_support_settlement_triangle_mm=sum(abs((coeff(x) if j1 else 1.)*response(b,J2_CENTRES,z if j1 else x,z,70000.))*v for _,x,v,j1 in inputs),
        J1_primary_point_deflection_triangle_mm=point(-140.,'J1'),
        J1_terminal_point_deflection_triangle_mm=point(25.,'J1'),
        J2_remote_point_deflection_triangle_mm=point(0.,'J2'),
        free_overlap_point_samples=relative,
        nested_support_relative_displacement_mm=point(z,'relative'),
        actual_continuous_running_clearance_mm=None,actual_operating_limit_N=None)

def report(m,bracket,coax,root,axial,e,leads):
    _compare(regenerate(m,coax,root,axial,e),bracket,'bracket parent')
    inner=catalogue(e)['61903-2RS1'];cats=nested_catalogue(leads)
    focus=[c for c in root['cases'] if c['variant']=='combined']
    gs=[g for g in axial['cases'] if g['candidate_id'] in ('G-J1-530','G-J1-545') and g['remote_end_full_width_mm']==44 and g['shoulder_proxy_center_z_mm']==g['elbow_proxy_center_z_mm']==-3 and g['adjusted']['fore_z_mm']==31]
    if len(focus)!=8 or len(gs)!=2:raise ValueError('focus population')
    cases=[]
    for sku,z,ri in itertools.product(sorted(cats),NESTED,BORES):
        outer=cats[sku];rows,pairs=stock(inner,outer,z,ri);a,b=rows[:2]
        screens=[]
        for g in gs:
            checks=proxy_checks(m,rows,g['j1_center_mm'])
            # Nested bearing may lie in filled remote pulley proxy;
            # actual bore/seat assembly is unresolved, not cleared.
            for x in checks:
                if x['pair']==['J1_nested_bearing','remote_shoulder_flange']:x['relation']='NESTED_PULLEY_BORE_OPEN'
            screens.append(dict(candidate_id=g['candidate_id'],pairs=checks,
                unresolved_separation_pairs=[x['pair'] for x in checks if x['relation']=='SEPARATION_REQUIRED' and x['lower_mm']<4.]))
        boxes=[]
        rr,_=geometry('combined')
        for x,y in itertools.product(rows,[y for y in rr if 'box_mm' in y]):
            x0,x1,y0,y1,z0,z1=y['box_mm'];near=lambda l,h:0. if l<=0<=h else min(abs(l),abs(h))
            lo=math.hypot(near(x0,x1),near(y0,y1));hi=max(math.hypot(i,j) for i,j in itertools.product((x0,x1),(y0,y1)))
            gap=math.hypot(max(0.,lo-x['ro'],x['ri']-hi),max(0.,z0-x['z1'],x['z0']-z1))
            boxes.append(dict(pair=[x['name'],y['name']],lower_mm=gap,relation='TERMINAL_JOIN_OPEN' if (x['name'],y['name'])==('J1_shaft','shoulder_bridge') else 'SEPARATION_REQUIRED'))
        demands=[]
        for c in focus:
            loads=c['normal_root_loads']+[x['root_load'] for x in c['stops']]
            F=max(x['planar_moving_mass_force_triangle_N'] for x in loads)
            Q1=max(x['gross_first_absolute_generalized_torque_triangle_Nm'] for x in loads)
            Q2=max(x['gross_second_absolute_generalized_torque_triangle_Nm'] for x in loads)
            for P in PRIMARY:
                v=coupled(a,b,z,P,F,800.,inner,outer,Q1,Q2)
                demands.append(dict(architecture=c['architecture'],case_id=c['case_id'],primary_reaction_reference_N=P,**v))
        cases.append(dict(outer_bearing=sku,nested_support_z_mm=z,shaft_bore_radius_mm=ri,annuli=rows,internal_pairs=pairs,proxy_screens=screens,attachment_box_screens=boxes,
            J1_shaft_mass_kg=a['mass_kg'],J2_sleeve_mass_kg=b['mass_kg'],bearing_catalogue_mass_kg=2*(inner['mass_kg']+outer['mass_kg']),
            fixed_local_seat_mass_kg=sum(x['mass_kg'] for x in rows if x['owner']=='base'),J1_polar_inertia_kgm2=a['polar_mass_inertia_kgm2'],J2_polar_inertia_kgm2=b['polar_mass_inertia_kgm2'],
            demands=demands,actual_qualified=False))
    summary=[]
    for c in cases:
        v=[x for x in c['demands'] if x['primary_reaction_reference_N']==1500.]
        summary.append(dict(outer_bearing=c['outer_bearing'],nested_support_z_mm=c['nested_support_z_mm'],shaft_bore_radius_mm=c['shaft_bore_radius_mm'],
            min_J1_ratio=min(x['J1']['minimum_C0_radial_reference_ratio'] for x in v),min_J2_ratio=min(x['J2']['minimum_C0_radial_reference_ratio'] for x in v),
            max_terminal_deflection_mm=max(x['J1_terminal_point_deflection_triangle_mm'] for x in v),max_nested_settlement_mm=max(x['nested_support_settlement_triangle_mm'] for x in v)))
    return dict(study_version=VERSION,bracket_parent_sha256=digest(bracket),root_parent_sha256=digest(root),nested_leads_sha256=digest(leads),
        case_count=len(cases),demand_count=sum(len(x['demands']) for x in cases),cases=cases,summary=summary,
        actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['J1 lower fixed and upper nested radial pin in J2 sleeve, not an additional third ideal support. J2 receives the signed reaction; independent loads and ideal simple supports only. Both rotors can rotate independently, actual bearing fit, retention and assembly unknown.',
            'Coupled constant-section Euler-Bernoulli response includes ideal sleeve settlement, no bearing/housing compliance or axial/shear/combined stress. Free-overlap point samples do not certify continuous clearance or actual running fit.',
            'Same primary lanes and shaft length as bracket60; only unsupported terminal length reduced. Larger sleeve ID30/OD40 and bearing costs/mass may offset improvement. No revised dynamics or actual mass, commercial stock, machining or full BOM.',
            'Primary forces are hypothetical independent reference, not actual belt operating reaction. Remote 800N reference, actual balancer/brake/out-of-plane loading unknown. C0 ratios not actual safety factors.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_bracketed_shoulder.json'),load('cad_coaxial_shoulder_screen.json'),load('cad_shoulder_root_lightweight.json'),load('cad_domestic_axial_trade.json'),read_json(ROOT/'bom/shoulder_bearing_leads.json'),read_json(ROOT/'bom/nested_bearing_leads.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
