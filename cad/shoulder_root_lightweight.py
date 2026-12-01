"""Shoulder root subset geometry, full-face contact and conditional planar load demand.
No actual structural capacity, coaxial transmission geometry or motion release.
"""
import argparse
import itertools
import json
import math
from pathlib import Path
from shoulder_preform_trade import report as regenerate,root_attachment,attachment_checks,RHO
from envelope import ROOT,load_model
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from integrated_elbow import rectangle,model_from_rows,MOVES
from lightweight_subset import subtract
from fore_motor_cycle import cycle,prepare
from system_trade import distal_coefficients
from elbow_bearing_reactions import force_bound
from uncertain_smooth_stop import bound,POSES,DIRECTIONS
from focus_equal_task import TASKS

VERSION='alba-shoulder-root-lightweight-v1'
VARIANTS=('control','thin_bridge','slot_posts','combined')
Z=25.
W=52.
BORE=6.

def geometry(variant):
    if variant not in VARIANTS:raise ValueError('variant')
    rows=root_attachment(Z,W,BORE);removed=[]
    thin=variant in ('thin_bridge','combined');slot=variant in ('slot_posts','combined')
    # Keep contact elevation and post envelope width. Lower plate thickness
    # from 6 to 4 by removing top 2 mm from plate AND both posts.
    # Post side slot x45..49, z10..23, through entire y width; two 2mm
    # side walls and end ligaments remain. Slot avoids plug-face zone.
    for i,a in enumerate(rows):
        if 'box_mm' not in a:continue
        x0,x1,y0,y1,z0,z1=a['box_mm'];rm=[]
        if thin:
            rm.append(rectangle('top_trim','upper',x0,x1,y0,y1,z1-2,z1))
            a=dict(a,box_mm=[x0,x1,y0,y1,z0,z1-2])
        if slot and a['name'].startswith('shoulder_post_'):
            rm.append(rectangle('through_y_slot','upper',45.,49.,y0,y1,10.,23.))
        rows[i]=subtract(a,rm) if rm else a
        removed.extend(dict(b,parent=a['name']) for b in rm)
    # Post face at x51 only covers the annular tube face clipped by three
    # disjoint circular caps. Inner disk is entirely contained.
    cap=100*math.acos(.9)-9*math.sqrt(19)
    tube=math.pi*(100-81)
    t=4. if thin else 6.
    return rows,dict(removed=removed,removed_mass_kg=sum(b['mass_kg'] for b in removed),
        bridge_thickness_mm=t,post_slot=slot,
        tube_face_intersection_mm2=tube-3*cap,tube_full_face_mm2=tube,
        plug_face_area_mm2=math.pi*8.8**2,bridge_post_face_mm2=18*t,
        post_slot_section_area_mm2=18*(4 if slot else 8),
        post_slot_section_I_y_mm4=18*(8**3-(4**3 if slot else 0))/12,
        bridge_plate_thickness_cubed_ratio=(t/6)**3,
        actual_join_capacity=None,actual_structural_capacity=None)

def root_load(m,p,V,a):
    # All-angle inertial/gravity demand on the complete moving links and
    # payload, excluding motor/base-pulley inertia and external balancer,
    # belt, brake and support reactions. Triangle combination, not actual.
    u=m.arm;mt=p+u.tool_mass;M=u.m1+u.m2+mt
    S=u.m1*u.c1+(u.m2+mt)*u.L1;D=u.m2*u.c2+mt*u.L2
    A=u.I1+u.m1*u.c1**2+(u.m2+mt)*u.L1**2
    H=u.L1*D
    F=M*9.81+S*math.hypot(a[0],V[0]**2)+D*math.hypot(a[1],V[1]**2)
    Q=A*a[0]+H*math.hypot(a[1],V[1]**2)+9.81*S
    N=F/2+(Q+.051*F)*1000/34
    return dict(planar_moving_mass_force_triangle_N=F,gross_shoulder_torque_triangle_Nm=Q,
        conditional_plug_axial_force_N=N,conditional_mean_bond_shear_MPa=N/(2*math.pi*8.8*40),
        conditional_plug_axial_normal_MPa=N/(math.pi*(8.8**2-BORE**2)),
        actual_complete_shoulder_load=None)

def report(m,parent,stock,light,cross,axial,insert):
    _compare(regenerate(m,stock,light,cross,axial),parent,'shoulder parent')
    if parent['stock_parent_sha256']!=digest(stock):raise ValueError('stock digest')
    ins={x['case_id']:x for x in insert['cases']}
    src=[('paired',x['parent_case_id'],x) for x in light['cases'] if x['variant']=='pockets_shaft' and x['bearing'] in ('61903-2RS1','61804-2RS1') and ins[x['parent_case_id']]['design_key']['bore_radius_mm']==5.5]
    src.extend(('cross',x['case_id'],x) for x in cross['cases'] if x['design_key']['bearing'] in ('RE 2008','RE 2508') and x['design_key']['ring_z_mm']==0)
    if len(src)!=8 or len({(a,b) for a,b,_ in src})!=8:raise ValueError('focus population')
    gs=[g for g in axial['cases'] if g['candidate_id'] in ('G-J1-530','G-J1-545') and g['remote_end_full_width_mm']==44 and g['shoulder_proxy_center_z_mm']==g['elbow_proxy_center_z_mm']==-3 and g['adjusted']['fore_z_mm']==31]
    if len(gs)!=2:raise ValueError('J1 geometry')
    results=[]
    for variant in VARIANTS:
        rows,geo=geometry(variant);mass=sum(x['mass_kg'] for x in rows)
        screens=[dict(candidate_id=g['candidate_id'],checks=attachment_checks(m,rows,g['j1_center_mm'])) for g in gs]
        for screen in screens:
            screen['unresolved_after_1mm_debit']=[x['pair'] for x in screen['checks'] if x['relation']=='SEPARATION_REQUIRED' and x['lower_mm']<4.]
        for arch,cid,p in src:
            ledger=p['mass_ledger'] if arch=='cross' else p['geometry']['revised_mass_ledger']
            old=[x for x in ledger if x['owner']=='upper' and x['name']=='root block/insert']
            if len(old)!=1 or old[0]['mass_kg']!=.045:raise ValueError('old root allocation')
            alt,u,f=model_from_rows(m,[x for x in ledger if x not in old]+rows)
            _compare(list(f),p['fore_mass_com_I'],'unchanged fore')
            cycles=[];stops=[];normal_loads=[]
            for payload,v,T in TASKS:
                bm=.5 if payload==3 else .65;dwell=1. if payload==3 else 2.35
                bv=1.875*math.pi/3/bm;ba=10/math.sqrt(3)*math.pi/3/bm**2
                B,H,G=distal_coefficients(alt,payload)
                Q=(B+alt.drive.extra_inertia2)*ba+H*math.hypot(ba,bv*bv)+G+1.
                F=force_bound(alt,payload,bv,ba)
                normal_loads.append(dict(payload_kg=payload,**root_load(alt,payload,[bv,bv],[ba,ba])))
                for name,delta in MOVES.items():
                    pre=prepare(alt,payload,bm,delta)
                    for setting,D in itertools.product((0.,3.,5.),(0.,.25,1.)):
                        cycles.append(dict(payload_kg=payload,setting_kg=setting,move=name,drag_Nm=D,**cycle(alt,payload,bm,dwell,pre,setting,D)))
                for setting,pose,ray in itertools.product((0.,3.,5.),POSES,DIRECTIONS):
                    b=bound(alt,payload,setting,1.,pose,[v*x for x in ray],T,Q,F)
                    stops.append(dict(payload_kg=payload,setting_kg=setting,pose=list(pose),ray=list(ray),bounds=b,
                        root_load=root_load(alt,payload,b['absolute_speed_box_rad_s'],b['absolute_acceleration_box_rad_s2'])))
            results.append(dict(architecture=arch,case_id=cid,variant=variant,bearing=p['bearing'] if arch=='paired' else p['design_key']['bearing'],
                root_attachment_rows=rows,geometry=geo,attachment_mass_kg=mass,upper_mass_com_I=list(u),fore_mass_com_I=list(f),
                total_allocated_mass_kg=u[0]+f[0],mass_gap_kg=u[0]+f[0]-m.arm.moving_arm_mass_target,
                proxy_screens=screens,normal_root_loads=normal_loads,cycles=cycles,stops=stops,
                normal_peak_all=all(x['model_sampled_peak_guard_at_min_bus'] for x in cycles),
                matched_normal_rms_all=all(x['rated_torque_rms_reference_met'] for x in cycles if x['setting_kg']==x['payload_kg']),
                stop_model_all=all(x['bounds']['sufficient_model_inequalities_met'] for x in stops),
                actual_qualified=False,actual_full_cost_JPY=None))
    return dict(study_version=VERSION,shoulder_parent_sha256=digest(parent),case_count=len(results),
        normal_cycle_count=sum(len(x['cycles']) for x in results),stop_condition_count=sum(len(x['stops']) for x in results),
        cases=results,actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Only stock subset geometry and planar dynamic hypothesis; separate 50g carrier allocation unchanged. Coaxial shaft/bearings, coupling, mount, complete clearances and actual load path unresolved.',
        'Face areas and local section properties not joint strength. Slot ends sharp in model, actual tool radius, fatigue, stiffness and process unresolved.',
        'Root load excludes actual belt, balancer, brake and bearing forces, out-of-plane loads. Conditional axial couple assumes equal direct force sharing; no actual force distribution or adhesive capacity.',
        'No actual geometry release, material, fabrication, purchase, cost or operation.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_shoulder_preform_trade.json'),load('cad_stock_elastic_handoff.json'),load('cad_lightweight_subset.json'),load('cad_cross_roller_handoff.json'),load('cad_domestic_axial_trade.json'),load('cad_fore_insert_trade.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
