"""Dimensioned subtractive stock concepts for cross-roller link allocations.

No actual structural capacity or manufacturing release. Existing unresolved
clearance and attachment issues remain unresolved after material removal.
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
from lightweight_subset import pocket_properties,subtract
from integrated_link_allocations import STOCK,tasks,PRIMARY
from shoulder_ownership import reconcile,inventory
from coupled_support_lanes import unique_map
from compact_nested_shoulder import evaluate
from coaxial_shoulder_screen import catalogue
from nested_shoulder import nested_catalogue

VARIANTS={'control':(), 'root_pockets':('root',), 'distal_pockets':('distal',),
          'distal_slots':('slots',), 'combined':('root','distal','slots')}
MODE='additive_retained'
TARGET=.55

def pocket(row,xy):
    x0,x1,y0,y1,z0,z1=row['box_mm'];a,b,c,d=xy
    if not (x0+2<=a<b<=x1-2 and y0+2<=c<d<=y1-2):raise ValueError('pocket perimeter')
    spec=dict(local_xy_mm=xy,corner_radius_mm=2.,through_thickness_mm=z1-z0)
    return dict(pocket_properties(spec),parent=row['name'],owner=row['owner'],kind='rounded_through_pocket',
        box_mm=[a,b,c,d,z0,z1],corner_radius_mm=2.)

def section(row,holes):
    # At a straight interior pocket section, holes are disjoint full
    # thickness strips. No stress concentration or load-path assertion.
    _,_,y0,y1,z0,z1=row['box_mm'];t=z1-z0
    intervals=[];end=y0
    for lo,hi in sorted(holes):
        if not end<lo<hi<y1:raise ValueError('section interval')
        intervals.append((end,lo));end=hi
    intervals.append((end,y1))
    width=sum(b-a for a,b in intervals)
    cy=sum((b*b-a*a)/2 for a,b in intervals)/width
    return dict(parent=row['name'],section_y_intervals_mm=intervals,
        area_mm2=t*width,I_y_mm4=width*t**3/12,
        I_z_mm4=t*sum((b-a)**3/12+(b-a)*((a+b)/2-cy)**2 for a,b in intervals),
        area_ratio=width/(y1-y0),I_y_ratio=width/(y1-y0),
        I_z_ratio=t*sum((b-a)**3/12+(b-a)*((a+b)/2-cy)**2 for a,b in intervals)/(t*(y1-y0)**3/12),
        actual_capacity=None)

def transform(case,variant):
    if variant not in VARIANTS or case['architecture']!='cross' or case['design_id']=='control':raise ValueError('scope')
    rows=case['mass_ledger'];by=unique_map(rows,lambda x:(x['owner'],x['name']),len(rows))
    flags=VARIANTS[variant];rem=[];sections=[]
    terminal=case['geometry']['terminal_new'];stations=case['geometry']['revised_elbow_annular_stations']
    stub=next(x for x in stations if x['name']=='steel_stub')
    # Full parent stock envelopes except the already dimensioned root slots
    # and trim. Cross parents have no prior bridge pocket deductions.
    for owner,name,xy,enabled in (
        ('upper','shoulder_bridge',[[12.,38.,-20.,-4.],[12.,38.,4.,20.]],'root' in flags),
        ('upper','upper_bridge',[[200.,224.,-17.,-5.],[200.,224.,5.,17.]],'distal' in flags),
        ('fore','fore_bridge',[[26.,40.,-10.,10.]],'distal' in flags)):
        row=by[owner,name];x0,x1,y0,y1,z0,z1=row['box_mm']
        gross=rectangle(name,owner,x0,x1,y0,y1,z0,z1)
        # Root bridge already thinned, but its current box is exact net
        # rectangular material. Distal cross plates also full rectangles.
        for k in ('mass_kg','x_m','y_m','I_com_kgm2'):_compare(float(gross[k]),float(row[k]),'full rectangular stock '+name)
        if name=='shoulder_bridge':
            if min(a[0] for a in xy)<8.5+2 or max(a[1] for a in xy)>case['post_start_mm']-2:raise ValueError('root terminal/contact zone')
        elif name=='upper_bridge':
            if min(a[0] for a in xy)<240-case['trim_mm']+8+2 or max(a[1] for a in xy)>240-stub['ro']-2:raise ValueError('distal post/stub zone')
        elif min(a[0] for a in xy)<terminal['ro']+2 or max(a[1] for a in xy)>42.-2:raise ValueError('fore terminal/pad zone')
        if enabled:rem.extend(pocket(row,v) for v in xy)
        sections.append(section(row,[(v[2],v[3]) for v in xy] if enabled else []))
    for sign in (-1,1):
        name='upper_post_'+str(sign);row=by['upper',name]
        x0,x1,y0,y1,z0,z1=row['box_mm']
        if x1-x0!=8. or y1-y0!=10. or z0!=-19.5 or z1!=8.:raise ValueError('post geometry')
        # Through-y slot in lower post region, at least 3 mm above bridge
        # face, below z=-10 tube radius. Preserve end ligaments 2 mm.
        if 'slots' in flags:
            rm=rectangle('distal_post_slot','upper',x0+2,x1-2,y0,y1,z0+3.,-10.)
            rem.append(dict(rm,parent=name,kind='rectangular_through_y_slot'))
        w=4. if 'slots' in flags else 8.
        sections.append(dict(parent=name,area_mm2=w*10,I_y_mm4=10*(8**3-(4**3 if 'slots' in flags else 0))/12,
            I_x_mm4=w*10**3/12,area_ratio=w/8,I_y_ratio=1-(4/8)**3 if 'slots' in flags else 1.,
            I_x_ratio=w/8,actual_capacity=None))
    out=[]
    for row in rows:
        rr=[x for x in rem if (x['owner'],x['parent'])==(row['owner'],row['name'])]
        out.append(subtract(row,rr) if rr else dict(row))
    removed=sum(x['mass_kg'] for x in rem)
    _compare(sum(x['mass_kg'] for x in rows)-removed,sum(x['mass_kg'] for x in out),'material conservation')
    return dict(case,mass_ledger=out),dict(removed_rows=rem,removed_mass_kg=removed,sections=sections,
        parent_outer_envelopes_unchanged=True,actual_structural_capacity=None,actual_machining_cost_JPY=None)

def report(m,integrated,ownership,coupled,e,leads):
    if ownership['integrated_sha256']!=digest(integrated) or ownership['coupled_sha256']!=digest(coupled) or integrated['coupled_sha256']!=digest(coupled):raise ValueError('lineage')
    stock=unique_map(coupled['stocks'],lambda x:tuple(x['stock_key']),72)[STOCK]
    inv=inventory(stock,.5)
    _compare(inv,ownership['bearing_fraction_sensitivities'][1],'inventory control')
    parent=unique_map(ownership['cases'],lambda x:(x['architecture'],x['case_id'],x['design_id'],x['reconciliation']['mode']),72)
    focus=[x for x in integrated['cases'] if x['architecture']=='cross' and x['design_id']!='control']
    unique_map(focus,lambda x:(x['case_id'],x['design_id']),12)
    inner=catalogue(e)['61903-2RS1'];outer=nested_catalogue(leads)['61908-2RS1']
    out=[]
    for case,variant in itertools.product(focus,VARIANTS):
        key=(case['architecture'],case['case_id'],case['design_id'],MODE);old=parent[key]
        revised,geo=transform(case,variant)
        alt,rec=reconcile(m,revised,inv,MODE)
        cycles,stops,normal=tasks(alt,case['chord_mm'],case['trim_mm'])
        loads=normal+[x['root_load'] for x in stops]
        F=max(x['planar_moving_mass_force_triangle_N'] for x in loads)
        Q1=max(x['gross_first_absolute_generalized_torque_triangle_Nm'] for x in loads)
        Q2=max(x['gross_second_absolute_generalized_torque_triangle_Nm'] for x in loads)
        a,b=stock['rows'][:2]
        demands=[dict(primary_reaction_reference_N=P,**evaluate(a,b,stock['material_sections'],-125.,-151.,inner,outer,P,F,Q1,Q2,(-94.,-36.75))) for P in PRIMARY]
        if variant=='control':
            _compare(rec,old['reconciliation'],'ownership control')
            _compare(cycles,old['cycles'],'cycle control');_compare(stops,old['stops'],'stop control')
            _compare(normal,old['normal_root_loads'],'normal control');_compare(demands,old['shoulder_demands'],'demand control')
        mass=rec['moving_link_allocation_kg']
        _compare(mass+geo['removed_mass_kg'],old['reconciliation']['moving_link_allocation_kg'],'link mass reduction')
        # No deletion of undefined rows. Show ranked retained allocations,
        # not a complete or physically qualified mass budget.
        largest=sorted(revised['mass_ledger'],key=lambda x:-x['mass_kg'])[:10]
        out.append(dict(architecture=key[0],case_id=key[1],design_id=key[2],variant=variant,
            geometry=geo,mass_ledger=revised['mass_ledger'],reconciliation=rec,largest_ten_allocations=largest,
            target_gap_kg=mass-TARGET,target_met=mass<=TARGET,
            normal_root_loads=normal,cycles=cycles,stops=stops,shoulder_demands=demands,
            normal_peak_all=all(x['model_sampled_peak_guard_at_min_bus'] for x in cycles),
            matched_normal_rms_all=all(x['rated_torque_rms_reference_met'] for x in cycles if x['setting_kg']==x['payload_kg']),
            stop_model_all=all(x['bounds']['sufficient_model_inequalities_met'] for x in stops),
            actual_full_cost_JPY=None,actual_qualified=False))
    return dict(study_version='alba-distal-stock-lightening-v1',integrated_sha256=digest(integrated),
        ownership_sha256=digest(ownership),coupled_sha256=digest(coupled),target_moving_link_kg=TARGET,case_count=len(out),
        normal_cycle_count=sum(len(x['cycles']) for x in out),stop_condition_count=sum(len(x['stops']) for x in out),
        shoulder_demand_count=sum(len(x['shoulder_demands']) for x in out),cases=out,
        actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Cross-roller allocation only; retain all unknown allocations and legacy carrier. Subtract disjoint dimensioned material, preserve parent outer envelopes and nominal contact zones; no actual stress, fatigue, bolt/fillet/tool access or structural load path validated.',
            'Section metrics are local geometric comparisons, not allowable loads. No new interference certificate; parent unresolved geometry remains OPEN. No actual installed mass, rotor ownership or complete cost.',
            'Conditional moving-link model and additive retained inertia, 50% bearing split. No actual stop, motor thermal or manufacturing qualification.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_integrated_link_allocations.json'),load('cad_shoulder_ownership.json'),load('cad_coupled_support_lanes.json'),
        read_json(ROOT/'bom/shoulder_bearing_leads.json'),read_json(ROOT/'bom/nested_bearing_leads.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
