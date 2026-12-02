"""Independent bridge pocket widths with explicit section retention budgets.

Geometric retention ratios are design sensitivities, not strength criteria.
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
from integrated_elbow import rectangle
from lightweight_subset import subtract
from distal_stock_lightening import pocket,section,MODE,TARGET
from integrated_link_allocations import STOCK,tasks,PRIMARY
from shoulder_ownership import reconcile,inventory
from coupled_support_lanes import unique_map
from compact_nested_shoulder import evaluate
from coaxial_shoulder_screen import catalogue
from nested_shoulder import nested_catalogue

WIDTHS=((0.,4.,8.,12.,16.),(0.,4.,8.,12.),(0.,4.,8.,12.,16.,20.))
FLOORS=(.6,.7,.8,.9)
PARTS=(('upper','shoulder_bridge'),('upper','upper_bridge'),('fore','fore_bridge'))

def transform(case,widths):
    if case['architecture']!='cross' or case['design_id']=='control' or len(widths)!=3 or any(type(w) not in (int,float) or w not in allowed for w,allowed in zip(widths,WIDTHS)):raise ValueError('scope')
    rows=case['mass_ledger'];by=unique_map(rows,lambda x:(x['owner'],x['name']),len(rows))
    stub=next(x for x in case['geometry']['revised_elbow_annular_stations'] if x['name']=='steel_stub')
    terminal=case['geometry']['terminal_new']
    rem=[];sections=[]
    for (owner,name),w,(x0,x1,centers) in zip(PARTS,widths,((12.,38.,(-12.,12.)),(200.,224.,(-11.,11.)),(26.,40.,(0.,)))):
        row=by[owner,name];gross=rectangle(name,owner,*row['box_mm'])
        for k in ('mass_kg','x_m','y_m','I_com_kgm2'):_compare(float(gross[k]),float(row[k]),'gross bridge '+name)
        if name=='shoulder_bridge':
            if x0<8.5+2 or x1>case['post_start_mm']-2:raise ValueError('root contact zone')
        elif name=='upper_bridge':
            if x0<240-case['trim_mm']+10 or x1>240-stub['ro']-2:raise ValueError('distal contact zone')
        elif x0<terminal['ro']+2 or x1>40.:raise ValueError('fore contact zone')
        holes=[(y-w/2,y+w/2) for y in centers] if w else []
        for lo,hi in holes:rem.append(pocket(row,[x0,x1,lo,hi]))
        s=section(row,holes);sections.append(s)
    revised=[]
    for row in rows:
        rr=[q for q in rem if (q['owner'],q['parent'])==(row['owner'],row['name'])]
        revised.append(subtract(row,rr) if rr else dict(row))
    savings=sum(x['mass_kg'] for x in rem)
    _compare(sum(x['mass_kg'] for x in rows)-savings,sum(x['mass_kg'] for x in revised),'material conservation')
    ratio=min(s[k] for s in sections for k in ('area_ratio','I_y_ratio','I_z_ratio'))
    return dict(case,mass_ledger=revised),dict(widths_mm=list(widths),removed_rows=rem,removed_mass_kg=savings,sections=sections,
        minimum_section_ratio=ratio,passes_floor=[ratio>=f for f in FLOORS],actual_capacity=None)

def report(m,integrated,ownership,light,coupled,e,leads):
    if m.arm.moving_arm_mass_target!=TARGET or ownership['integrated_sha256']!=digest(integrated) or ownership['coupled_sha256']!=digest(coupled) or light['integrated_sha256']!=digest(integrated) or light['ownership_sha256']!=digest(ownership) or light['coupled_sha256']!=digest(coupled):raise ValueError('lineage or target')
    stock=unique_map(coupled['stocks'],lambda x:tuple(x['stock_key']),72)[STOCK]
    inv=inventory(stock,.5)
    _compare(inv,ownership['bearing_fraction_sensitivities'][1],'inventory control')
    old=unique_map(light['cases'],lambda x:(x['case_id'],x['design_id'],x['variant']),60)
    focus=[x for x in integrated['cases'] if x['architecture']=='cross' and x['design_id']!='control']
    unique_map(focus,lambda x:(x['case_id'],x['design_id']),12)
    inner=catalogue(e)['61903-2RS1'];outer=nested_catalogue(leads)['61908-2RS1']
    out=[]
    for case in focus:
        key=(case['case_id'],case['design_id']);baseline=old[*key,'control']
        options=[]
        for widths in itertools.product(*WIDTHS):
            revised,g=transform(case,widths)
            _,rec=reconcile(m,revised,inv,MODE)
            options.append(dict(geometry=g,reconciliation=rec))
        # Preserve every candidate; independent floors permit tradeoffs, not
        # a numerical physical qualification. Tie-break by width tuple.
        picks=[(0.,0.,0.)]
        for i,f in enumerate(FLOORS):
            best=min((x for x in options if x['geometry']['passes_floor'][i]),
                key=lambda x:(-x['geometry']['removed_mass_kg'],tuple(x['geometry']['widths_mm'])))
            picks.append(tuple(best['geometry']['widths_mm']))
        # Parent #85 distal-pockets = full distal widths without root/slots.
        for widths,variant in (((0.,0.,0.),'control'),((16.,0.,0.),'root_pockets'),((0.,12.,20.),'distal_pockets')):
            revised,g=transform(case,widths)
            _compare(revised['mass_ledger'],old[*key,variant]['mass_ledger'],'prior geometry control')
            _compare(g['removed_mass_kg'],old[*key,variant]['geometry']['removed_mass_kg'],'prior savings control')
        selected=[]
        for label,widths in zip(('control',*('floor_'+str(f) for f in FLOORS)),picks):
            revised,g=transform(case,widths);alt,rec=reconcile(m,revised,inv,MODE)
            cycles,stops,normal=tasks(alt,case['chord_mm'],case['trim_mm'])
            loads=normal+[x['root_load'] for x in stops]
            F=max(x['planar_moving_mass_force_triangle_N'] for x in loads)
            Q1=max(x['gross_first_absolute_generalized_torque_triangle_Nm'] for x in loads)
            Q2=max(x['gross_second_absolute_generalized_torque_triangle_Nm'] for x in loads)
            a,b=stock['rows'][:2]
            demands=[dict(primary_reaction_reference_N=P,**evaluate(a,b,stock['material_sections'],-125.,-151.,inner,outer,P,F,Q1,Q2,(-94.,-36.75))) for P in PRIMARY]
            if label=='control':
                for actual,field in ((rec,'reconciliation'),(cycles,'cycles'),(stops,'stops'),(normal,'normal_root_loads'),(demands,'shoulder_demands')):_compare(actual,baseline[field],'baseline '+field)
            selected.append(dict(label=label,geometry=g,mass_ledger=revised['mass_ledger'],reconciliation=rec,cycles=cycles,stops=stops,normal_root_loads=normal,shoulder_demands=demands,
                target_gap_kg=rec['moving_link_allocation_kg']-TARGET,
                normal_peak_all=all(x['model_sampled_peak_guard_at_min_bus'] for x in cycles),
                matched_normal_rms_all=all(x['rated_torque_rms_reference_met'] for x in cycles if x['setting_kg']==x['payload_kg']),
                stop_model_all=all(x['bounds']['sufficient_model_inequalities_met'] for x in stops),actual_qualified=False))
        out.append(dict(case_id=key[0],design_id=key[1],options=options,selected=selected,actual_qualified=False))
    return dict(study_version='alba-pocket-section-trade-v1',integrated_sha256=digest(integrated),ownership_sha256=digest(ownership),
        lightening_sha256=digest(light),coupled_sha256=digest(coupled),floors=list(FLOORS),width_domains_mm=[list(x) for x in WIDTHS],
        parent_count=len(out),geometry_count=sum(len(x['options']) for x in out),task_case_count=sum(len(x['selected']) for x in out),
        cases=out,actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Independent pocket widths, nominal contact zones unchanged, no new slot cuts. Floor is minimum local geometric area and Iy/Iz ratio, not stress, fatigue, joint stiffness or strength.',
            'Maximum savings subject to discrete floor only; all unselected options retained. Additive retained inertia and 50% bearing split, unknown allocations unchanged.',
            'No full assembly interference qualification, load-path/FEA, complete BOM or cost, actual motion approval.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_integrated_link_allocations.json'),load('cad_shoulder_ownership.json'),load('cad_distal_stock_lightening.json'),load('cad_coupled_support_lanes.json'),
        read_json(ROOT/'bom/shoulder_bearing_leads.json'),read_json(ROOT/'bom/nested_bearing_leads.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
