"""Hybrid continuous aluminum carrier and steel wheel with axial split dowels.

Nominal positive torque transfer at a cylindrical interface. No verified fit,
retention, real drilled hole geometry, contact solution or manufacturing plan.
"""
import argparse
import itertools
import json
import math
import sys
from pathlib import Path
import numpy as np
from envelope import ROOT,load_model
sys.path.insert(0,str(ROOT/'optimization'))
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from coupled_support_lanes import unique_map
from integrated_elbow import model_from_rows
from integrated_pareto import candidate,profile_result
from harmonized_mechanical_front import canonical_boxes
from spur_stop_reuse import StopPlan,StopReuse
from webbed_spur_reference import mesh_reference
from monolithic_output_reference import continuous_geometry

DIAMETERS=(2.,3.)
COUNTS=(4,6)
AL=2810.
STEEL=7850.
# Transform the quadrature at the radial disk extremum to remove the
# square-root endpoint singularity. Nodes never evaluate acos at r=0.
NODE,WEIGHT=np.polynomial.legendre.leggauss(96)

def split_disk(R,r):
    if type(R) not in (int,float) or type(r) not in (int,float) or not math.isfinite(R) or not math.isfinite(r) or not 0<r<R:
        raise ValueError('split disk radii')
    u=(NODE+1)*math.pi/4
    s=R-r*np.cos(u)
    angle=np.arccos(np.clip((s*s+R*R-r*r)/(2*s*R),-1.,1.))
    d=r*np.sin(u)*math.pi/4
    Ai=float(np.sum(WEIGHT*2*s*angle*d))
    Ji=float(np.sum(WEIGHT*2*s**3*angle*d))
    A=math.pi*r*r;J=A*(R*R+r*r/2)
    if not 0<Ai<A or not 0<Ji<J:raise ValueError('split disk integral')
    return dict(inner_area_mm2=Ai,outer_area_mm2=A-Ai,inner_origin_polar_mm4=Ji,outer_origin_polar_mm4=J-Ji,
        total_area_mm2=A,total_origin_polar_mm4=J)

def geometry(geo,w,d,n):
    if type(d) not in (int,float) or d not in DIAMETERS or type(n) is not int or n not in COUNTS:raise ValueError('dowel domain')
    R=geo['ro_mm'];ri=geo['ri_mm'];hub=w['wheel_stock']['hub_radial_width_mm']
    b=w['geometry']['wheel']['face_width_mm'];r=d/2
    if not 0<ri<R or geo['wheel_interval_mm'][1]-geo['wheel_interval_mm'][0]!=b:raise ValueError('parent dimensions')
    ligament_inner=R-r-ri;ligament_outer=hub-r
    pitch_chord=2*R*math.sin(math.pi/n)
    if min(ligament_inner,ligament_outer,pitch_chord-d)<=0:raise ValueError('disjoint hole scope')
    return dict(dowel_diameter_mm=d,dowel_count=n,pitch_circle_radius_mm=R,axial_interval_mm=geo['wheel_interval_mm'],
        pin_centers_xy_mm=[[R*math.cos(2*math.pi*i/n),R*math.sin(2*math.pi*i/n)] for i in range(n)],
        inner_carrier_radial_ligament_mm=ligament_inner,outer_wheel_hub_radial_ligament_mm=ligament_outer,
        circumferential_chord_ligament_mm=pitch_chord-d,split_disk=split_disk(R,r),
        nominal_hole_volume_within_parent_stock=True,actual_drill_access=None,actual_tolerance=None,
        actual_axial_retention=None,actual_carrier_to_bridge_continuity=None)

def allocation(rows,g):
    d=g['dowel_diameter_mm'];n=g['dowel_count'];b=g['axial_interval_mm'][1]-g['axial_interval_mm'][0];s=g['split_disk']
    # All n equal holes are symmetric: net centroid stays at elbow axis.
    # Exactly subtract hole volumes and their origin polar moments, then
    # add solid flush steel dowels. No double occupancy or mass credit.
    specs={
        'positive_fore_extension':(AL,s['inner_area_mm2'],s['inner_origin_polar_mm4']),
        'spur_wheel_blank':(STEEL,s['outer_area_mm2'],s['outer_origin_polar_mm4'])}
    changes=[];out=[]
    unique_map(rows,lambda x:(x['owner'],x['name']),len(rows))
    for row in rows:
        if row['owner']=='fore' and row['name'] in specs:
            if row['x_m']!=0. or row.get('y_m',0.)!=0.:raise ValueError('coaxial stock')
            rho,A,J=specs[row['name']]
            dm=n*b*rho*A*1e-9;di=n*b*rho*J*1e-15
            q=dict(row,mass_kg=row['mass_kg']-dm,I_com_kgm2=row['I_com_kgm2']-di)
            if q['mass_kg']<=0 or q['I_com_kgm2']<=0:raise ValueError('hole subtraction')
            changes.append(dict(name=row['name'],removed_mass_kg=dm,removed_origin_inertia_kgm2=di))
            out.append(q)
        else:out.append(dict(row))
    if {x['name'] for x in changes}!=set(specs):raise ValueError('hole parent scope')
    pin=dict(name='split_axial_steel_dowels',owner='fore',x_m=0.,y_m=0.,
        mass_kg=n*b*STEEL*s['total_area_mm2']*1e-9,I_com_kgm2=n*b*STEEL*s['total_origin_polar_mm4']*1e-15)
    out.append(pin)
    return out,changes,pin

def demand(g,T):
    if type(T) not in (int,float) or not math.isfinite(T) or T<=0:raise ValueError('torque')
    R=g['pitch_circle_radius_mm'];d=g['dowel_diameter_mm'];b=g['axial_interval_mm'][1]-g['axial_interval_mm'][0];n=g['dowel_count']
    # Full torque, no friction credit. Tangential load at pitch radius R.
    # Ideal equal share vs single pin: not actual peak load bounds if
    # preload, bending, misfit or counteracting forces are present.
    out=[]
    for label,k in (('equal_share',n),('single_pin',1)):
        F=1000*T/(R*k)
        out.append(dict(scenario=label,assumed_engaged_pins=k,tangential_force_per_engaged_pin_N=F,
            nominal_longitudinal_shear_reference_MPa=F/(d*b),
            nominal_projected_half_pin_bearing_reference_MPa=F/(d*b/2)))
    return dict(output_torque_triangle_Nm=T,friction_credit_Nm=0.,
        scenarios=out,actual_load_sharing=None,actual_contact_stress=None,actual_pin_strength=None,
        actual_joint_capacity=None,actual_joint_stiffness=None,actual_fatigue_life=None)

def report(m,integrated,parent,web,offset,supported,mono,*,stop_reuse=True,verify_stop_reuse=False,stop_statistics=None):
    ih=digest(integrated);ph=digest(parent);wh=digest(web);oh=digest(offset);sh=digest(supported);mh=digest(mono)
    if mono['study_version']!='alba-monolithic-output-v1' or any(mono[k]!=v for k,v in (('integrated_sha256',ih),('parent_sha256',ph),('web_sha256',wh),('offset_sha256',oh),('supported_sha256',sh))):raise ValueError('lineage')
    if offset['web_sha256']!=wh or supported['offset_sha256']!=oh or supported['parent_sha256']!=ph:raise ValueError('upstream lineage')
    gs=unique_map([x for x in integrated['cases'] if x['architecture']=='cross' and x['design_id']!='control'],lambda x:(x['case_id'],x['design_id']),12)
    pp=unique_map([x for x in parent['cases'] if x['scenario']=='G_tip_compact'],lambda x:(x['case_id'],x['design_id']),12)
    wc=unique_map(web['cases'],lambda x:tuple(x['source_identity']),432)
    oc=unique_map(offset['cases'],lambda x:tuple(x['source_identity']),864)
    ls=unique_map(offset['layouts'],lambda x:tuple(x['source_identity']),288)
    sc=unique_map(supported['candidates'],lambda x:tuple(x['source_identity']),3456)
    mc=unique_map(mono['candidates'],lambda x:tuple(x['source_identity']),864)
    if set(gs)!=set(pp) or set(mc)!={(*k,mat) for k in wc for mat in ('steel_reference','aluminum_reference')} or set(oc)!={(*k,gap) for k in wc for gap in (22.,30.)} or set(sc)!={(*k,OD,f) for k in oc for OD in (32.,36.) for f in (.25,.75)}:raise ValueError('population')
    motions={k:StopPlan.build([b for b in canonical_boxes(x) if b['kind']=='stop']) for k,x in pp.items()}
    engine=StopReuse(stop_reuse,verify_stop_reuse)
    out=[]
    for k,w in sorted(wc.items()):
        p=oc[(*k,22.)];l=ls[tuple(p['layout_identity'])];g=w['geometry']
        if p['parent_candidate_id']!=w['id'] or tuple(p['layout_identity'])!=(*k[:-1],22.):raise ValueError('offset identity')
        geo=continuous_geometry(gs[k[:2]],l,g['wheel'])
        for mat in ('steel_reference','aluminum_reference'):
            c=mc[(*k,mat)]
            if c['baseline_offset_id']!=p['id'] or c['parent_web_id']!=w['id']:raise ValueError('monolithic identity')
            _compare(geo,c['geometry'],'continuous geometry')
        for d,n in itertools.product(DIAMETERS,COUNTS):
            z=geometry(geo,w,d,n)
            rows,changes,pin=allocation(p['mass_ledger'],z)
            alt,u,f=model_from_rows(m,rows)
            _compare(list(u),p['upper_mass_com_I'],'upper unchanged')
            delta=pin['mass_kg']-sum(x['removed_mass_kg'] for x in changes)
            _compare(u[0]+f[0],p['metrics']['moving_allocation_kg']+delta,'mass addition')
            ss=engine.evaluate(alt,motions[k[:2]],g['ratio'],p['spin_polar_inertia_kgm2'])
            witness=max(ss,key=lambda a:a['transmitted_output_torque_triangle_Nm'])
            T=witness['transmitted_output_torque_triangle_Nm'];mesh=mesh_reference(g,T);load=demand(z,T)
            metrics=dict(updated_fore_allocation_kg=f[0],added_net_dowel_mass_kg=delta,
                transmitted_output_torque_triangle_Nm=T,pitch_point_hertz_pressure_MPa=mesh['pitch_point_hertz_pressure_MPa'],
                equal_share_projected_bearing_reference_MPa=load['scenarios'][0]['nominal_projected_half_pin_bearing_reference_MPa'],
                single_pin_projected_bearing_reference_MPa=load['scenarios'][1]['nominal_projected_half_pin_bearing_reference_MPa'],
                minimum_radial_ligament_mm=min(z['inner_carrier_radial_ligament_mm'],z['outer_wheel_hub_radial_ligament_mm']))
            q=candidate('hybrid-split-dowel',(*k,d,n),metrics,dict(actual_qualified=None),mh)
            links=[]
            for gap,OD,frac in itertools.product((22.,30.),(32.,36.),(.25,.75)):
                a=sc[(*k,gap,OD,frac)]
                links.append(dict(source_identity=a['source_identity'],parent_candidate_id=a['id'],
                    arithmetic_partial_mass_kg=a['metrics']['moving_allocation_kg']+delta))
            out.append(dict(q,baseline_offset_id=p['id'],parent_web_id=w['id'],
                monolithic_reference_ids=[mc[(*k,mat)]['id'] for mat in ('steel_reference','aluminum_reference')],
                geometry=z,removed_stock=changes,added_pin_stock=pin,upper_mass_com_I=list(u),fore_mass_com_I=list(f),
                stop_count=len(ss),stop_mesh_witness=witness,stop_results_sha256=digest(ss),
                mesh_reference=mesh,dowel_load_reference=load,linked_support_sensitivities=links,
                actual_complete_BOM=None,actual_installed_mass_kg=None,actual_complete_cost_JPY=None,
                actual_full_clearance=None,actual_connected_torque_path=None))
    obj={x:'min' for x in ('updated_fore_allocation_kg','transmitted_output_torque_triangle_Nm','pitch_point_hertz_pressure_MPa','equal_share_projected_bearing_reference_MPa','single_pin_projected_bearing_reference_MPa')}
    obj['minimum_radial_ligament_mm']='max'
    profile=profile_result('hybrid_split_dowel_reference',obj,(),'Local stock and ideal positive torque transfer reference only.',out)
    if stop_statistics is not None:stop_statistics.update(engine.statistics())
    return dict(study_version='alba-hybrid-split-dowel-v1',integrated_sha256=ih,parent_sha256=ph,web_sha256=wh,offset_sha256=oh,supported_sha256=sh,monolithic_sha256=mh,
        candidate_count=len(out),stop_count=sum(x['stop_count'] for x in out),linked_support_reference_count=sum(len(x['linked_support_sensitivities']) for x in out),
        candidates=out,profiles=[profile],actual_qualified_ids=[],physical_gates='OPEN',hardware_motion_authorized=False,mass_reference_is_exclusion=False,
        limitations=['Continuous aluminum terminal/bridge/extension is a stock hypothesis, not actual manufacture. Steel wheel remains separate. Axial cylindrical holes are centered at shared bore radius, within full-width wheel hub and carrier wall. Flush steel pins occupy removed nominal hole volumes, symmetric and no new outer envelope. Actual drill access, diameter fits, thermal expansion, retention, backlash, carrier continuity and assembly unresolved.',
            'Nominal tangential torque transfer with equal share and single engaged pin, no friction credit. F/(d*b) longitudinal shear and F/(d*b/2) projected bearing are illustrative nominal quantities, not conventional transverse pin shear checks or actual contact stress/strength bounds. No fatigue, edge breakout, local stress concentration or joint stiffness prediction.',
            'Recompute planar distal stop torque and steel-steel Hertz reference only. Support links arithmetic mass substitution, not updated full supported dynamics. Local profile not actual material/architecture selection; keep all alternatives, no cutoff or physical qualification.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);p.add_argument('--no-stop-reuse',action='store_true');p.add_argument('--verify-stop-reuse',action='store_true');p.add_argument('--stop-profile',type=Path);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    stats={}
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_integrated_link_allocations.json'),load('cad_evidence_mass_tip.json'),load('cad_webbed_spur_reference.json'),load('cad_positive_offset_spur.json'),load('cad_supported_spur_allocation.json'),load('cad_monolithic_output_reference.json'),stop_reuse=not a.no_stop_reuse,verify_stop_reuse=a.verify_stop_reuse,stop_statistics=stats)
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
    if a.stop_profile:
        a.stop_profile.parent.mkdir(parents=True,exist_ok=True)
        a.stop_profile.write_text(json.dumps(stats,indent=2,allow_nan=False)+'\n')
