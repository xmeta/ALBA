"""Catalogue-length J2 relocation and additive rotor-inertia sensitivity.

Geometry-first screening of represented proxies only; not a release.
"""
import argparse
import itertools
import json
import math
from dataclasses import replace
from pathlib import Path
from compact_nested_shoulder import report as regenerate
from coaxial_shoulder_screen import proxy_checks
from domestic_axial_trade import stack_parts,bounds
from domestic_belt_screen import read_config
from envelope import ROOT,load_model,unit,mul,add,normal,length
from alba2_model import exact_center_distance,exact_open_belt_length,teeth_in_mesh
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from fore_motor_cycle import cycle,prepare
from integrated_elbow import MOVES
from uncertain_smooth_stop import bound,POSES,DIRECTIONS
from focus_equal_task import TASKS
from system_trade import distal_coefficients
from elbow_bearing_reactions import force_bound

VERSION='alba-shoulder-relocation-v1'
LENGTHS=(500,525,530,545,550)
AZIMUTHS=(-90.,-30.,30.,90.)
TARGET=4.

def relocated(m,centre,lane,L,az,fore_z=31.):
    if L not in LENGTHS or az not in AZIMUTHS or lane not in (-140.,-125.,-115.):raise ValueError('layout domain')
    parts=stack_parts(m,0.,0.,centre,22.,-3.,-3.,fore_z)
    parts=[replace(p,z=p.z+lane+140.) if p.group in ('primary1','motor1') else p for p in parts]
    old=next(p for p in parts if p.name=='motor2')
    s,n,p=m.belts.primary_small_teeth,m.belts.j2_large_teeth,m.belts.pitch
    C=length(old.a) if L==500 else 1000*exact_center_distance(L/1000,s,n,p)
    R=n*p*1000/(2*math.pi);r=s*p*1000/(2*math.pi)
    u=unit(az);M=mul(u,C)
    if C<=R+r:raise ValueError('pitch circle overlap')
    out=[]
    for x in parts:
        if x.name in ('primary2_input','motor2'):x=replace(x,a=M,b=M)
        elif x.name in ('primary2_span-1','primary2_span1'):
            sign=-1 if x.name.endswith('-1') else 1
            d=(R-r)/C;v=add(mul(u,d),mul(normal(u),sign*math.sqrt(1-d*d)))
            x=replace(x,a=mul(v,R),b=add(M,mul(v,r)))
        out.append(x)
    return out,dict(j2_center_mm=C,j2_motor_center_mm=list(M),
        exact_pitch_length_mm=1000*exact_open_belt_length(C/1000,s,n,p),
        pitch_circle_gap_mm=C-R-r,small_teeth_in_mesh=teeth_in_mesh(C/1000,s,n,p),
        legacy_approximate_center=L==500,actual_mounting_travel_mm=None)

def key(c):
    return (c['outer_bearing'],c['J1_primary_z_mm'],c['shaft_bore_radius_mm'],c['sleeve_long_bore_radius_mm'])

def dynamics(m,p,c,add_inertia):
    u=p['upper_mass_com_I'];f=p['fore_mass_com_I']
    J1=c['J1_inertia_kgm2'] if add_inertia else 0.;J2=c['J2_inertia_kgm2'] if add_inertia else 0.
    alt=replace(m,arm=replace(m.arm,m1=u[0],c1=u[1],I1=u[2],m2=f[0],c2=f[1],I2=f[2]),
        drive=replace(m.drive,extra_inertia1=m.drive.extra_inertia1+J1,extra_inertia2=m.drive.extra_inertia2+J2))
    cycles=[];stops=[]
    for payload,v,T in TASKS:
        bm=.5 if payload==3 else .65;dwell=1. if payload==3 else 2.35
        bv=1.875*math.pi/3/bm;ba=10/math.sqrt(3)*math.pi/3/bm**2
        B,H,G=distal_coefficients(alt,payload)
        Q=(B+alt.drive.extra_inertia2)*ba+H*math.hypot(ba,bv*bv)+G+1.
        F=force_bound(alt,payload,bv,ba)
        for name,delta in MOVES.items():
            pre=prepare(alt,payload,bm,delta)
            for setting,D in itertools.product((0.,3.,5.),(0.,.25,1.)):
                cycles.append(dict(payload_kg=payload,setting_kg=setting,move=name,drag_Nm=D,**cycle(alt,payload,bm,dwell,pre,setting,D)))
        for setting,pose,ray in itertools.product((0.,3.,5.),POSES,DIRECTIONS):
            b=bound(alt,payload,setting,1.,pose,[v*x for x in ray],T,Q,F)
            stops.append(dict(payload_kg=payload,setting_kg=setting,pose=list(pose),ray=list(ray),bounds=b))
    if not add_inertia:
        _compare(cycles,p['cycles'],'no-addition normal control')
        _compare(stops,[{k:x[k] for k in ('payload_kg','setting_kg','pose','ray','bounds')} for x in p['stops']],'no-addition stop control')
    return dict(architecture=p['architecture'],case_id=p['case_id'],stock_key=list(key(c)),
        additive_J1_kgm2=J1,additive_J2_kgm2=J2,retained_extra_inertia_kgm2=[m.drive.extra_inertia1,m.drive.extra_inertia2],
        resulting_extra_inertia_kgm2=[alt.drive.extra_inertia1,alt.drive.extra_inertia2],
        unchanged_moving_mass_kg=p['total_allocated_mass_kg'],cycles=cycles,stops=stops,
        peak_all=all(x['model_sampled_peak_guard_at_min_bus'] for x in cycles),
        matched_rms_all=all(x['rated_torque_rms_reference_met'] for x in cycles if x['payload_kg']==x['setting_kg']),
        stop_all=all(x['bounds']['sufficient_model_inequalities_met'] for x in stops),actual_dynamics=None)

def report(m,compact,nested,bracket,coax,root,axial,e,leads,cfg):
    _compare(regenerate(m,nested,bracket,coax,root,axial,e,leads),compact,'compact parent')
    if not set(LENGTHS)<=set(cfg['families']['G']['observed_lengths_mm']):raise ValueError('unobserved belt length')
    gs=[g for g in axial['cases'] if g['candidate_id'] in ('G-J1-530','G-J1-545') and g['remote_end_full_width_mm']==44 and g['shoulder_proxy_center_z_mm']==g['elbow_proxy_center_z_mm']==-3 and g['adjusted']['fore_z_mm']==31]
    if len(gs)!=2 or len({g['candidate_id'] for g in gs})!=2:raise ValueError('J1 population')
    cases=[];source={key(c):c for c in compact['cases']}
    if len(source)!=24 or len(compact['cases'])!=24:raise ValueError('stock population')
    # Identical represented geometry for bore variations; keep explicit stock identity.
    for k,c in sorted(source.items()):
        for L,az in itertools.product(LENGTHS,AZIMUTHS):
            screens=[]
            for g in gs:
                parts,geom=relocated(m,g['j1_center_mm'],k[1],L,az)
                drive=bounds(m,parts);checks=proxy_checks(m,c['conservative_annular_envelopes'],g['j1_center_mm'],parts)
                for x in checks:
                    if x['pair']==['J1_nested_bearing','remote_shoulder_flange']:x['relation']='NESTED_PULLEY_BORE_OPEN'
                df=[x for x in drive if x['lower_bound_mm']<TARGET];sf=[x for x in checks if x['relation']=='SEPARATION_REQUIRED' and x['lower_mm']<TARGET]
                bf=[x for x in c['attachment_box_screens'] if x['relation']=='SEPARATION_REQUIRED' and x['lower_mm']<TARGET]
                if L==500 and az==-30.:
                    old=next(x for x in c['proxy_screens'] if x['candidate_id']==g['candidate_id'])
                    _compare(drive,old['drive_pair_bounds'],'drive control');_compare(checks,old['shaft_proxy_pairs'],'shaft control')
                # Distinguish exact fixed proxy overlap and inconclusive bounds.
                fixed_overlap=[x['pair'] for x in df if x['method']=='fixed invariant' and x['lower_bound_mm']<0.]
                screens.append(dict(candidate_id=g['candidate_id'],geometry=geom,drive_pair_bounds=drive,shaft_proxy_pairs=checks,
                    attachment_box_screens=c['attachment_box_screens'],drive_below_target=[x['pair'] for x in df],
                    shaft_below_target=[x['pair'] for x in sf],attachment_below_target=[x['pair'] for x in bf],
                    fixed_proxy_overlap_pairs=fixed_overlap,
                    represented_screen_met=not (df or sf or bf) and geom['small_teeth_in_mesh']>=m.belts.minimum_teeth_in_mesh and geom['pitch_circle_gap_mm']>=1000*m.geometry.primary_pitch_circle_clearance_min))
            cases.append(dict(stock_key=list(k),j2_belt_length_reference_mm=L,j2_motor_azimuth_deg=az,screens=screens,
                both_J1_proxy_screens_met=all(x['represented_screen_met'] for x in screens),
                rotating_stock_mass_kg=c['rotating_stock_mass_kg'],actual_qualified=False))
    # A deterministic comparison selection, not a physical design selection.
    eligible=[x for x in cases if x['both_J1_proxy_screens_met']]
    baseline=source['61808-2RS1',-140.,6.,15.]
    selected=min(eligible,key=lambda x:(x['rotating_stock_mass_kg'],x['j2_belt_length_reference_mm'],abs(x['j2_motor_azimuth_deg']+30.),x['j2_motor_azimuth_deg'],x['stock_key'])) if eligible else None
    focus=[p for p in root['cases'] if p['variant']=='combined']
    if len(focus)!=8 or len({(x['architecture'],x['case_id']) for x in focus})!=8:raise ValueError('root population')
    dyn=[]
    for p in focus:
        dyn.append(dict(mode='unchanged_control',**dynamics(m,p,baseline,False)))
        dyn.append(dict(mode='baseline_additive',**dynamics(m,p,baseline,True)))
        if selected is not None:dyn.append(dict(mode='geometry_screened_min_mass_additive',**dynamics(m,p,source[tuple(selected['stock_key'])],True)))
    return dict(study_version=VERSION,compact_parent_sha256=digest(compact),catalogue_config_sha256=digest(cfg),
        layout_count=len(cases),geometry_screen_count=2*len(cases),both_screen_met_count=len(eligible),
        cases=cases,comparison_selection=selected,dynamics_cases=dyn,
        actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['J2 longer observed catalogue lengths are leads only; keep 30/75 teeth, pitch and motor body. 500 mm control uses previous approximate center, others exact tangent centers. Real tooth, SKU, mounting and torque capacity unknown.',
            'Geometry screening covers existing 85 drive pairs, conservative annular envelopes and attachment boxes only. Fixed overlap is proxy overlap; other failed lower bounds do not establish collision. All fits, housing, retention and assembly OPEN.',
            'Add shaft and sleeve polar inertias to existing output-coordinate extras without subtracting unknown allocations. This is deliberate additive sensitivity, possibly double-counting, not an actual inertia ledger. J2 lumped extra also enters conservative remote bound; actual local torque path unresolved. Moving-link mass unchanged; no new belt mass or pulley inertia assigned.',
            'The comparison selection minimizes represented rotating stock only among both proxy screens, not actual stiffness, cost, load or qualification. Dynamics use eight parents as sensitivities, not exact assembly pairings. No nominal change or operation.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_compact_nested_shoulder.json'),load('cad_nested_shoulder.json'),load('cad_bracketed_shoulder.json'),load('cad_coaxial_shoulder_screen.json'),load('cad_shoulder_root_lightweight.json'),load('cad_domestic_axial_trade.json'),read_json(ROOT/'bom/shoulder_bearing_leads.json'),read_json(ROOT/'bom/nested_bearing_leads.json'),read_config(ROOT/'config/domestic_belt_candidates.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
