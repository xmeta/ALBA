"""Disjoint shoulder stock ownership and conditional inertia reconciliation.

Mass ownership and bearing splits are hypotheses, not a measured BOM.
"""
import argparse
import itertools
import json
import math
import sys
from dataclasses import replace
from pathlib import Path
from envelope import ROOT,load_model
sys.path.insert(0,str(ROOT/'optimization'))
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from integrated_elbow import model_from_rows
from integrated_link_allocations import STOCK,DESIGNS,PRIMARY,tasks
from coupled_support_lanes import unique_map
from mass_budget import ledger
from compact_nested_shoulder import evaluate
from coaxial_shoulder_screen import catalogue
from nested_shoulder import nested_catalogue

FRACTIONS=(0.,.5,1.)
MODES=('reserve_floor','additive_retained','additive_retired_carrier')
BEARINGS={'J1_lower_bearing':('J1','base'),'J1_nested_bearing':('J1','J2'),
          'J2_lower_bearing':('J2','base'),'J2_upper_bearing':('J2','base')}
SEATS={'J1_lower_seat','J2_lower_seat','J2_upper_seat'}

def inventory(stock,fraction):
    if type(fraction) not in (float,int) or fraction not in FRACTIONS:raise ValueError('unsupported bearing fraction')
    old=unique_map(stock['rows'],lambda x:x['name'],9)
    if set(old)!={'J1_shaft','J2_sleeve'}|set(BEARINGS)|SEATS:raise ValueError('stock identity')
    sections=unique_map(stock['material_sections'],lambda x:x['name'],2)
    if set(sections)!={'sleeve_long','sleeve_terminal'}:raise ValueError('section identity')
    out=[]
    def add(name,owner,mass,I,source):
        if owner not in ('base','J1','J2') or any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in (mass,I)):raise ValueError('invalid allocation')
        out.append(dict(name=name,owner=owner,mass_kg=mass,polar_inertia_reference_kgm2=I,source=source))
    for x in [old['J1_shaft'],*sections.values(),*[old[n] for n in sorted(SEATS)]]:
        _compare(x['mass_kg'],math.pi*(x['ro']**2-x['ri']**2)*(x['z1']-x['z0'])*x['density']*1e-9,'annular stock mass')
        _compare(x['polar_mass_inertia_kgm2'],x['mass_kg']*(x['ro']**2+x['ri']**2)/2e6,'annular stock inertia')
        add(x['name'],x['owner'],x['mass_kg'],x['polar_mass_inertia_kgm2'],'material annulus')
    for name,(inside,outside) in BEARINGS.items():
        x=old[name];mass=x['catalogue_mass_kg']
        for label,owner,share in (('inner',inside,fraction),('outer',outside,1-fraction)):
            kg=mass*share
            # Not measured ring inertia. Envelope-radius bound under the
            # hypothetical rigid ownership split, including unknown cage/balls.
            add(name+'_'+label,owner,kg,kg*x['ro']**2/1e6,'hypothetical bearing mass share at envelope radius')
    totals={o:dict(mass_kg=sum(x['mass_kg'] for x in out if x['owner']==o),
                   polar_inertia_reference_kgm2=sum(x['polar_inertia_reference_kgm2'] for x in out if x['owner']==o))
            for o in ('base','J1','J2')}
    _compare(sum(t['mass_kg'] for t in totals.values()),stock['summary']['represented_mass_kg'],'stock mass conservation')
    _compare(sum(x['mass_kg'] for x in out if x['source']=='material annulus' and x['owner']!='base'),stock['summary']['rotating_stock_kg'],'rotating material')
    return dict(inner_mass_fraction=fraction,rows=out,owner_totals=totals,
                represented_total_mass_kg=sum(t['mass_kg'] for t in totals.values()),
                actual_bearing_internal_ownership=None,actual_qualified=False)

def reconcile(m,case,inv,mode):
    if mode not in MODES:raise ValueError('unsupported reconciliation')
    rows=case['mass_ledger'];by=unique_map(rows,lambda x:(x['owner'],x['name']),len(rows))
    carrier=by['upper','upper shoulder carrier and bearings']
    old=ledger(m)
    canonical=next(x for x in old if (x['owner'],x['name'])==('upper','upper shoulder carrier and bearings'))
    # Preserve the canonical integer zero and strict evidence types.
    fields=('mass_kg','x_m','I_com_kgm2')
    _compare([canonical[k] for k in fields],[carrier[k] for k in fields],'legacy carrier')
    # Only a hypothetical retirement, not evidence that the legacy
    # carrier and bearings are physically replaced by these annuli.
    remove=mode=='additive_retired_carrier'
    newrows=[r for r in rows if not (remove and r is carrier)]
    alt,u,f=model_from_rows(m,newrows)
    nominal=[m.drive.extra_inertia1,m.drive.extra_inertia2]
    spin=lambda owner:sum(x['I_com_kgm2'] for x in old if x['owner']==owner)
    pulley=[spin('phi1_base')+m.drive.N1**2*spin('motor1'),
            spin('phi2_base')+m.drive.N2**2*spin('motor2')]
    stock=[inv['owner_totals'][a]['polar_inertia_reference_kgm2'] for a in ('J1','J2')]
    explicit=[a+b for a,b in zip(pulley,stock)]
    if mode=='reserve_floor':
        # Existing reserve could already cover all explicit nonmotor components.
        extra=[max(a,b) for a,b in zip(nominal,explicit)]
    else:
        # Opposite hypothesis: existing reserve covers legacy pulley allocations
        # but excludes the selected shoulder stock; do not add pulley again.
        extra=[max(a,b)+c for a,b,c in zip(nominal,pulley,stock)]
    alt=replace(alt,drive=replace(alt.drive,extra_inertia1=extra[0],extra_inertia2=extra[1]))
    return alt,dict(mode=mode,carrier_retired_kg=.05 if remove else 0.,
        retained_carrier_kg=0. if remove else .05,upper_mass_com_I=list(u),fore_mass_com_I=list(f),
        moving_link_allocation_kg=u[0]+f[0],stationary_stock_kg=inv['owner_totals']['base']['mass_kg'],
        coaxial_rotating_stock_kg=sum(inv['owner_totals'][o]['mass_kg'] for o in ('J1','J2')),
        nominal_extra_inertia_kgm2=nominal,pulley_reference_inertia_kgm2=pulley,
        shoulder_stock_reference_inertia_kgm2=stock,explicit_nonmotor_reference_inertia_kgm2=explicit,
        modeled_extra_inertia_kgm2=extra,
        motor_reflected_inertia_kgm2=[m.drive.N1**2*m.motor.rotor_inertia,m.drive.N2**2*m.motor.rotor_inertia],
        actual_total_installed_mass_kg=None,actual_mass_ownership_verified=False)

def report(m,integrated,coupled,e,leads):
    if integrated['study_version']!='alba-integrated-link-allocations-v1' or integrated['coupled_sha256']!=digest(coupled):raise ValueError('parent lineage')
    stocks=unique_map(coupled['stocks'],lambda x:tuple(x['stock_key']),72)
    stock=stocks[STOCK]
    invs=[inventory(stock,f) for f in FRACTIONS]
    inv=invs[1]
    cases=unique_map(integrated['cases'],lambda x:(x['architecture'],x['case_id'],x['design_id']),32)
    parents={(a,b) for a,b,d in cases}
    if len(parents)!=8 or set(cases)!={(a,b,d[0]) for (a,b),d in itertools.product(parents,DESIGNS)}:raise ValueError('case population')
    inner=catalogue(e)['61903-2RS1'];outer=nested_catalogue(leads)['61908-2RS1']
    out=[]
    for key,p in sorted(cases.items()):
        if p['design_id']=='control':continue
        for mode in MODES:
            alt,rec=reconcile(m,p,inv,mode)
            cycles,stops,normal=tasks(alt,p['chord_mm'],p['trim_mm'])
            if mode=='reserve_floor' and rec['modeled_extra_inertia_kgm2']==rec['nominal_extra_inertia_kgm2']:
                _compare(cycles,p['cycles'],'reserve control cycles')
                _compare(stops,p['stops'],'reserve control stops')
                _compare(normal,p['normal_root_loads'],'reserve control loads')
            loads=normal+[x['root_load'] for x in stops]
            F=max(x['planar_moving_mass_force_triangle_N'] for x in loads)
            Q1=max(x['gross_first_absolute_generalized_torque_triangle_Nm'] for x in loads)
            Q2=max(x['gross_second_absolute_generalized_torque_triangle_Nm'] for x in loads)
            a,b=stock['rows'][:2]
            demands=[dict(primary_reaction_reference_N=P,**evaluate(a,b,stock['material_sections'],-125.,-151.,inner,outer,P,F,Q1,Q2,(-94.,-36.75))) for P in PRIMARY]
            out.append(dict(architecture=key[0],case_id=key[1],design_id=key[2],reconciliation=rec,
                cycles=cycles,stops=stops,normal_root_loads=normal,shoulder_demands=demands,
                normal_peak_all=all(x['model_sampled_peak_guard_at_min_bus'] for x in cycles),
                matched_normal_rms_all=all(x['rated_torque_rms_reference_met'] for x in cycles if x['setting_kg']==x['payload_kg']),
                stop_model_all=all(x['bounds']['sufficient_model_inequalities_met'] for x in stops),actual_qualified=False))
    return dict(study_version='alba-shoulder-ownership-v1',integrated_sha256=digest(integrated),coupled_sha256=digest(coupled),
        stock_key=list(STOCK),bearing_fraction_sensitivities=invs,task_bearing_fraction=.5,case_count=len(out),
        normal_cycle_count=sum(len(x['cycles']) for x in out),stop_condition_count=sum(len(x['stops']) for x in out),
        shoulder_demand_count=sum(len(x['shoulder_demands']) for x in out),cases=out,
        actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Coaxial stock is centered on base axes: stationary seats and rotating shaft/sleeve tracked separately from translating link allocations; rotating stock inertia is applied only through absolute-angle extra inertia, not also in link COM inertia.',
            'Bearing mass split 0/50/100 percent sensitivity is arbitrary, includes cage/rolling elements in the split; envelope-radius polar reference is not identified actual bearing inertia. Task rerun uses only 50 percent split.',
            'Reserve-floor and additive alternatives are mutually exclusive accounting hypotheses; nominal motor rotor inertia remains reflected separately by the model. Carrier retirement is only a mass sensitivity, not established substitution.',
            'No complete BOM, actual installed mass, measured rotor ownership, full revised geometry, material, strength, tolerance, fatigue, thermal or operation approval.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_integrated_link_allocations.json'),load('cad_coupled_support_lanes.json'),
        read_json(ROOT/'bom/shoulder_bearing_leads.json'),read_json(ROOT/'bom/nested_bearing_leads.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
