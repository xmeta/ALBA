"""Compact nested shoulder lanes and stepped-bore sleeve, conditional elastic screen."""
import argparse
import itertools
import json
import math
from dataclasses import replace
from pathlib import Path
from nested_shoulder import stock,coupled,nested_catalogue,report as regenerate
from coaxial_shoulder_screen import ann,catalogue,proxy_checks,shaft_demand,J2_CENTRES
from bracketed_shoulder import PRIMARY
from envelope import ROOT,load_model
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from domestic_axial_trade import stack_parts,bounds
from shoulder_root_lightweight import geometry

VERSION='alba-compact-nested-shoulder-v1'
LANES=(-140.,-125.,-115.)
BORES=(6.,7.)
SLEEVE_BORES=(15.,17.)
Z=12.
STEP=4.

def section_I(a):
    return math.pi*(a['ro']**4-a['ri']**4)/4

def unit_moment(q,x,lo,hi):
    return (hi-x)/(hi-lo)*max(0.,q-lo)+(x-lo)/(hi-lo)*max(0.,q-hi)-max(0.,q-x)

def compliance(sections,supports,x,at,E):
    """Signed virtual work with exact per-section quadratic Simpson integral."""
    lo,hi=supports
    if not sections or any(not all(type(a[k]) in (int,float) and math.isfinite(a[k]) for k in ('ri','ro','z0','z1')) or not (0<=a['ri']<a['ro'] and a['z0']<a['z1']) for a in sections):raise ValueError('invalid section')
    if not all(type(v) in (float,int) and math.isfinite(v) for v in (lo,hi,x,at,E)) or not (lo<hi and E>0 and sections[0]['z0']<=min(lo,x,at) and max(hi,x,at)<=sections[-1]['z1']):raise ValueError('beam domain')
    if any(a['z1']!=b['z0'] for a,b in zip(sections,sections[1:])):raise ValueError('noncontiguous section')
    value=0.
    for a in sections:
        start,end=a['z0'],a['z1']
        cuts=sorted({start,end,*(v for v in (lo,hi,x,at) if start<v<end)})
        f=lambda q:unit_moment(q,x,lo,hi)*unit_moment(q,at,lo,hi)
        value-=sum((v-u)*(f(u)+4*f((u+v)/2)+f(v))/6 for u,v in zip(cuts,cuts[1:]))/(E*section_I(a))
    return value

def bernstein_abs_upper(f,u,v):
    """Cubic Bernstein control hull bound in exact arithmetic."""
    if not all(type(x) in (int,float) and math.isfinite(x) for x in (u,v)) or not u<v:raise ValueError('invalid cubic interval')
    a,b,c,d=[f(u+(v-u)*j/3) for j in range(4)]
    if not all(math.isfinite(x) for x in (a,b,c,d)):raise ValueError('nonfinite cubic sample')
    return max(abs(a),abs(3*b-1.5*c-5*a/6+d/3),abs(3*c-1.5*b-5*d/6+a/3),abs(d))

def evaluate(a,b,sections,lane,lower,inner,outer,P,F,Q1,Q2,j2_supports=J2_CENTRES):
    if not all(type(x) in (int,float) and math.isfinite(x) and x>=0 for x in (P,F,Q1,Q2)):raise ValueError('invalid demand')
    support=(lower,Z)
    load=[(lane,P,True),(25.,F,True),(-65.,P,False),(0.,800.,False)]
    coeff=lambda x:(x-lower)/(Z-lower)
    T=sum(abs(coeff(x))*f for x,f,j in load if j)
    h1=shaft_demand(a,support,[(lane,P),(25.,F)],Q1,inner,200000.,77000.)
    h2=shaft_demand(b,j2_supports,[(-65.,P),(0.,800.),(Z,T)],Q2,outer,70000.,26000.)
    # Sleeve has variable section: replace uniform-section stiffness/stress
    # reference by local section results; reactions unchanged.
    forces=[(-65.,P),(0.,800.),(Z,T)]
    local=[]
    for x in sections:
        cuts=sorted({x['z0'],x['z1'],*(q for q in (*j2_supports,-65.,0.,Z) if x['z0']<q<x['z1'])})
        M=max(sum(abs(unit_moment(q,y,*j2_supports))*f for y,f in forces) for q in cuts)
        I=section_I(x)
        local.append(dict(name=x['name'],max_bending_MPa=M*x['ro']/I,full_torque_torsion_MPa=1000*Q2*x['ro']/(2*I),
            full_torque_twist_rad=1000*Q2*(x['z1']-x['z0'])/(26000*2*I)))
    def influence(x,j,at,kind):
        y=Z if j else x;f=coeff(x) if j else 1.
        settle=f*compliance(sections,j2_supports,y,Z,70000.)
        u=(compliance([a],support,x,at,200000.) if j else 0.)+(at-lower)/(Z-lower)*settle
        if kind=='J1':return u
        v=f*compliance(sections,j2_supports,y,at,70000.)
        return v if kind=='J2' else u-v
    def point(at,kind):
        return sum(abs(influence(x,j,at,kind))*f for x,f,j in load)
    intervals=[]
    # Break at every load/support/section boundary and nested bearing edge.
    # Piecewise cubic displacement in this ideal beam model. Bernstein hull
    # avoids root-finding/sign-switch issues; double precision not certified.
    for sec in sections:
        cuts=sorted({sec['z0'],sec['z1'],*(q for q in (lane,lower,*j2_supports,-65.,0.,Z,Z-3.5,Z+3.5,25.) if sec['z0']<q<sec['z1'])})
        for u,v in zip(cuts,cuts[1:]):
            if Z-3.5<(u+v)/2<Z+3.5:continue
            upper=sum(f*bernstein_abs_upper(lambda q:influence(x,j,q,'relative'),u,v) for x,f,j in load)
            gap=sec['ri']-a['ro']
            intervals.append(dict(z_interval_mm=[u,v],nominal_free_radial_gap_mm=gap,
                model_relative_displacement_hull_mm=upper,model_gap_less_hull_mm=gap-upper))
    return dict(J1=h1,J2_radial_reactions_N=h2['radial_reaction_triangle_N'],J2_reference_ratio=h2['minimum_C0_radial_reference_ratio'],
        J2_local_sections=local,J2_full_torque_twist_rad=sum(x['full_torque_twist_rad'] for x in local),
        nested_transfer_triangle_N=T,J1_primary_deflection_mm=point(lane,'J1'),J1_terminal_deflection_mm=point(25.,'J1'),
        J2_remote_deflection_mm=point(0.,'J2'),nested_settlement_mm=point(Z,'J2'),
        free_overlap_intervals=intervals,minimum_model_gap_less_hull_mm=min(x['model_gap_less_hull_mm'] for x in intervals),
        actual_clearance_mm=None,actual_operating_limit_N=None)

def report(m,parent,bracket,coax,root,axial,e,leads):
    _compare(regenerate(m,bracket,coax,root,axial,e,leads),parent,'nested parent')
    inner=catalogue(e)['61903-2RS1'];cats=nested_catalogue(leads)
    focus=[c for c in root['cases'] if c['variant']=='combined']
    gs=[g for g in axial['cases'] if g['candidate_id'] in ('G-J1-530','G-J1-545') and g['remote_end_full_width_mm']==44 and g['shoulder_proxy_center_z_mm']==g['elbow_proxy_center_z_mm']==-3 and g['adjusted']['fore_z_mm']==31]
    if len(focus)!=8 or len(gs)!=2:raise ValueError('focus population')
    cases=[]
    for sku,lane,ri,bore in itertools.product(sorted(cats),LANES,BORES,SLEEVE_BORES):
        outer=cats[sku];lower=lane-24.
        rows,pairs=stock(inner,outer,Z,ri,lower);a,b=rows[:2]
        sections=[ann('sleeve_long','J2',bore,20.,b['z0'],STEP,2810.),ann('sleeve_terminal','J2',15.,20.,STEP,b['z1'],2810.)]
        # Full ID30 envelope retained as conservative proxy for separation;
        # net material is partitioned into two disjoint axial sections.
        screens=[]
        for g in gs:
            parts=stack_parts(m,0.,0.,g['j1_center_mm'],22.,-3.,-3.,31.)
            parts=[replace(p,z=p.z+lane+140.) if p.group in ('primary1','motor1') else p for p in parts]
            drive=bounds(m,parts)
            checks=proxy_checks(m,rows,g['j1_center_mm'],parts)
            for x in checks:
                if x['pair']==['J1_nested_bearing','remote_shoulder_flange']:x['relation']='NESTED_PULLEY_BORE_OPEN'
            screens.append(dict(candidate_id=g['candidate_id'],drive_pair_bounds=drive,shaft_proxy_pairs=checks,
                drive_below_4mm=[x['pair'] for x in drive if x['lower_bound_mm']<4.],
                shaft_below_4mm=[x['pair'] for x in checks if x['relation']=='SEPARATION_REQUIRED' and x['lower_mm']<4.]))
        old=next(x for x in parent['cases'] if x['outer_bearing']==sku and x['nested_support_z_mm']==Z and x['shaft_bore_radius_mm']==ri)
        boxes=[]
        rr,_=geometry('combined')
        for x,y in itertools.product(rows,[b for b in rr if 'box_mm' in b]):
            x0,x1,y0,y1,z0,z1=y['box_mm'];near=lambda l,h:0. if l<=0<=h else min(abs(l),abs(h))
            lo=math.hypot(near(x0,x1),near(y0,y1));hi=max(math.hypot(i,j) for i,j in itertools.product((x0,x1),(y0,y1)))
            gap=math.hypot(max(0.,lo-x['ro'],x['ri']-hi),max(0.,z0-x['z1'],x['z0']-z1))
            boxes.append(dict(pair=[x['name'],y['name']],lower_mm=gap,relation='TERMINAL_JOIN_OPEN' if (x['name'],y['name'])==('J1_shaft','shoulder_bridge') else 'SEPARATION_REQUIRED'))
        if lane==-140.:_compare(boxes,old['attachment_box_screens'],'unchanged attachment boxes')
        oldd={(x['architecture'],x['case_id'],x['primary_reaction_reference_N']):x for x in old['demands']}
        if len(oldd)!=40 or len(old['demands'])!=40:raise ValueError('nested demand identities')
        demands=[]
        for c in focus:
            loads=c['normal_root_loads']+[x['root_load'] for x in c['stops']]
            F=max(x['planar_moving_mass_force_triangle_N'] for x in loads)
            Q1=max(x['gross_first_absolute_generalized_torque_triangle_Nm'] for x in loads)
            Q2=max(x['gross_second_absolute_generalized_torque_triangle_Nm'] for x in loads)
            for P in PRIMARY:
                v=evaluate(a,b,sections,lane,lower,inner,outer,P,F,Q1,Q2)
                if lane==-140. and bore==15.:
                    p=oldd[c['architecture'],c['case_id'],P]
                    for k,j in (('J1_primary_deflection_mm','J1_primary_point_deflection_triangle_mm'),('J1_terminal_deflection_mm','J1_terminal_point_deflection_triangle_mm'),('J2_remote_deflection_mm','J2_remote_point_deflection_triangle_mm'),('nested_settlement_mm','nested_support_settlement_triangle_mm'),('nested_transfer_triangle_N','nested_transfer_triangle_N')):
                        _compare(v[k],p[j],'unchanged nested control')
                    _compare(v['J1'],p['J1'],'J1 control')
                    _compare(v['J2_radial_reactions_N'],p['J2']['radial_reaction_triangle_N'],'J2 control')
                demands.append(dict(architecture=c['architecture'],case_id=c['case_id'],primary_reaction_reference_N=P,**v))
        mass=sum(x['mass_kg'] for x in sections)
        cases.append(dict(outer_bearing=sku,J1_primary_z_mm=lane,J1_support_z_mm=[lower,Z],shaft_bore_radius_mm=ri,sleeve_long_bore_radius_mm=bore,
            conservative_annular_envelopes=rows,internal_pairs=pairs,sleeve_material_sections=sections,proxy_screens=screens,attachment_box_screens=boxes,
            J1_shaft_mass_kg=a['mass_kg'],J2_sleeve_mass_kg=mass,J1_inertia_kgm2=a['polar_mass_inertia_kgm2'],
            J2_inertia_kgm2=sum(x['polar_mass_inertia_kgm2'] for x in sections),rotating_stock_mass_kg=a['mass_kg']+mass,
            bearing_catalogue_mass_kg=old['bearing_catalogue_mass_kg'],fixed_local_seat_mass_kg=old['fixed_local_seat_mass_kg'],
            shaft_length_mm=a['z1']-a['z0'],demands=demands,actual_qualified=False))
    return dict(study_version=VERSION,nested_parent_sha256=digest(parent),case_count=len(cases),demand_count=sum(len(x['demands']) for x in cases),cases=cases,
        actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['J1 motor and primary proxy stage shifted together; actual mounting, bore, retention, housing and assembly unknown. No belt pitch or center distance change. Retain all proxy failures.',
            'Step at z4, terminal ID30 preserved for nested bearing z12. Long bore ID30/34, OD40 unchanged. Conservative ID30 annular envelope used for clearance; exact two-section mass and variable EI/GJ for conditional beam only.',
            'Bernstein control hull bounds ideal relative centerline displacement in exact arithmetic; reported double-precision estimate not interval-certified, not actual running clearance. Bearing interval excluded; no ring alignment, shear, housing compliance, stress concentration, fit or fatigue qualification.',
            'Separate base rotating stock/bearing/fixed seat mass; actual moving mass, dynamics, material, procurement and full cost unknown. No release or actual operating limit.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_nested_shoulder.json'),load('cad_bracketed_shoulder.json'),load('cad_coaxial_shoulder_screen.json'),load('cad_shoulder_root_lightweight.json'),load('cad_domestic_axial_trade.json'),read_json(ROOT/'bom/shoulder_bearing_leads.json'),read_json(ROOT/'bom/nested_bearing_leads.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
