"""Cross-roller architecture hypotheses at the same tasks as paired bearings.

All geometry is ideal stock. No bearing/drive/assembly qualification.
"""
import argparse
from dataclasses import asdict,replace
import itertools
import json
import math
from pathlib import Path
import sys
from envelope import ROOT,load_model
sys.path.insert(0,str(ROOT/'optimization'))
from evidence_contract import load_evidence,digest
from transmission_evidence_ledger import read_json
from integrated_elbow import components,retained,rectangle,ring_allocation,model_from_rows,MOVES
from elbow_retention import Annulus,interface
from elbow_torque_interfaces import contact_properties,cut_minimum
from elbow_drive_interfaces import drive_parts,span_interval,box_interval,distance,interval_gap
from domestic_axial_trade import stack_parts
from fore_insert_trade import pads,inserts,demand
from fore_motor_cycle import cycle,prepare
from focus_equal_task import TASKS,price_inputs
from uncertain_smooth_stop import bound,POSES,DIRECTIONS,SPAN_RESERVE,REACTION_RESERVE
from system_trade import distal_coefficients
from elbow_bearing_reactions import force_bound

VERSION='alba-cross-roller-handoff-v1'
REPORT_REVISION=3
RATIO_REFERENCES=(2.,3.,5.)
SPAN_RESERVES=(10.,25.,50.,100.)
AXIAL_HYPOTHESES=(0.,50.,100.)
RINGS=('RE 2008','RE 2508','RE 3010')
BORE=5.5

def belt_references(m,ref,domestic):
    if ref['schema_version']!='alba-belt-mass-reference-v1' or ref['unit']!='kg/(10 mm width x 1 m length)':raise ValueError('belt mass schema')
    if ref['remote_width_mm']!=domestic['width_mm'] or ref['remote_width_mm']!=25 or ref['remote_length_mm']!=700:raise ValueError('belt size mismatch')
    if not math.isclose(m.belts.remote_width,.025):raise ValueError('nominal width mismatch')
    if {x['family'] for x in ref['reference_rows']}!={'S5M','G','EX'} or len(ref['reference_rows'])!=3:raise ValueError('belt family mismatch')
    out=[]
    for x in ref['reference_rows']:
        if 700 not in domestic['families'][x['family']]['observed_lengths_mm'] or not 0<x['unit_mass_kg']<1:raise ValueError('unsupported reference')
        kg=x['unit_mass_kg']*25/10*.7
        out.append(dict(**x,nominal_size_reference_mass_kg=kg,delta_from_70g_allocation_kg=kg-.07,actual_installed_mass_kg=None))
    return out

def validate_initial_tension_reference(ref):
    a=ref['initial_tension_reference']
    if ref['document_number']!='25CAr0222' or ref['revision']!='2025-08' or type(a['printed_page']) is not int or a['printed_page']!=15 or type(a['width_mm']) is not int or a['width_mm']!=25:raise ValueError('initial tension provenance')
    if a['ranges_N']!={'S5M':[164,220],'G':[247,330],'EX':[247,330]} or any(type(v) is not int for row in a['ranges_N'].values() for v in row):raise ValueError('initial tension table')
    expected=[(200,1.5),(500,1.3),(1000,1.15),(None,1)]
    if [(x['max_rpm'],x['factor']) for x in a['G_speed_correction']]!=expected or any(type(x['factor']) not in (int,float) or (x['max_rpm'] is not None and type(x['max_rpm']) is not int) for x in a['G_speed_correction']):raise ValueError('speed correction table')
    if a['scope']!='standard use static initial tension only; separate calculation needed for different conditions; not operating mean tension or load limit' or a['G_correction_scope']!='Mega Torque G excluding MTS3M only; not applied to EX' or a['actual_installation_tension_N'] is not None or a['actual_running_mean_relation'] is not None:raise ValueError('initial tension scope')

def stock(m,c,cat):
    # Rebuild from reviewed moment source, at new z31 lane, 0.75 mm side
    # gaps and relocated positive 2.5 mm web as in paired comparison.
    local,boxes,_,root,hub=components(m,'moment',c,cat)
    # Generalize the existing RE3010 retention geometry to the two smaller
    # ring sizes; the legacy stations() dispatch recognizes only RE3010.
    r,R,z,b=cat['d']/2,cat['D']/2,c['ring_z_mm'],cat['B']/2
    base=[
        Annulus('steel_stub','upper',r-3,r,root,z+b+2,7850.),
        Annulus('ring_catalogue','bearing',r,R,z-b,z+b,None),
        Annulus('outer_seat','fore',R,hub,z-b,z+b,2810.),
        Annulus('rotor_extension','fore',R,hub,z+b+2,30.,2810.),
        Annulus('rim','fore',31.,34.5,-12.5,12.5,2810.),
        Annulus('web','fore',hub,31.,z-1.25,z+1.25,2810.)]
    for name,lo,hi in (('negative',z-b-2,z-b),('positive',z+b,z+b+2)):
        base.extend((Annulus('inner_clamp_'+name,'upper',r,cat['ds_max']/2,lo,hi,7850.),
                     Annulus('outer_clamp_'+name,'fore',cat['Dh_min']/2,hub,lo,hi,2810.)))
    # Independently reconcile original stock against the locked component masses.
    groups={}
    for a in base:
        if a.density is None:continue
        name='two_inner_clamp_shoulders' if a.name.startswith('inner_clamp_') else 'two_outer_clamp_shoulders' if a.name.startswith('outer_clamp_') else a.name
        groups[name]=groups.get(name,0.)+a.mass()
    for name,kg in groups.items():
        if not math.isclose(kg,c['components_kg'][name],rel_tol=1e-10,abs_tol=1e-12):raise ValueError('locked moment stock mass mismatch')
    rotor=[]
    for a in base:
        if a.name=='rotor_extension':a=replace(a,z1=31.)
        elif a.name=='rim':a=replace(a,z0=-13.25,z1=13.25)
        elif a.name=='web':a=replace(a,z0=16.,z1=18.5)
        rotor.append(a)
    drives=drive_parts(m)
    for a in drives[1:]:
        shift=-.75 if a['name']=='flange_negative' else .75
        rotor.append(Annulus(a['name'],'fore',a['ri'],a['ro'],a['z0']+shift,a['z1']+shift,2810.))
    solids=[a for a in rotor if a.density is not None]
    by={a.name:a for a in rotor}
    # Catalog bearing allocation, upper inserts and rectangular attachments
    # retained once; all obsolete annular allocations replaced explicitly.
    old_names={'steel_stub','two_inner_clamp_shoulders','outer_seat','two_outer_clamp_shoulders','rotor_extension','rim','web'}
    rows=retained(m)+[r for r in local if r['name'] not in old_names and r['name']!='fore_bridge']
    bridge=next(x for x in boxes if x['name']=='fore_bridge')
    x0,x1,y0,y1,_,_=bridge['box_mm']
    newbridge=rectangle('fore_bridge','fore',x0,x1,y0,y1,31.,37.)
    boxes=[newbridge if r['name']=='fore_bridge' else r for r in boxes]
    rows.append(newbridge)
    rows.extend(ring_allocation(a.name,a.owner,a.mass(),m.arm.L1 if a.owner=='upper' else 0.,a.ro,a.ri) for a in solids)
    # Pad footprint has |y|<=24; clipping a wider bridge to that extent
    # leaves the subtraction partition identical inside the pad footprint.
    footprints,extra=pads([x0,x1,max(y0,-24.),min(y1,24.),31.,37.])
    rows+=extra+inserts(30.,BORE)
    if len({(r['owner'],r['name']) for r in rows})!=len(rows):raise ValueError('duplicate stock allocation')
    pairs=[interface(a,b) for a,b in itertools.combinations(rotor,2)]
    overlap=[p['pair'] for p in pairs if p['status']=='POSITIVE_VOLUME_OVERLAP']
    cross=[p['pair'] for p in pairs if {by[n].owner for n in p['pair']}=={'upper','fore'} and p['status']!='DISJOINT']
    fore=[a for a in solids if a.owner=='fore'];edges=[]
    for a,b in itertools.combinations(fore,2):
        if interface(a,b)['status'] in ('AXIAL_FACE_CONTACT','RADIAL_SURFACE_CONTACT'):
            edges.append(contact_properties(asdict(a),asdict(b)))
    end=by['rotor_extension']
    if not (x0<=-end.ro and x1>=end.ro and y0<=-end.ro and y1>=end.ro):raise ValueError('bridge face')
    edges.append(contact_properties(asdict(end),dict(name='fore_bridge',ri=end.ri,ro=end.ro,z0=31.,z1=37.)))
    cut=cut_minimum([a.name for a in fore]+['fore_bridge'],edges,'rim','fore_bridge')
    wrap=drives[0]
    internal_wrap=[dict(station=a.name,lower_mm=distance(asdict(a),wrap)['distance_mm']) for a in rotor if a.name not in ('rim','flange_negative','flange_positive')]
    return rows,rotor,boxes,footprints,dict(overlap_pairs=overlap,cross_owner_contacts=cross,nonengagement_wrap_checks=internal_wrap,
        minimum_cut_K_mm3=cut['minimum_moment_sum_mm3'],cut_edges=edges,limiting_cuts=cut['limiting_cuts'],root_z_mm=root,
        hub_outer_radius_mm=hub,actual_structural_capacity=None)

def external_screen(m,rotor,boxes,footprints,g):
    E=m.arm.L1*1000;parts=stack_parts(m,0.,0.,g['j1_center_mm'],22.,-3.,-3.,31.)
    out=[]
    # Preserve intended contacts separately; only represented pairs here.
    for a in rotor:
        for p in parts:
            if p.name=='remote_elbow_flange':continue
            rel='DRIVE_ENGAGEMENT_OPEN' if a.name=='rim' and p.group=='remote_span' else 'SEPARATION'
            b=span_interval(p,E)
            gap=interval_gap((a.z0,a.z1),(p.z-p.half,p.z+p.half)) if p.group in ('primary1','primary2','motor1','motor2') else distance(asdict(a),b)['distance_mm']
            out.append(dict(pair=[a.name,p.name],relation=rel,lower_mm=gap))
        for b in boxes+footprints:
            rel='STRUCTURAL_JOIN_OPEN' if (a.name,b['name']) in (('steel_stub','upper_bridge'),('rotor_extension','fore_bridge')) else 'SEPARATION'
            out.append(dict(pair=[a.name,b['name']],relation=rel,lower_mm=distance(asdict(a),box_interval(b,E))['distance_mm']))
    separated=[x for x in out if x['relation']=='SEPARATION']
    return dict(checks=out,below_3mm=[x for x in separated if x['lower_mm']<3.],
        minimum_represented_lower_mm=min(x['lower_mm'] for x in separated),
        scope='station versus external proxy or attachment only; wrap/spans/box-pairs and actual bearing internals not complete',actual_clearance=None)

def finite_nonnegative(*values):
    if any(type(x) not in (int,float) or not math.isfinite(x) or x<0 for x in values):raise ValueError('invalid nonnegative demand')

def support_at(P,F,cat,z,root,axial=0.):
    """Independent triangle demand, not a bearing selection calculation."""
    finite_nonnegative(P,F,axial,cat['C0_N'],cat['dp'],cat['d'])
    if cat['C0_N']<=0 or cat['dp']<=0 or cat['d']<=6 or not all(type(x) in (int,float) and math.isfinite(x) for x in (z,root)):raise ValueError('invalid support geometry')
    R=2*P;M=R*abs(z)+F*abs(31-z);Mr=R*abs(root)+F*abs(31-root)
    eq=R+F+2*M/cat['dp']+.44*axial
    r=cat['d']/2;ri=r-3
    return dict(radial_triangle_N=R+F,tilting_moment_triangle_Nm=M/1000,
        equivalent_radial_screen_N=eq,reference_C0_over_screen=cat['C0_N']/eq if eq>0 else None,
        unnotched_root_bending_MPa=Mr/(math.pi*(r**4-ri**4)/(4*r)),
        actual_bearing_capacity=None)

def tension_trade(m,conditions,cat,z,root):
    """Strict open interval: span reserve, reaction reserve, optional C0 ratio.
    Actual axial load is unknown; 50/100 N are independent sensitivities.
    All inequalities are sufficient for the specified reference model only.
    """
    radius=m.belts.remote_teeth*m.belts.pitch/(2*math.pi)
    if not conditions:raise ValueError('empty conditions')
    for x in conditions:finite_nonnegative(x['bounds']['combined_remote_bound_Nm'],x['bounds']['combined_force_bound_N'])
    Q=max(x['bounds']['combined_remote_bound_Nm'] for x in conditions)
    F=max(x['bounds']['combined_force_bound_N'] for x in conditions)
    upper=(m.belts.remote_proof_reaction-REACTION_RESERVE)/2
    if not all(math.isfinite(x) and x>0 for x in (radius,upper)):raise ValueError('invalid tension reference')
    B=Q/(2*radius)
    support_at(0.,F,cat,z,root)
    slope=2*(1+2*abs(z)/cat['dp'])
    rows=[]
    for slack,axial,ratio in itertools.product(SPAN_RESERVES,AXIAL_HYPOTHESES,(None,*RATIO_REFERENCES)):
        lo=B+slack
        intercept=F*(1+2*abs(31-z)/cat['dp'])+.44*axial
        ratio_upper=(cat['C0_N']/ratio-intercept)/slope if ratio is not None else None
        hi=min(upper,ratio_upper) if ratio_upper is not None else upper
        # Strict on both sides. Evaluate endpoint only as an infimum, not
        # an admissible setting; midpoint is a reproducible illustration.
        P=(lo+hi)/2 if lo<hi else None
        rows.append(dict(strict_span_reserve_N=slack,assumed_axial_N=axial,
            strict_ratio_reference=ratio,open_lower_N=lo,open_upper_N=hi,
            ratio_upper_boundary_N=ratio_upper,nonempty=lo<hi,
            width_N=max(0.,hi-lo),illustrative_midpoint_N=P,
            demand_at_excluded_lower_boundary=support_at(lo,F,cat,z,root,axial),
            feasible_lower_boundary_reference=support_at(lo,F,cat,z,root,axial) if lo<hi else None,
            midpoint_worst_support=support_at(P,F,cat,z,root,axial) if P is not None else None,
            midpoint_worst_low_span_N=P-B if P is not None else None,
            midpoint_worst_high_span_N=P+B if P is not None else None,
            midpoint_reaction_margin_N=m.belts.remote_proof_reaction-2*P if P is not None else None,
            actual_installed_tension_N=None,actual_capacity=None))
    return dict(worst_remote_torque_bound_Nm=Q,worst_force_bound_N=F,
        required_mean_boundary_N=B,reference_upper_N=upper,
        rows=rows,actual_running_mean_relation=None,actual_qualified=False)

def task_demands(m,rows,geometry,cat,z):
    alt,u,f=model_from_rows(m,rows);cycles=[];conditions=[]
    for p,v,T in TASKS:
        bm=.5 if p==3 else .65;dwell=1. if p==3 else 2.35
        bv=1.875*math.pi/3/bm;ba=10/math.sqrt(3)*math.pi/3/bm**2
        B,H,G=distal_coefficients(alt,p)
        Q=(B+alt.drive.extra_inertia2)*ba+H*math.hypot(ba,bv*bv)+G+1.
        F=force_bound(alt,p,bv,ba)
        for name,delta in MOVES.items():
            pre=prepare(alt,p,bm,delta)
            for setting,D in itertools.product((0.,3.,5.),(0.,.25,1.)):
                cycles.append(dict(payload_kg=p,setting_kg=setting,move=name,drag_Nm=D,**cycle(alt,p,bm,dwell,pre,setting,D)))
        for setting,pose,ray in itertools.product((0.,3.,5.),POSES,DIRECTIONS):
            conditions.append(dict(payload_kg=p,setting_kg=setting,pose=list(pose),ray=list(ray),bounds=bound(alt,p,setting,1.,pose,[v*x for x in ray],T,Q,F)))
    lo=max(x['bounds']['common_interval_N'][0] for x in conditions);hi=min(x['bounds']['common_interval_N'][1] for x in conditions)
    P=(lo+hi)/2 if lo<hi else None
    root=geometry['root_z_mm'];r=cat['d']/2;ri=r-3;K=geometry['minimum_cut_K_mm3']
    for x in conditions:
        b=x['bounds'];F=b['combined_force_bound_N'];Q=b['combined_remote_bound_Nm']
        x['insert']=demand(F,Q,30.,BORE);x['conditional_cut_MPa']=1000*Q/K if K>0 else None
        if P is None:x['support']=None;continue
        x['support']=support_at(P,F,cat,z,root)
    return dict(upper_mass_com_I=list(u),fore_mass_com_I=list(f),total_allocated_mass_kg=u[0]+f[0],
        common_interval_N=[lo,hi],illustrative_midpoint_N=P,cycles=cycles,conditions=conditions,
        normal_peak_all=all(x['model_sampled_peak_guard_at_min_bus'] for x in cycles),
        matched_normal_rms_all=all(x['rated_torque_rms_reference_met'] for x in cycles if x['setting_kg']==x['payload_kg']),
        all_normal_rms=all(x['rated_torque_rms_reference_met'] for x in cycles),
        minimum_midpoint_C0_reference_ratio=min(x['support']['reference_C0_over_screen'] for x in conditions) if P is not None else None,
        tension_trade=tension_trade(m,conditions,cat,z,root),
        stop_model_all=all(x['bounds']['sufficient_model_inequalities_met'] for x in conditions),
        max_root_stress_MPa=max(x['support']['unnotched_root_bending_MPa'] for x in conditions) if P is not None else None,
        max_equivalent_radial_screen_N=max(x['support']['equivalent_radial_screen_N'] for x in conditions) if P is not None else None,
        max_conditional_cut_MPa=max(x['conditional_cut_MPa'] for x in conditions) if K>0 else None)

def report(m,evidence_dir,light,axial,ref,domestic,prices,proc):
    src,_=load_evidence(evidence_dir);moment=src['moment']
    refs=belt_references(m,ref,domestic)
    validate_initial_tension_reference(ref)
    _,_,tube=price_inputs(prices,proc)
    thk=[x for x in prices['observations'] if x['sku']=='RE3010UUC0']
    if len(thk)!=1 or type(thk[0]['package_qty']) is not int or thk[0]['package_qty']<=0 or type(thk[0]['package_price_JPY']) is not int or thk[0]['package_price_JPY']<0:raise ValueError('ring price observation mismatch')
    controls=[x for x in light['cases'] if x['variant']=='control']
    if len(controls)!=8:raise ValueError('paired control count')
    focus_ids={x['candidate_id'] for x in axial['cases'] if x['remote_end_full_width_mm']==44 and x['shoulder_proxy_center_z_mm']==x['elbow_proxy_center_z_mm']==-3 and x['adjusted']['fore_z_mm']==31}
    # Use the same two J1 IDs as the existing domestic low-overhang focus.
    ins=read_json(Path(evidence_dir)/'cad_fore_insert_trade.json')
    by={x['case_id']:x for x in ins['cases']}
    ids={by[x['parent_case_id']]['upstream_design_key']['candidate_id'] for x in controls}
    if len(ids)!=2 or not ids<=focus_ids:raise ValueError('J1 focus mismatch')
    gs=[x for x in axial['cases'] if x['candidate_id'] in ids and x['remote_end_full_width_mm']==44 and x['shoulder_proxy_center_z_mm']==x['elbow_proxy_center_z_mm']==-3]
    if len(gs)!=2:raise ValueError('J1 geometry population')
    rows=[]
    for c in moment['cases']:
        if c['bearing'] not in RINGS or c['forearm_z_mm']!=30 or c['status']!='TRADE_ONLY_OPEN':continue
        cat=next(x for x in moment['catalogue'] if x['name']==c['bearing'])
        mass,rotor,boxes,footprints,geom=stock(m,c,cat)
        demands=task_demands(m,mass,geom,cat,c['ring_z_mm'])
        for g in gs:
            key=dict(bearing=c['bearing'],ring_z_mm=c['ring_z_mm'],fore_z_mm=31.,candidate_id=g['candidate_id'],bore_radius_mm=BORE,version=VERSION)
            price=next((x for x in prices['observations'] if x['sku']=='RE3010UUC0'),None) if c['bearing']=='RE 3010' else None
            rows.append(dict(case_id='cross-roller-'+digest(key),design_key=key,catalogue=cat,geometry=geom,
                annular_stations=[asdict(a) for a in rotor],bridge_boxes=boxes,pad_footprints=footprints,mass_ledger=mass,
                external_screen=external_screen(m,rotor,boxes,footprints,g),
                bearing_price_reference_JPY=price['package_price_JPY'] if price else None,
                partial_purchase_reference_JPY=price['package_price_JPY']+tube['price_jpy_tax_included'] if price else None,
                full_machine_cost_JPY=None,**demands,actual_qualified=False))
    if len(rows)!=12:raise ValueError('cross roller population')
    paired=[dict(case_id=x['parent_case_id'],bearing=x['bearing'],total_allocated_mass_kg=x['total_allocated_mass_kg'],
        max_root_stress_MPa=x['max_root_stress_MPa'],max_conditional_cut_MPa=x['max_conditional_cut_MPa'],
        normal_peak_all=x['normal_peak_all'],matched_normal_rms_all=x['matched_normal_rms_all'],stop_model_all=x['stop_model_all']) for x in controls]
    if len({x['case_id'] for x in rows})!=12:raise ValueError('duplicate cross roller identity')
    return dict(study_version=VERSION,report_revision=REPORT_REVISION,initial_tension_reference=ref['initial_tension_reference'],belt_reference_sha256=digest(ref),lightweight_parent_sha256=digest(light),case_count=len(rows),cases=rows,paired_controls=paired,
        belt_mass_references=refs,actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['New cross-roller stock hypotheses, not a clearance-equivalent or qualified front. Bearing and clamp interfaces, actual fastening, tooth geometry and all clearances not resolved.',
            'Same planar tasks/drive and retained allocation basis, nominal belt 70 g retained for fair comparison. Family reference masses are separate, not measured.',
            'Single bearing radial plus tilting equivalent screen with axial force assumed zero; not actual static safety factor or lifetime. Different architecture load metrics are not directly comparable.',
            'RE3010UUC0 price illustrative suffix only; smaller ring prices unknown. No full BOM, material, fatigue, brake or cost approval.',
            'Tension intervals enforce illustrative strict reference ratio and span/reaction reserves, not actual bearing safety. Axial sensitivities do not establish actual axial load or change dynamics. Initial tension table is not running mean; no mapping or overlap-based selection.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),a.evidence_dir,load('cad_lightweight_subset.json'),load('cad_domestic_axial_trade.json'),read_json(ROOT/'bom/belt_mass_reference.json'),read_json(ROOT/'config/domestic_belt_candidates.json'),read_json(ROOT/'bom/price_observations.json'),read_json(ROOT/'bom/focus_procurement_observations.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
