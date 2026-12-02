"""Conditional coupled shoulder support and fore proxy lane sensitivity.

Parent moving loads frozen; no relocated moving mass, true clearance or release.
"""
import argparse
import itertools
import json
import math
from pathlib import Path
import sys
from envelope import ROOT,load_model,PAIRS
# Match the standalone CAD entrypoint convention; do not rely on transitive imports.
sys.path.insert(0,str(ROOT/'optimization'))
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from nested_shoulder import stock,nested_catalogue
from compact_nested_shoulder import evaluate,Z,STEP
from coaxial_shoulder_screen import ann,catalogue,proxy_checks
from domestic_axial_trade import bounds
from shoulder_relocation import relocated
from shoulder_support_relief import boxes,footprint,dominates
from bracketed_shoulder import PRIMARY

LANES=(-140.,-125.)
OFFSETS=(24.,26.,32.)
SUPPORTS=(('61808-2RS1',-90.),('61908-2RS1',-92.),('61908-2RS1',-94.))
BORES=(6.,7.)
SLEEVE_BORES=(15.,17.)
FORE=(31.,31.5,32.)
DEBITS=(0.,.02,.1,.5)
# Fixed comparison belt layout; not a global search.
LENGTH,AZ=545,-90.
METRICS=('represented_mass_kg','negative_J1_ratio','negative_J2_ratio',
         'max_primary_deflection_mm','max_terminal_deflection_mm',
         'max_J1_twist_rad','max_J2_twist_rad','max_fixed_proxy_area_mm2',
         'negative_external_gap_mm','negative_J1_local_gap_mm','negative_J2_local_gap_mm',
         'fore_z_mm')

def unique_map(rows,key,count):
    out={key(x):x for x in rows}
    if len(rows)!=count or len(out)!=count:raise ValueError('population identity')
    return out

def clearance_groups(drive,shaft,box,rows,parts):
    names={x['name'] for x in rows};pn={x.name for x in parts}
    if len(names)!=9 or len(pn)!=18:raise ValueError('proxy population')
    d=unique_map(drive,lambda x:x['pair'],85)
    s=unique_map(shaft,lambda x:tuple(x['pair']),162)
    b=unique_map(box,lambda x:tuple(x['pair']),27)
    if set(d)!={' / '.join(sorted((a.name,b.name))) for a,b in itertools.combinations(parts,2) if frozenset((a.group,b.group)) in PAIRS}:raise ValueError('drive coverage')
    if set(s)!=set(itertools.product(names,pn)):raise ValueError('shaft coverage')
    if {k[0] for k in b}!=names or len({k[1] for k in b})!=3:raise ValueError('box coverage')
    if set(b)!=set(itertools.product(names,{k[1] for k in b})):raise ValueError('box coverage')
    for k,x in s.items():
        a,p=k
        expected='SEPARATION_REQUIRED'
        if (a=='J1_shaft' and p in ('primary1_output','primary2_output','remote_shoulder_flange')) or (a=='J2_sleeve' and p in ('primary2_output','remote_shoulder_flange')):expected='PULLEY_BORE_OR_COUPLING_OPEN'
        if k==('J1_nested_bearing','remote_shoulder_flange'):expected='NESTED_PULLEY_BORE_OPEN'
        if x['relation']!=expected:raise ValueError('shaft relation')
    for k,x in b.items():
        if x['relation']!=('TERMINAL_JOIN_OPEN' if k==('J1_shaft','shoulder_bridge') else 'SEPARATION_REQUIRED'):raise ValueError('box relation')
    groups={'drive':[(k,v['lower_bound_mm']) for k,v in d.items()],
            'shaft':[(list(k),v['lower_mm']) for k,v in s.items() if v['relation']=='SEPARATION_REQUIRED'],
            'box':[(list(k),v['lower_mm']) for k,v in b.items() if v['relation']=='SEPARATION_REQUIRED']}
    result={}
    for g,items in groups.items():
        if not items or any(type(v) not in (float,int) or not math.isfinite(v) for _,v in items):raise ValueError('invalid gap')
        low=min(v for _,v in items)
        result[g]=dict(lower_mm=low,limiting_pairs=[k for k,v in items if math.isclose(v,low,rel_tol=0,abs_tol=1e-9)])
    return result, min(x['lower_mm'] for x in result.values()), min(s[(n,'primary1_output')]['lower_mm'] for n in ('J1_lower_bearing','J1_lower_seat')),min(s[(n,'primary2_output')]['lower_mm'] for n in ('J2_lower_bearing','J2_lower_seat'))

def report(m,parent,root,axial,e,leads):
    if parent['study_version']!='alba-shoulder-support-relief-v2':raise ValueError('parent version')
    old=unique_map(parent['stock_cases'],lambda x:tuple(x['stock_key']),16)
    old_layout=unique_map(parent['layouts'],lambda x:(tuple(x['stock_key']),x['belt_length_mm'],x['motor_azimuth_deg']),128)
    focus=[p for p in root['cases'] if p['variant']=='combined']
    unique_map(focus,lambda p:(p['architecture'],p['case_id']),8)
    gs=[g for g in axial['cases'] if g['candidate_id'] in ('G-J1-530','G-J1-545') and g['remote_end_full_width_mm']==44 and g['shoulder_proxy_center_z_mm']==g['elbow_proxy_center_z_mm']==-3 and g['adjusted']['fore_z_mm']==31]
    if set(unique_map(gs,lambda x:x['candidate_id'],2))!={'G-J1-530','G-J1-545'}:raise ValueError('J1 identity')
    inner=catalogue(e)['61903-2RS1'];cats=nested_catalogue(leads)
    cases=[];layouts=[]
    for lane,offset,(sku,z),ri,bore in itertools.product(LANES,OFFSETS,SUPPORTS,BORES,SLEEVE_BORES):
        k=[lane,offset,sku,z,ri,bore];lower=lane-offset
        outer=cats[sku];supports=(z,-36.75)
        start=-96.5 if z==-90. else z-outer['B']/2-1.
        rows,pairs=stock(inner,outer,Z,ri,lower,supports,start);a,b=rows[:2]
        sections=[ann('sleeve_long','J2',bore,20.,start,STEP,2810.),ann('sleeve_terminal','J2',15.,20.,STEP,19.,2810.)]
        box=boxes(rows)
        demands=[]
        for p in focus:
            loads=p['normal_root_loads']+[x['root_load'] for x in p['stops']]
            F=max(x['planar_moving_mass_force_triangle_N'] for x in loads)
            Q1=max(x['gross_first_absolute_generalized_torque_triangle_Nm'] for x in loads)
            Q2=max(x['gross_second_absolute_generalized_torque_triangle_Nm'] for x in loads)
            for P in PRIMARY:
                demands.append(dict(architecture=p['architecture'],case_id=p['case_id'],primary_reaction_reference_N=P,
                    **evaluate(a,b,sections,lane,lower,inner,outer,P,F,Q1,Q2,supports)))
        control=lane==-125. and offset==24.
        old_key=(sku,z,ri,bore)
        if control:
            prev=old[old_key]
            _compare(rows,prev['conservative_annular_envelopes'],'stock control')
            _compare(pairs,prev['internal_pairs'],'internal control')
            _compare(box,prev['attachment_box_screens'],'box control')
            _compare(demands,prev['demands'],'demand control')
        high=[d for d in demands if d['primary_reaction_reference_N']==1500.]
        rot=a['mass_kg']+sum(s['mass_kg'] for s in sections)
        bearing=2*(inner['mass_kg']+outer['mass_kg'])
        seat=sum(r['mass_kg'] for r in rows if r['owner']=='base')
        summary=dict(rotating_stock_kg=rot,bearing_kg=bearing,local_seats_kg=seat,
            represented_mass_kg=rot+bearing+seat,J1_polar_inertia_kgm2=a['polar_mass_inertia_kgm2'],
            J2_polar_inertia_kgm2=sum(s['polar_mass_inertia_kgm2'] for s in sections),
            min_J1_ratio=min(d['J1']['minimum_C0_radial_reference_ratio'] for d in high),
            min_J2_ratio=min(d['J2_reference_ratio'] for d in high),
            max_primary_deflection_mm=max(d['J1_primary_deflection_mm'] for d in high),
            max_terminal_deflection_mm=max(d['J1_terminal_deflection_mm'] for d in high),
            max_J1_twist_rad=max(d['J1']['full_length_pure_torsion_rotation_rad'] for d in high),
            max_J2_twist_rad=max(d['J2_full_torque_twist_rad'] for d in high),
            min_model_internal_gap_mm=min(d['minimum_model_gap_less_hull_mm'] for d in high))
        cases.append(dict(stock_key=k,rows=rows,internal_pairs=pairs,material_sections=sections,attachment_boxes=box,demands=demands,summary=summary,actual_qualified=False))
        for fore in FORE:
            screens=[]
            for g in gs:
                parts,geom=relocated(m,g['j1_center_mm'],lane,LENGTH,AZ,fore)
                drive=bounds(m,parts);shaft=proxy_checks(m,rows,g['j1_center_mm'],parts)
                for x in shaft:
                    if x['pair']==['J1_nested_bearing','remote_shoulder_flange']:x['relation']='NESTED_PULLEY_BORE_OPEN'
                groups,gap,j1,j2=clearance_groups(drive,shaft,box,rows,parts)
                met=gap>=4. and not any(x['positive_volume_overlap'] for x in pairs) and geom['small_teeth_in_mesh']>=m.belts.minimum_teeth_in_mesh and geom['pitch_circle_gap_mm']>=1000*m.geometry.primary_pitch_circle_clearance_min
                if control and fore==31.:
                    prev=next(x for x in old_layout[old_key,LENGTH,AZ]['screens'] if x['candidate_id']==g['candidate_id'])
                    _compare(drive,prev['drive_pair_bounds'],'drive control')
                    _compare(shaft,prev['shaft_proxy_pairs'],'shaft control')
                    _compare(gap,prev['minimum_external_proxy_clearance_mm'],'gap control')
                    _compare(met,prev['represented_screen_met'],'screen control')
                screens.append(dict(candidate_id=g['candidate_id'],geometry=geom,drive=drive,shaft=shaft,
                    clearance_groups=groups,minimum_external_gap_mm=gap,J1_local_gap_mm=j1,J2_local_gap_mm=j2,
                    footprint=footprint(parts,rows),represented_screen_met=met))
            gap=min(s['minimum_external_gap_mm'] for s in screens)
            j1=min(s['J1_local_gap_mm'] for s in screens);j2=min(s['J2_local_gap_mm'] for s in screens)
            met=all(s['represented_screen_met'] for s in screens)
            metrics=[summary['represented_mass_kg'],-summary['min_J1_ratio'],-summary['min_J2_ratio'],
                summary['max_primary_deflection_mm'],summary['max_terminal_deflection_mm'],
                summary['max_J1_twist_rad'],summary['max_J2_twist_rad'],
                max(s['footprint']['xy_bounding_area_mm2'] for s in screens),-gap,-j1,-j2,fore]
            layouts.append(dict(stock_key=k,fore_z_mm=fore,screens=screens,metrics=metrics,minimum_external_gap_mm=gap,
                J1_local_gap_mm=j1,J2_local_gap_mm=j2,represented_screen_met=met,
                debit_pass=[met and gap-d>=4. for d in DEBITS],actual_qualified=False))
    for i,debit in enumerate(DEBITS):
        eligible=[x for x in layouts if x['debit_pass'][i]]
        for x in layouts:
            x.setdefault('front_by_debit',[]).append(x['debit_pass'][i] and not any(dominates(y['metrics'],x['metrics']) for y in eligible))
    return dict(study_version='alba-coupled-support-lanes-v1',parent_sha256=digest(parent),root_sha256=digest(root),axial_sha256=digest(axial),
        stock_count=len(cases),demand_count=sum(len(x['demands']) for x in cases),layout_count=len(layouts),
        screen_count=sum(len(x['screens']) for x in layouts),metric_order=METRICS,debits_mm=DEBITS,
        debit_pass_counts=[sum(x['debit_pass'][i] for x in layouts) for i in range(len(DEBITS))],
        front_counts=[sum(x['front_by_debit'][i] for x in layouts) for i in range(len(DEBITS))],
        stocks=cases,layouts=layouts,actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Fixed 545mm/-90deg J2 comparison, three supported bearing hypotheses, not exhaustive. 61908 -90 excluded after prior 2.5mm proxy failure.',
            'Fore translation changes proxy placement only. Frozen parent loads; actual mass distribution, force lanes, attachment geometry, elbow load path and full dynamics must be recomputed before physical comparison.',
            'Ideal pin supports and stepped beam; stock inertia only, no actual inertia allocation, stiffness, fatigue, housing, retention, fit, material, actual tolerance stack or full BOM. Debits are hypothetical.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_shoulder_support_relief.json'),load('cad_shoulder_root_lightweight.json'),load('cad_domestic_axial_trade.json'),read_json(ROOT/'bom/shoulder_bearing_leads.json'),read_json(ROOT/'bom/nested_bearing_leads.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
