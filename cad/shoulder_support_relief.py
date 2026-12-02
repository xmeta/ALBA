"""Conditional lower J2 support relocation and represented partial trade front."""
import argparse
import itertools
import json
import math
from pathlib import Path
from nested_shoulder import stock,nested_catalogue
from compact_nested_shoulder import evaluate,Z,STEP
from coaxial_shoulder_screen import ann,catalogue,proxy_checks
from shoulder_relocation import relocated,key
from shoulder_root_lightweight import geometry
from domestic_axial_trade import bounds
from bracketed_shoulder import PRIMARY
from envelope import ROOT,load_model
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json

VERSION='alba-shoulder-support-relief-v2'
LANE=-125.
SUPPORTS=(('61808-2RS1',-90.),('61908-2RS1',-90.),('61908-2RS1',-92.),('61908-2RS1',-94.))
LENGTHS=(545,550)
AZIMUTHS=(-90.,-30.,30.,90.)
BORES=(6.,7.)
SLEEVE_BORES=(15.,17.)

def boxes(rows,attachment_rows=None):
    rr=geometry('combined')[0] if attachment_rows is None else attachment_rows
    out=[]
    for x,y in itertools.product(rows,[b for b in rr if 'box_mm' in b]):
        x0,x1,y0,y1,z0,z1=y['box_mm'];near=lambda l,h:0. if l<=0<=h else min(abs(l),abs(h))
        lo=math.hypot(near(x0,x1),near(y0,y1));hi=max(math.hypot(i,j) for i,j in itertools.product((x0,x1),(y0,y1)))
        gap=math.hypot(max(0.,lo-x['ro'],x['ri']-hi),max(0.,z0-x['z1'],x['z0']-z1))
        out.append(dict(pair=[x['name'],y['name']],lower_mm=gap,relation='TERMINAL_JOIN_OPEN' if (x['name'],y['name'])==('J1_shaft','shoulder_bridge') else 'SEPARATION_REQUIRED'))
    return out

def footprint(parts,rows):
    p=[x for x in parts if x.group in ('primary1','primary2','motor1','motor2')]
    R=max(x['ro'] for x in rows)
    low=[min([-R]+[min(x.a[i],x.b[i])-x.r for x in p]) for i in (0,1)]
    high=[max([R]+[max(x.a[i],x.b[i])+x.r for x in p]) for i in (0,1)]
    dims=[b-a for a,b in zip(low,high)]
    return dict(xy_min_mm=low,xy_max_mm=high,xy_size_mm=dims,xy_bounding_area_mm2=dims[0]*dims[1],actual_base_footprint_mm2=None)

def dominates(a,b):
    if not isinstance(a,(list,tuple)) or not isinstance(b,(list,tuple)) or not a or len(a)!=len(b):
        raise ValueError('incompatible objective vectors')
    if any(type(x) not in (int,float) or not math.isfinite(x) for x in (*a,*b)):
        raise ValueError('nonfinite or invalid objective')
    return all(x<=y for x,y in zip(a,b)) and any(x<y for x,y in zip(a,b))

CLEARANCE_DEBITS_MM=(0.,0.02,0.1,0.5)
J1_OFFSETS_MM=(24.,26.,28.,30.,32.)
EXPANDED_METRICS=['represented_stock_plus_bearings_and_seats_kg',
    'negative_J1_C0_reference_ratio','negative_J2_C0_reference_ratio',
    'max_terminal_deflection_mm','max_primary_deflection_mm','max_J1_torsion_rad',
    'max_J2_torsion_rad','max_fixed_proxy_xy_bounding_area_mm2',
    'negative_minimum_represented_external_proxy_clearance_mm']

def external_clearance(drive,shaft,box):
    values=[x['lower_bound_mm'] for x in drive]
    values.extend(x['lower_mm'] for x in shaft if x['relation']=='SEPARATION_REQUIRED')
    values.extend(x['lower_mm'] for x in box if x['relation']=='SEPARATION_REQUIRED')
    if not values or any(type(x) not in (int,float) or not math.isfinite(x) for x in values):
        raise ValueError('invalid proxy clearance')
    return min(values)

def j1_reaction_sensitivity(focus,inner):
    """Isolate load redistribution only; no geometry or stiffness pass claimed."""
    rows=[]
    for offset in J1_OFFSETS_MM:
        lower=LANE-offset;span=Z-lower
        for p in focus:
            ls=p['normal_root_loads']+[x['root_load'] for x in p['stops']]
            F=max(x['planar_moving_mass_force_triangle_N'] for x in ls)
            for P in PRIMARY:
                rlo=((Z-LANE)*P+(25.-Z)*F)/span
                rhi=((LANE-lower)*P+(25.-lower)*F)/span
                rows.append(dict(offset_mm=offset,lower_z_mm=lower,architecture=p['architecture'],
                    case_id=p['case_id'],primary_reference_N=P,terminal_force_reference_N=F,
                    lower_reaction_triangle_N=rlo,nested_transfer_triangle_N=rhi,
                    J1_C0_reference_ratio=inner['C0_N']/max(rlo,rhi),
                    actual_geometry_met=None,actual_qualified=False))
    summaries=[]
    for offset in J1_OFFSETS_MM:
        high=[x for x in rows if x['offset_mm']==offset and x['primary_reference_N']==1500.]
        summaries.append(dict(offset_mm=offset,lower_z_mm=LANE-offset,
            min_J1_C0_reference_ratio=min(x['J1_C0_reference_ratio'] for x in high),
            max_nested_transfer_triangle_N=max(x['nested_transfer_triangle_N'] for x in high),
            actual_geometry_met=None,actual_qualified=False))
    return dict(rows=rows,summaries=summaries,actual_operating_limit_N=None,
        limitation='Reaction-only independent-force sensitivity. Moving lower support also changes stock, geometry, J2 transfer, deflection, inertia and cost; none is qualified here.')

def report(m,relocation,compact,root,axial,e,leads):
    if relocation['compact_parent_sha256']!=digest(compact):raise ValueError('compact lineage')
    old={key(x):x for x in compact['cases']}
    prior={(tuple(x['stock_key']),x['j2_belt_length_reference_mm'],x['j2_motor_azimuth_deg']):x for x in relocation['cases']}
    inner=catalogue(e)['61903-2RS1'];cats=nested_catalogue(leads)
    expected=set(itertools.product(cats,(-140.,-125.,-115.),BORES,SLEEVE_BORES))
    expected_layout={(k,L,a) for k in expected for L in (500,525,530,545,550) for a in AZIMUTHS}
    if set(old)!=expected or len(compact['cases'])!=len(expected) or set(prior)!=expected_layout or len(relocation['cases'])!=len(expected_layout):raise ValueError('parent identities')
    focus=[x for x in root['cases'] if x['variant']=='combined']
    gs=[g for g in axial['cases'] if g['candidate_id'] in ('G-J1-530','G-J1-545') and g['remote_end_full_width_mm']==44 and g['shoulder_proxy_center_z_mm']==g['elbow_proxy_center_z_mm']==-3 and g['adjusted']['fore_z_mm']==31]
    if len(focus)!=8 or len({(x['architecture'],x['case_id']) for x in focus})!=8 or len(gs)!=2 or len({g['candidate_id'] for g in gs})!=2:raise ValueError('focus identity')
    cases=[];layouts=[]
    for (sku,z2),ri,bore in itertools.product(SUPPORTS,BORES,SLEEVE_BORES):
        outer=cats[sku];supports=(z2,-36.75);lower=LANE-24
        sleeve_lower=-96.5 if z2==-90. else min(-96.5,z2-outer['B']/2-1.)
        rows,pairs=stock(inner,outer,Z,ri,lower,supports,sleeve_lower);a,b=rows[:2]
        sections=[ann('sleeve_long','J2',bore,20.,sleeve_lower,STEP,2810.),ann('sleeve_terminal','J2',15.,20.,STEP,19.,2810.)]
        box=boxes(rows);stock_key=[sku,z2,ri,bore]
        ctrl=old[sku,LANE,ri,bore];ctrl_d={(x['architecture'],x['case_id'],x['primary_reaction_reference_N']):x for x in ctrl['demands']}
        if set(ctrl_d)!={(p['architecture'],p['case_id'],P) for p in focus for P in PRIMARY} or len(ctrl['demands'])!=40:raise ValueError('control demand identity')
        if z2==-90.:_compare(box,ctrl['attachment_box_screens'],'box control')
        demands=[]
        for p in focus:
            ls=p['normal_root_loads']+[x['root_load'] for x in p['stops']]
            F=max(x['planar_moving_mass_force_triangle_N'] for x in ls)
            Q1=max(x['gross_first_absolute_generalized_torque_triangle_Nm'] for x in ls)
            Q2=max(x['gross_second_absolute_generalized_torque_triangle_Nm'] for x in ls)
            for P in PRIMARY:
                v=evaluate(a,b,sections,LANE,lower,inner,outer,P,F,Q1,Q2,supports)
                if z2==-90.:_compare(v,{k:ctrl_d[p['architecture'],p['case_id'],P][k] for k in v},'demand control')
                demands.append(dict(architecture=p['architecture'],case_id=p['case_id'],primary_reaction_reference_N=P,**v))
        high=[x for x in demands if x['primary_reaction_reference_N']==1500.]
        rot=a['mass_kg']+sum(x['mass_kg'] for x in sections)
        bearing=2*(inner['mass_kg']+outer['mass_kg'])
        seat=sum(x['mass_kg'] for x in rows if x['owner']=='base')
        summary=dict(rotating_stock_kg=rot,bearing_catalogue_kg=bearing,fixed_local_seats_kg=seat,
            represented_stock_plus_bearings_and_seats_kg=rot+bearing+seat,
            min_J1_reference_ratio=min(x['J1']['minimum_C0_radial_reference_ratio'] for x in high),
            min_J2_reference_ratio=min(x['J2_reference_ratio'] for x in high),
            max_terminal_deflection_mm=max(x['J1_terminal_deflection_mm'] for x in high),
            max_primary_deflection_mm=max(x['J1_primary_deflection_mm'] for x in high),
            max_J1_torsion_rad=max(x['J1']['full_length_pure_torsion_rotation_rad'] for x in high),
            max_J2_torsion_rad=max(x['J2_full_torque_twist_rad'] for x in high))
        cases.append(dict(stock_key=stock_key,sleeve_lower_z_mm=sleeve_lower,J2_support_z_mm=list(supports),
            conservative_annular_envelopes=rows,internal_pairs=pairs,material_sections=sections,
            attachment_box_screens=box,summary=summary,demands=demands,actual_qualified=False))
        for L,az in itertools.product(LENGTHS,AZIMUTHS):
            screens=[]
            for g in gs:
                parts,geom=relocated(m,g['j1_center_mm'],LANE,L,az)
                drive=bounds(m,parts);shaft=proxy_checks(m,rows,g['j1_center_mm'],parts)
                for x in shaft:
                    if x['pair']==['J1_nested_bearing','remote_shoulder_flange']:x['relation']='NESTED_PULLEY_BORE_OPEN'
                df=[x for x in drive if x['lower_bound_mm']<4.];sf=[x for x in shaft if x['relation']=='SEPARATION_REQUIRED' and x['lower_mm']<4.]
                bf=[x for x in box if x['relation']=='SEPARATION_REQUIRED' and x['lower_mm']<4.]
                met=not (df or sf or bf) and not any(x['positive_volume_overlap'] for x in pairs) and geom['small_teeth_in_mesh']>=m.belts.minimum_teeth_in_mesh and geom['pitch_circle_gap_mm']>=1000*m.geometry.primary_pitch_circle_clearance_min
                if z2==-90.:
                    p=next(x for x in prior[tuple(key(ctrl)),L,az]['screens'] if x['candidate_id']==g['candidate_id'])
                    _compare(drive,p['drive_pair_bounds'],'drive control');_compare(shaft,p['shaft_proxy_pairs'],'shaft control');_compare(met,p['represented_screen_met'],'screen control')
                screens.append(dict(candidate_id=g['candidate_id'],geometry=geom,drive_pair_bounds=drive,shaft_proxy_pairs=shaft,
                    drive_below_4mm=[x['pair'] for x in df],shaft_below_4mm=[x['pair'] for x in sf],box_below_4mm=[x['pair'] for x in bf],
                    footprint=footprint(parts,rows),minimum_external_proxy_clearance_mm=external_clearance(drive,shaft,box),represented_screen_met=met))
            metrics=[summary['represented_stock_plus_bearings_and_seats_kg'],
                -min(summary['min_J1_reference_ratio'],summary['min_J2_reference_ratio']),
                summary['max_terminal_deflection_mm'],summary['max_primary_deflection_mm'],
                summary['max_J1_torsion_rad'],summary['max_J2_torsion_rad'],
                max(x['footprint']['xy_bounding_area_mm2'] for x in screens)]
            clearance=min(x['minimum_external_proxy_clearance_mm'] for x in screens)
            expanded=[metrics[0],-summary['min_J1_reference_ratio'],-summary['min_J2_reference_ratio'],*metrics[2:],-clearance]
            layouts.append(dict(stock_key=stock_key,belt_length_mm=L,motor_azimuth_deg=az,screens=screens,
                represented_screen_met=all(x['represented_screen_met'] for x in screens),minimize_metrics=metrics,
                expanded_minimize_metrics=expanded,minimum_external_proxy_clearance_mm=clearance,
                actual_full_BOM_JPY=None,actual_qualified=False))
    eligible=[x for x in layouts if x['represented_screen_met']]
    sensitivity=j1_reaction_sensitivity(focus,inner)
    control=next(x for x in cases if x['stock_key']==['61808-2RS1',-90.,6.,15.])
    baseline={(d['architecture'],d['case_id'],d['primary_reaction_reference_N']):d for d in control['demands']}
    for row in sensitivity['rows']:
        if row['offset_mm']==24.:
            d=baseline[row['architecture'],row['case_id'],row['primary_reference_N']]
            _compare([row['lower_reaction_triangle_N'],row['nested_transfer_triangle_N']],d['J1']['radial_reaction_triangle_N'],'J1 offset control')
            _compare(row['J1_C0_reference_ratio'],d['J1']['minimum_C0_radial_reference_ratio'],'J1 ratio control')
    for x in layouts:
        x['expanded_dominator_count']=sum(dominates(y['expanded_minimize_metrics'],x['expanded_minimize_metrics']) for y in eligible) if x['represented_screen_met'] else None
        x['expanded_partial_front']=x['expanded_dominator_count']==0
        x['clearance_debit_sensitivity']=[dict(debit_mm=d,remaining_proxy_lower_mm=x['minimum_external_proxy_clearance_mm']-d,
            represented_screen_met=x['represented_screen_met'] and x['minimum_external_proxy_clearance_mm']-d>=4.) for d in CLEARANCE_DEBITS_MM]
        x['dominator_count']=sum(dominates(y['minimize_metrics'],x['minimize_metrics']) for y in eligible) if x['represented_screen_met'] else None
        x['represented_partial_front']=x['dominator_count']==0
    return dict(study_version=VERSION,relocation_parent_sha256=digest(relocation),compact_parent_sha256=digest(compact),
        stock_count=len(cases),demand_count=sum(len(x['demands']) for x in cases),layout_count=len(layouts),
        geometry_screen_count=2*len(layouts),passing_layout_count=len(eligible),
        partial_front_count=sum(x['represented_partial_front'] for x in layouts),
        expanded_partial_front_count=sum(x['expanded_partial_front'] for x in layouts),
        expanded_minimize_metric_order=EXPANDED_METRICS,j1_reaction_sensitivity=sensitivity,
        clearance_debit_population=[dict(debit_mm=d,passing_layout_count=sum(x['clearance_debit_sensitivity'][i]['represented_screen_met'] for x in layouts)) for i,d in enumerate(CLEARANCE_DEBITS_MM)],
        minimize_metric_order=['represented_stock_plus_bearings_and_seats_kg','negative_minimum_joint_C0_reference_ratio','max_terminal_deflection_mm','max_primary_deflection_mm','max_J1_torsion_rad','max_J2_torsion_rad','max_fixed_proxy_xy_bounding_area_mm2'],
        stock_cases=cases,layouts=layouts,actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['15mm compact lane only. 61908 lower support shifted 2/4mm, sleeve extended below bearing face, local seats only. Actual axial retention, housing, shaft fits, steps, assembly and motor access remain open.',
            'Same ideal forces and varying-EI/GJ model, 1500N reference extrema for partial comparison, not actual safety factors or stiffness. No new dynamics or actual mass ledger.',
            'Fixed XY bounding area and represented shaft/sleeve/bearings/seats only; no real base footprint, full mass or cost. Partial fronts include ties, only geometry-screened layouts, not an adoption decision. External proxy clearance excludes intended fits/internal running clearance; uniform debit is a sensitivity, not a tolerance stack or actual clearance. J1 offset study is reaction-only. All physical gates OPEN.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_shoulder_relocation.json'),load('cad_compact_nested_shoulder.json'),load('cad_shoulder_root_lightweight.json'),load('cad_domestic_axial_trade.json'),read_json(ROOT/'bom/shoulder_bearing_leads.json'),read_json(ROOT/'bom/nested_bearing_leads.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
