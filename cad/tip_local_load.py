"""Ideal planar fore-tip wrench and conditional joint section diagnostics.

The distal-only cut at x188 excludes proximal plugs/adhesive; a separate
whole-tip stock bookkeeping cut is not a physical section load. No actual
wrench, allowable, bond distribution, fastening or qualification.
"""
import argparse
import itertools
import json
import math
import sys
from pathlib import Path
from envelope import ROOT,load_model
sys.path.insert(0,str(ROOT/'optimization'))
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from coupled_support_lanes import unique_map
from evidence_mass_tip import tip_stock,SCENARIOS

CUT=.188
SPACING=.030
SCOPES=('distal_face','whole_stock_bookkeeping')
TIP_SCENARIOS={a:c for a,b,c in SCENARIOS if c is not None}

def moments(rows,payload,tool,scope):
    if scope not in SCOPES or any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in (payload,tool)):raise ValueError('invalid scope/mass')
    # Each row is about its own COM; all x/y in the fore frame.
    material=[r for r in rows if scope==SCOPES[1] or r['name'].startswith(('tip_bridge','tip_pad_'))]
    rr=material+[dict(mass_kg=payload+tool,x_m=.2,y_m=0.,I_com_kgm2=0.)]
    M=sum(r['mass_kg'] for r in rr);S=sum(r['mass_kg']*r['x_m'] for r in rr)
    Y=sum(r['mass_kg']*r['y_m'] for r in rr)
    J=sum(r['I_com_kgm2']+r['mass_kg']*(r['x_m']**2+r['y_m']**2) for r in rr)
    if abs(Y)>1e-12 or M<=0:raise ValueError('non-symmetric tip')
    return dict(scope=scope,material_names=[r['name'] for r in material],mass_kg=M,first_moment_kgm=S,
        lateral_first_moment_kgm=Y,origin_inertia_kgm2=J,cut_first_moment_kgm=S-CUT*M,
        cut_angular_acceleration_coefficient_kgm2=J-CUT*S)

def wrench(m,props,V,a):
    if len(V)!=2 or len(a)!=2 or any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in (*V,*a)):raise ValueError('invalid motion box')
    # Sum of rigid-body gravity and inertial forces. For symmetric y
    # first moment, net centrifugal moment about an on-axis cut is zero.
    M=props['mass_kg'];S=props['first_moment_kgm']
    h1=math.hypot(a[0],V[0]**2);h2=math.hypot(a[1],V[1]**2)
    gbase=9.81+m.arm.L1*h1
    F=M*gbase+abs(S)*h2
    Q=abs(props['cut_first_moment_kgm'])*gbase+abs(props['cut_angular_acceleration_coefficient_kgm2'])*a[1]
    return dict(force_triangle_N=F,cut_moment_triangle_Nm=Q,
        gravity_base_acceleration_triangle_m_s2=gbase,fore_acceleration_norm_triangle_rad_s2=h2,
        actual_signed_wrench=None)

def joint(w,tip):
    t,L,b=tip
    F=w['force_triangle_N'];Q=w['cut_moment_triangle_Nm']
    # Hypothetical equal direct-force sharing and axial couple; no
    # claim of load split, stress concentration, or contact strength.
    N=F/2+Q/SPACING;T=F/2
    A=math.pi*(7.8**2-b**2);I=math.pi*(7.8**4-b**4)/4
    A0=math.pi*7.8**2;I0=math.pi*7.8**4/4
    bond=2*math.pi*7.8*L
    return dict(conditional_plug_axial_force_N=N,conditional_plug_transverse_force_N=T,
        uniform_axial_bond_shear_MPa=N/bond,uniform_transverse_plug_shear_MPa=T/A,
        plug_axial_normal_MPa=N/A,plug_solid_root_axial_normal_MPa=N/A0,
        point_force_solid_root_bending_MPa=T*L*7.8/I0,
        point_force_hollow_start_bending_MPa=T*(L-5)*7.8/I,
        ideal_bond_area_mm2_per_plug=bond,minimum_plug_area_mm2=A,minimum_plug_I_mm4=I,
        actual_combined_stress=None,actual_bond_peel=None,actual_capacity=None)

def evaluate_box(m,rows,tip,p,V,a):
    out=[]
    for scope in SCOPES:
        props=moments(rows,p,m.arm.tool_mass,scope);w=wrench(m,props,V,a)
        out.append(dict(properties=props,wrench=w,conditional_joint=joint(w,tip)))
    return out

def report(m,parent):
    if parent['study_version']!='alba-evidence-mass-tip-v1' or m.arm.L2!=.2:raise ValueError('scope')
    cases=unique_map(parent['cases'],lambda x:(x['case_id'],x['design_id'],x['scenario']),72)
    keys={(a,b) for a,b,c in cases}
    if len(keys)!=12 or set(cases)!={(a,b,s[0]) for (a,b),s in itertools.product(keys,SCENARIOS)}:raise ValueError('parent identity')
    out=[]
    for (cid,design,label),p in sorted(cases.items()):
        if label not in TIP_SCENARIOS:continue
        tip=TIP_SCENARIOS[label];rows,geom=tip_stock(*tip,33.)
        _compare(geom,p['tip_geometry'],'tip geometry')
        by=unique_map(p['mass_ledger'],lambda x:(x['owner'],x['name']),len(p['mass_ledger']))
        for r in rows:_compare(r,by[r['owner'],r['name']],'tip stock')
        normal=[]
        for payload,T in ((3.,.5),(5.,.65)):
            v=1.875*math.pi/3/T;a=10/math.sqrt(3)*math.pi/3/T**2
            normal.append(dict(payload_kg=payload,duration_s=T,speed_box_rad_s=[v,v],acceleration_box_rad_s2=[a,a],
                scopes=evaluate_box(m,rows,tip,payload,[v,v],[a,a])))
        stops=[]
        for s in p['stops']:
            b=s['bounds'];V=b['absolute_speed_box_rad_s'];a=b['absolute_acceleration_box_rad_s2']
            stops.append(dict(payload_kg=s['payload_kg'],setting_kg=s['setting_kg'],pose=s['pose'],ray=s['ray'],
                speed_box_rad_s=V,acceleration_box_rad_s2=a,scopes=evaluate_box(m,rows,tip,s['payload_kg'],V,a)))
        unique_map(stops,lambda x:(x['payload_kg'],x['setting_kg'],tuple(x['pose']),tuple(x['ray'])),192)
        extrema={}
        for i,scope in enumerate(SCOPES):
            refs=[s['scopes'][i] for s in normal+stops]
            extrema[scope]=dict(max_force_N=max(r['wrench']['force_triangle_N'] for r in refs),
                max_cut_moment_Nm=max(r['wrench']['cut_moment_triangle_Nm'] for r in refs),
                max_conditional_axial_force_N=max(r['conditional_joint']['conditional_plug_axial_force_N'] for r in refs),
                max_uniform_bond_shear_MPa=max(r['conditional_joint']['uniform_axial_bond_shear_MPa'] for r in refs),
                max_axial_normal_MPa=max(r['conditional_joint']['plug_axial_normal_MPa'] for r in refs),
                max_point_force_hollow_bending_MPa=max(r['conditional_joint']['point_force_hollow_start_bending_MPa'] for r in refs))
        out.append(dict(case_id=cid,design_id=design,scenario=label,tip_geometry=geom,
            normal=normal,stops=stops,extrema=extrema,actual_qualified=False))
    return dict(study_version='alba-tip-local-load-v1',parent_sha256=digest(parent),
        cut_x_mm=188.,couple_spacing_mm=30.,scopes=list(SCOPES),case_count=len(out),
        normal_condition_count=sum(len(x['normal']) for x in out),stop_condition_count=sum(len(x['stops']) for x in out),
        scope_evaluation_count=2*sum(len(x['normal'])+len(x['stops']) for x in out),
        cases=out,actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Planar rigid tool/payload at x200 and dimensioned tip stock, no external wrench, offset tool COM, out-of-plane load, contact, impact, compliance or unknown hardware. Distal face cut includes plate/pads and point tool/payload only; plugs and adhesive upstream excluded.',
            'Whole stock bookkeeping includes upstream plugs/adhesive about x188 as a separate hypothetical load allocation, not a physical cut or necessarily conservative relative to distal face due to signed first moments.',
            'Equal direct force share plus axial couple and illustrative point force bending are hypotheses. No bond peel/distributed stress, actual load split, fastening, allowable or fatigue. No physical release.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    r=report(load_model(ROOT/'config/nominal.toml'),read_json(a.evidence_dir/'cad_evidence_mass_tip.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
