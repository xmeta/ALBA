"""Subset-removal lightweight concepts; no fabricated stock or material approval."""
import argparse
import itertools
import math
import json
from pathlib import Path
from dataclasses import replace,asdict
from envelope import ROOT,load_model
from focus_mass_audit import RHO
from integrated_elbow import model_from_rows,MOVES
from linear_stop_region import unique
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from elbow_torque_interfaces import contact_properties,cut_minimum
from elbow_retention import interface,Annulus
from elbow_web_relocation import row
from fore_motor_cycle import cycle,prepare
from system_trade import distal_coefficients
from elbow_bearing_reactions import force_bound
from uncertain_smooth_stop import bound,DIRECTIONS,POSES
from focus_equal_task import TASKS
from domestic_axial_trade import project
from fore_insert_trade import demand

VERSION='alba-lightweight-subset-v2'
VARIANTS={
    'control':(False,False,False),
    'pockets':(True,False,False),
    'shaft':(False,True,False),
    'web':(False,False,True),
    'pockets_shaft':(True,True,False),
    'pockets_web':(True,False,True),
    'annuli':(False,True,True),
    'combined':(True,True,True),
}

def pocket_properties(p):
    x0,x1,y0,y1=p['local_xy_mm'];r=p['corner_radius_mm'];dx=x1-x0;dy=y1-y0
    A=dx*dy-(4-math.pi)*r*r
    def moment(d,e):
        c=d/2-r
        square=r*((c+r)**3-c**3)/3
        quadrant=c*c*math.pi*r*r/4+2*c*r**3/3+math.pi*r**4/16
        return e*d**3/12-4*(square-quadrant)
    mass=A*p['through_thickness_mm']*RHO*1e-9
    return dict(mass_kg=mass,x_m=(x0+x1)/2000,y_m=(y0+y1)/2000,
        I_com_kgm2=mass*(moment(dx,dy)+moment(dy,dx))/A/1e6)

def subtract(stock,removed):
    # Exact planar mass moments of disjoint removed subset, not CAD union.
    M=stock['mass_kg']-sum(x['mass_kg'] for x in removed)
    if M<=0:raise ValueError('invalid removal')
    x=(stock['mass_kg']*stock['x_m']-sum(a['mass_kg']*a['x_m'] for a in removed))/M
    y=(stock['mass_kg']*stock.get('y_m',0.)-sum(a['mass_kg']*a['y_m'] for a in removed))/M
    J=stock['I_com_kgm2']+stock['mass_kg']*(stock['x_m']**2+stock.get('y_m',0.)**2)-sum(a['I_com_kgm2']+a['mass_kg']*(a['x_m']**2+a['y_m']**2) for a in removed)-M*(x*x+y*y)
    if J<=0:raise ValueError('invalid remaining inertia')
    return dict(stock,mass_kg=M,x_m=x,y_m=y,I_com_kgm2=J)

def annular_remove(a,b,x):
    mass=a.mass()-b.mass()
    polar=lambda a:a.mass()*(a.ro*a.ro+a.ri*a.ri)/2e6
    return dict(mass_kg=mass,x_m=x,y_m=0.,I_com_kgm2=polar(a)-polar(b))

def section(outer,inner,thickness=None):
    return dict(area_mm2=math.pi*(outer**2-inner**2),I_mm4=math.pi*(outer**4-inner**4)/4,J_mm4=math.pi*(outer**4-inner**4)/2)

def bridge_sections(pockets):
    # Straight central sections through rounded holes, local x direction.
    # Thickness 6 mm; y strips. Second moments about centroidal y,z.
    rows=[]
    for name,width,segments in [('upper_bridge',44.,[(-22.,-17.),(-5.,5.),(17.,22.)]),('fore_bridge',40.,[(-20.,-10.),(10.,20.)])]:
        for enabled in (False,True):
            spans=segments if enabled else [(-width/2,width/2)]
            A=sum(6*(hi-lo) for lo,hi in spans);Iy=sum((hi-lo)*6**3/12 for lo,hi in spans);Iz=sum(6*(hi**3-lo**3)/3 for lo,hi in spans)
            rows.append(dict(part=name,pockets=enabled,remaining_y_intervals_mm=spans,area_mm2=A,I_y_mm4=Iy,I_z_mm4=Iz,
                axial_area_ratio=A/(6*width),out_of_plane_bending_I_ratio=Iy/(width*6**3/12),in_plane_bending_I_ratio=Iz/(6*width**3/12),
                actual_stress_concentration=None,actual_torsional_stiffness=None))
    return rows

def transform(m,a,low,variant):
    rows=[dict(x) for x in a['mass_ledger']]
    if len({(x['owner'],x['name']) for x in rows})!=len(rows):raise ValueError('duplicate ledger row')
    # Names can be repeated across owners; targeted names must be unique.
    def update(name,rem):
        ids=[i for i,x in enumerate(rows) if x['name']==name]
        if len(ids)!=1:raise ValueError('target allocation not unique')
        i=ids[0];rows[i]=subtract(rows[i],rem)
    pockets,shaft_change,web_change=VARIANTS[variant]
    removed=[]
    if pockets:
        for name in ('upper_bridge','fore_bridge'):
            rr=[pocket_properties(p) for p in a['pocket_hypotheses'] if p['parent']==name]
            update(name,rr);removed.extend(dict(x,parent=name) for x in rr)
    stations={x['name']:row(x) for x in low['dimensioned_stock']['annular_stations']}
    shaft=stations['shaft'];web=stations['web']
    if web.z0!=16 or web.z1-web.z0!=2.5 or shaft.ri!=6:raise ValueError('unexpected parent geometry')
    newshaft=replace(shaft,ri=shaft.ri+1.) if shaft_change else shaft
    newweb=replace(web,z1=web.z0+1.5) if web_change else web
    for old,new,x,enabled in ((shaft,newshaft,m.arm.L1,shaft_change),(web,newweb,0.,web_change)):
        if enabled:
            rm=annular_remove(old,new,x);update(old.name,[rm]);removed.append(dict(rm,parent=old.name))
    # Re-evaluate only previous structural edges; removed stock cannot create
    # additional positive-area contacts. Preserve terminal bridge face.
    stations.update(shaft=newshaft,web=newweb)
    parent=low['ideal_rim_to_bridge_path'];edges=[]
    for e in parent['edges']:
        i,j=e['pair']
        if 'fore_bridge' in (i,j):edges.append(e);continue
        aa,bb=stations[i],stations[j]
        if interface(aa,bb)['status'] in ('AXIAL_FACE_CONTACT','RADIAL_SURFACE_CONTACT'):
            edges.append(contact_properties(vars(aa),vars(bb)))
    cut=cut_minimum(parent['nodes'],edges,parent['source'],parent['sink'])
    K=cut['minimum_moment_sum_mm3']
    if K<=0:raise ValueError('disconnected represented torque path')
    alt,u,f=model_from_rows(m,rows)
    oldsection=section(shaft.ro,shaft.ri);newsection=section(newshaft.ro,newshaft.ri)
    return alt,list(u),list(f),dict(variant_flags=dict(pockets=pockets,shaft=shaft_change,web=web_change),
        revised_mass_ledger=rows,active_annular_stations=[asdict(x) for x in stations.values()],
        active_pocket_subtractions=a['pocket_hypotheses'] if pockets else [],
        removed_rows=removed,removed_mass_kg=sum(x['mass_kg'] for x in removed),
        shaft_bore_radius_mm=newshaft.ri,shaft_wall_mm=newshaft.ro-newshaft.ri,shaft_section=newsection,
        shaft_bending_I_ratio=newsection['I_mm4']/oldsection['I_mm4'],shaft_polar_J_ratio=newsection['J_mm4']/oldsection['J_mm4'],
        web_thickness_mm=newweb.z1-newweb.z0,cut_minimum_moment_mm3=K,cut_edges=edges,
        cut_ratio=K/parent['minimum_moment_sum_mm3'],bridge_section_screens=[dict(x,active=x['pockets']==pockets) for x in bridge_sections(a['pocket_hypotheses'])],
        actual_structural_capacity=None)

def evaluate(m,a,low,e,variant):
    alt,u,f,geometry=transform(m,a,low,variant)
    s,root,ro=(10.,-22.,8.5) if a['bearing']=='61903-2RS1' else (12.,-24.,10.)
    support=dict(support_z_mm=[-s,s],root_z_mm=root,shaft_radii_mm=[ro,geometry['shaft_bore_radius_mm']])
    cycles=[];conditions=[]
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
            b=bound(alt,p,setting,1.,pose,[v*x for x in ray],T,Q,F)
            conditions.append(dict(payload_kg=p,setting_kg=setting,pose=list(pose),ray=list(ray),bounds=b))
    lo=max(x['bounds']['common_interval_N'][0] for x in conditions);hi=min(x['bounds']['common_interval_N'][1] for x in conditions)
    P=(lo+hi)/2 if lo<hi else None
    for x in conditions:
        b=x['bounds'];F=b['combined_force_bound_N'];Q=b['combined_remote_bound_Nm']
        x['support']=project(support,F,2*P,31.) if P is not None else None
        x['insert']=demand(F,Q,30.,e['design_key']['bore_radius_mm'])
        x['conditional_cut_MPa']=Q*1000/geometry['cut_minimum_moment_mm3']
    gap=u[0]+f[0]-m.arm.moving_arm_mass_target
    # Target arithmetic only. No allocation is assumed removable or scalable.
    ledger=geometry['revised_mass_ledger'];categories=[]
    groups=[('elbow_annular_stock',[x for x in ledger if x['allocation_stage'] in ('replacement_annuli','extension')]),
        ('unresolved_retained_allocations',[x for x in ledger if x['name'] in ('remote belt incl. wrap translation','upper shoulder carrier and bearings','root block/insert','tip block/insert','upper harness/guards','elbow encoder/harness/guards')]),
        ('bridge_and_posts',[x for x in ledger if x['name'] in ('upper_bridge','fore_bridge','upper_post_-1','upper_post_1')])]
    for name,rr in groups:
        mass=sum(x['mass_kg'] for x in rr)
        categories.append(dict(category=name,allocated_mass_kg=mass,member_rows=[dict(owner=x['owner'],name=x['name'],mass_kg=x['mass_kg']) for x in rr],
            fractional_reduction_if_only_this_group_changed=max(0.,gap)/mass if mass else None,
            mass_gap_if_entire_group_removed_kg=gap-mass,actual_removable_mass_kg=None))
    return dict(target_budget_sensitivity=categories,parent_case_id=a['case_id'],variant=variant,bearing=a['bearing'],upper_mass_com_I=u,fore_mass_com_I=f,
        total_allocated_mass_kg=u[0]+f[0],mass_gap_kg=u[0]+f[0]-m.arm.moving_arm_mass_target,
        geometry=geometry,common_interval_N=[lo,hi],illustrative_midpoint_N=P,
        stop_model_all=all(x['bounds']['sufficient_model_inequalities_met'] for x in conditions),
        normal_peak_all=all(x['model_sampled_peak_guard_at_min_bus'] for x in cycles),
        matched_normal_rms_all=all(x['rated_torque_rms_reference_met'] for x in cycles if x['setting_kg']==x['payload_kg']),
        all_normal_rms=all(x['rated_torque_rms_reference_met'] for x in cycles),
        max_root_stress_MPa=max(x['support']['unnotched_root_bending_triangle_bound_MPa'] for x in conditions) if P is not None else None,
        max_conditional_cut_MPa=max(x['conditional_cut_MPa'] for x in conditions),
        max_average_bond_shear_MPa=max(x['insert']['conditional_uniform_axial_bond_shear_MPa'] for x in conditions),
        cycles=cycles,conditions=conditions,actual_revised_mass_kg=None,actual_cost_JPY=None,actual_qualified=False)

def report(m,audit,equal,low,insert,motor,handoff,axial,web,seed):
    from fore_insert_trade import report as regenerate_insert
    _compare(regenerate_insert(low,handoff,axial,web,seed,m),insert,'canonical insert')
    if motor['insert_report_sha256']!=digest(insert):raise ValueError('motor parent mismatch')
    mm=unique(motor['cases'],'case_id')
    if audit['equal_task_sha256']!=digest(equal):raise ValueError('parent digest mismatch')
    aa=unique(audit['cases'],'case_id');ee=unique(equal['cases'],'case_id');ll=unique(low['cases'],'case_id');ii=unique(insert['cases'],'case_id')
    front=set(equal['partial_model_front_ids'])
    if len(front)!=8 or set(aa)!=set(ee):raise ValueError('focus population mismatch')
    if set(mm)!=set(aa):raise ValueError('motor population mismatch')
    rows=[]
    for cid in sorted(front):
        a,e=aa[cid],ee[cid];l=ll[ii[cid]['design_key']['parent_case_id']]
        _compare(e['allocated_arm_mass_kg'],a['total_allocated_mass_kg'],'parent mass')
        if l['design_key']!=ii[cid]['upstream_design_key'] or e['design_key']!=ii[cid]['design_key'] or a['bearing']!=l['bearing']:raise ValueError('upstream identity mismatch')
        for key in ('upper_mass_com_I','fore_mass_com_I'):_compare(mm[cid][key],a[key],'ledger/motor '+key)
        for v in VARIANTS:
            z=evaluate(m,a,l,e,v)
            if v=='control':
                for key in ('upper_mass_com_I','fore_mass_com_I'):_compare(mm[cid][key],z[key],'control '+key)
                _compare(e['fixed_common_interval_N'],z['common_interval_N'],'control interval')
                _compare(e['max_unnotched_root_MPa'],z['max_root_stress_MPa'],'control root stress')
                _compare(e['max_average_bond_shear_MPa'],z['max_average_bond_shear_MPa'],'control bond demand')
                previous={(b['payload_kg'],b['setting_kg'],tuple(b['pose_deg']),tuple(b['ray'])):b for b in e['cases']}
                if len(previous)!=192 or len(e['cases'])!=192:raise ValueError('control stop identities')
                for b in z['conditions']:
                    k=(b['payload_kg'],b['setting_kg'],tuple(b['pose']),tuple(b['ray']));p=previous[k]
                    for old,new in (('bounds','bounds'),('conditional_support','support'),('conditional_insert','insert'),('conditional_cut_MPa','conditional_cut_MPa')):_compare(p[old],b[new],'control stop '+old)
                normals={(b['payload_kg'],b['setting_kg'],b['move'],b['relative_drag_Nm']):b for b in mm[cid]['cycles']}
                if len(normals)!=72 or len(mm[cid]['cycles'])!=72:raise ValueError('control cycle identities')
                for b in z['cycles']:
                    x=dict(b);x['relative_drag_Nm']=x.pop('drag_Nm');key=(x['payload_kg'],x['setting_kg'],x['move'],x['relative_drag_Nm'])
                    _compare(normals[key],dict(x,T_s=.5 if x['payload_kg']==3 else .65),'control cycle')
            rows.append(z)
    return dict(study_version=VERSION,mass_audit_sha256=digest(audit),equal_task_sha256=digest(equal),
        case_count=len(rows),normal_cycle_count=sum(len(x['cycles']) for x in rows),stop_condition_count=sum(len(x['conditions']) for x in rows),
        cases=rows,actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Only subset deletion from assumed stock; no manufacturing or actual mass. No change to nominal geometry.',
            'Bridge section properties are local straight sections, not stress concentration, joint load path, torsion, plate stiffness or fatigue.',
            'External occupied envelope does not grow; internal fit, fasteners, fatigue, tooth/web/shaft and actual material capacity remain unverified.',
            'One worst remote normal bound and same-task smooth stop model; no actual braking or hardware guard. All costs unknown.',
            'Target budget groups are separate arithmetic sensitivities, not proposed deletions or achievable savings.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_focus_mass_audit.json'),load('cad_focus_equal_task.json'),load('cad_low_overhang_interfaces.json'),load('cad_fore_insert_trade.json'),load('cad_fore_motor_cycle.json'),load('cad_domestic_stock_handoff.json'),load('cad_domestic_axial_trade.json'),load('cad_elbow_web_relocation.json'),load('cad_integrated_elbow.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
