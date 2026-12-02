"""Bracket J1 primary pulley with fixed supports; compare against prior overhang.

All stock, demand and elastic results are conditional idealizations.
"""
import argparse
import itertools
import json
import math
from pathlib import Path
from coaxial_shoulder_screen import stock,catalogue,proxy_checks,shaft_demand,report as regenerate, J1_CENTRES
from envelope import ROOT,load_model
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from shoulder_root_lightweight import geometry

VERSION='alba-bracketed-shoulder-v1'
LAYOUTS=(
    ('legacy11',(-115.,-104.),-156.5),
    ('legacy14',(-116.,-102.),-156.5),
    ('bracket60',(-164.,-104.),-167.5),
    ('bracket66',(-168.,-102.),-171.5))
BORES=(6.,7.)
PRIMARY=(300.,600.,900.,1200.,1500.)
RATIOS=(1.,2.,3.)

def elastic_point(a,supports,forces,at,E):
    """Euler-Bernoulli signed unit response; sum independent load magnitudes.

    Zero displacement at the two ideal supports, free shaft ends.
    Evaluation at specified points only; no maximum along entire shaft claim.
    """
    lo,hi=supports
    if not all(type(v) in (int,float) and math.isfinite(v) for v in (lo,hi,at,E,a['ri'],a['ro'],a['z0'],a['z1'])) or not (a['z0']<=lo<hi<=a['z1'] and a['z0']<=at<=a['z1'] and 0<=a['ri']<a['ro'] and E>0):raise ValueError('invalid elastic geometry')
    if not forces or any(not all(type(v) in (int,float) and math.isfinite(v) for v in (x,F)) or not (a['z0']<=x<=a['z1'] and F>=0) for x,F in forces):raise ValueError('invalid elastic forces')
    I=math.pi*(a['ro']**4-a['ri']**4)/4;EI=E*I
    def per_load(x,F):
        r1=(hi-x)*F/(hi-lo);r2=(x-lo)*F/(hi-lo)
        def raw(z):
            return (r1*max(0.,z-lo)**3+r2*max(0.,z-hi)**3-F*max(0.,z-x)**3)/6
        slope=-(raw(hi)-raw(lo))/(hi-lo)
        return (raw(at)-raw(lo)+slope*(at-lo))/EI
    return sum(abs(per_load(x,F)) for x,F in forces)

def primary_budget(supports,F,C,k):
    """Upper primary reaction reference from two independent triangle inequalities."""
    lo,hi=supports;span=hi-lo
    if not all(type(v) in (int,float) and math.isfinite(v) for v in (lo,hi,F,C,k)) or not (span>0 and F>=0 and C>0 and k>0):raise ValueError('invalid primary budget')
    primary=[abs(hi+140)/span,abs(-140-lo)/span]
    moving=[abs(hi-25)/span,abs(25-lo)/span]
    limits=[]
    for a,b in zip(primary,moving):
        rest=C/k-b*F
        if rest<=0:return dict(nonempty=False,strict_upper_N=None,actual_limit_N=None)
        if a>0:limits.append(rest/a)
    return dict(nonempty=True,strict_upper_N=min(limits),actual_limit_N=None)

def report(m,parent,root,axial,e):
    _compare(regenerate(m,root,axial,e),parent,'coaxial parent')
    cat=catalogue(e);inner=cat['61903-2RS1'];outer=cat['61905-2RS1']
    selected=[c for c in root['cases'] if c['variant']=='combined']
    gs=[g for g in axial['cases'] if g['candidate_id'] in ('G-J1-530','G-J1-545') and g['remote_end_full_width_mm']==44 and g['shoulder_proxy_center_z_mm']==g['elbow_proxy_center_z_mm']==-3 and g['adjusted']['fore_z_mm']==31]
    if len(gs)!=2:raise ValueError('J1 geometry')
    cases=[]
    for (name,support,lower),bore in itertools.product(LAYOUTS,BORES):
        rows,pairs=stock(inner,outer,support,'aluminium',bore,lower)
        a,b=rows[:2]
        screens=[dict(candidate_id=g['candidate_id'],pairs=proxy_checks(m,rows,g['j1_center_mm'])) for g in gs]
        for screen in screens:
            screen['unresolved_separation_pairs']=[x['pair'] for x in screen['pairs'] if x['relation']=='SEPARATION_REQUIRED' and x['lower_mm']<4.]
        # All J1/J2 shaft-to-attachment box checks have unchanged upper
        # shaft end and radii; lower extension cannot reduce their gap
        # because every attachment box lies above the lower end.
        base=next(x for x in parent['cases'] if x['design']['J2_bearing']=='61905-2RS1' and x['design']['sleeve_material_hypothesis']=='aluminium' and x['design']['J1_support_z_mm']==list(J1_CENTRES[0]))
        boxes=[]
        rr,_=geometry('combined')
        for x,y in itertools.product(rows,[y for y in rr if 'box_mm' in y]):
            x0,x1,y0,y1,z0,z1=y['box_mm'];near=lambda l,h:0. if l<=0<=h else min(abs(l),abs(h))
            radial0=math.hypot(near(x0,x1),near(y0,y1));radial1=max(math.hypot(i,j) for i,j in itertools.product((x0,x1),(y0,y1)))
            gap=math.hypot(max(0.,radial0-x['ro'],x['ri']-radial1),max(0.,z0-x['z1'],x['z0']-z1))
            boxes.append(dict(pair=[x['name'],y['name']],lower_mm=gap,relation='TERMINAL_JOIN_OPEN' if (x['name'],y['name'])==('J1_shaft','shoulder_bridge') else 'SEPARATION_REQUIRED'))
        demands=[]
        for c in selected:
            loads=c['normal_root_loads']+[z['root_load'] for z in c['stops']]
            F=max(z['planar_moving_mass_force_triangle_N'] for z in loads);Q=max(z['gross_first_absolute_generalized_torque_triangle_Nm'] for z in loads)
            for primary in PRIMARY:
                forces=[(-140.,primary),(25.,F)]
                h=shaft_demand(a,support,forces,Q,inner,200000.,77000.)
                if name in ('legacy11','legacy14') and bore==6. and primary==1500.:
                    control=next(x for x in parent['cases'] if x['design']['J2_bearing']=='61905-2RS1' and x['design']['sleeve_material_hypothesis']=='aluminium' and x['design']['J1_support_z_mm']==list(support))
                    p=next(z for z in control['demands'] if (z['architecture'],z['case_id'])==(c['architecture'],c['case_id']))
                    _compare(h,p['J1'],'legacy control')
                demands.append(dict(architecture=c['architecture'],case_id=c['case_id'],primary_reaction_reference_N=primary,
                    moving_force_reference_N=F,gross_first_torque_reference_Nm=Q,J1=h,
                    primary_point_deflection_triangle_mm=elastic_point(a,support,forces,-140.,200000.),
                    terminal_point_deflection_triangle_mm=elastic_point(a,support,forces,25.,200000.),
                    ratio_reference_met={str(k):h['minimum_C0_radial_reference_ratio']>k for k in RATIOS},
                    primary_reference_intervals=[dict(ratio=k,**primary_budget(support,F,inner['C0_N'],k)) for k in RATIOS],
                    actual_deflection_mm=None,actual_operating_limit_N=None))
        cases.append(dict(layout=name,shaft_bore_radius_mm=bore,J1_support_z_mm=list(support),
            brackets_primary=support[0]<-140<support[1],annuli=rows,internal_pairs=pairs,proxy_screens=screens,attachment_box_screens=boxes,
            J1_shaft_mass_kg=a['mass_kg'],J1_shaft_inertia_kgm2=a['polar_mass_inertia_kgm2'],
            J2_sleeve_mass_kg=b['mass_kg'],J2_sleeve_inertia_kgm2=b['polar_mass_inertia_kgm2'],
            bearing_catalogue_mass_kg=2*(inner['mass_kg']+outer['mass_kg']),
            fixed_local_seat_mass_kg=sum(x['mass_kg'] for x in rows if x['owner']=='base'),
            delta_J1_shaft_mass_from_legacy_kg=a['mass_kg']-base['annuli'][0]['mass_kg'],
            demands=demands,actual_qualified=False))
    summary=[]
    for c in cases:
        group=[x for x in c['demands'] if x['primary_reaction_reference_N']==1500.]
        summary.append(dict(layout=c['layout'],shaft_bore_radius_mm=c['shaft_bore_radius_mm'],
            min_C0_reference_ratio=min(x['J1']['minimum_C0_radial_reference_ratio'] for x in group),
            max_terminal_point_deflection_triangle_mm=max(x['terminal_point_deflection_triangle_mm'] for x in group),
            max_unnotched_bending_MPa=max(x['J1']['unnotched_bending_MPa'] for x in group),
            max_full_length_torsion_rad=max(x['J1']['full_length_pure_torsion_rotation_rad'] for x in group),
            shaft_mass_kg=c['J1_shaft_mass_kg']))
    return dict(study_version=VERSION,coaxial_parent_sha256=digest(parent),case_count=len(cases),
        demand_count=sum(len(x['demands']) for x in cases),summary=summary,cases=cases,
        actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Same pulley lanes, sleeve and root hypotheses. Shaft extended below primary pulley to bracket load; fixed seats only, actual housing, shaft retention, bores, fits, assembly and motor access unresolved.',
        '1500 N proof reaction reference separated from lower hypothetical 300/600/900/1200 N values. Independent moving force triangle and gross first generalized torque routing; no actual belt preload or support wrench, axial force or safety factor.',
        'Euler-Bernoulli constant section and ideal supports, independent transverse forces, evaluated primary and terminal point displacements only; no actual deflection bound, bearing/seat compliance, shear, notch, fatigue or combined stress capacity.',
        'Bore 14 mm reduces shaft wall to 1.5 mm, not an approved material/fit. Shaft and sleeve rotate at base, separate from retained moving-link allocations; no revised dynamics or actual mass claim. Complete BOM/cost OPEN.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_coaxial_shoulder_screen.json'),load('cad_shoulder_root_lightweight.json'),load('cad_domestic_axial_trade.json'),read_json(ROOT/'bom/shoulder_bearing_leads.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
