"""Coupled stock/interface sensitivity for selected domestic geometry leads.

No actual pulley drawings or complete collision/strength/manufacturing model.
"""
import argparse
from dataclasses import replace
from itertools import combinations
import json
import math
from pathlib import Path
from envelope import ROOT,load_model
from domestic_axial_trade import geometry_report,project,REFERENCE_FORCES
from elbow_retention import interface
from elbow_web_relocation import row as annulus,manifest as web_manifest
from elbow_distal_loads import manifest as distal_manifest
from elbow_bearing_reactions import force_bound,manifest as bearing_manifest
from system_trade import distal_box_bound
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json

VERSION='alba-domestic-stock-handoff-v2'
FOCUS=('G-J1-530','G-J1-545')

def extension(web,seed,z):
    """Lengthen only terminal fore adapter; shift identical bridge stock axially."""
    parts=[annulus(a) for a in web['stations']]
    sections=sorted((a for a in parts if a.name in ('adapter','adapter_body','adapter_relief')),key=lambda a:a.z0)
    if not sections or z<30 or sections[-1].z1!=30:raise ValueError('unsupported adapter endpoint')
    bridge,=[b for b in seed['attachment_boxes'] if b['name']=='fore_bridge']
    x0,x1,y0,y1,b0,b1=bridge['box_mm'];last=sections[-1]
    if b0!=30 or not (x0<=-last.ro and x1>=last.ro and y0<=-last.ro and y1>=last.ro):raise ValueError('unsupported bridge mating footprint')
    new=replace(last,z1=z);parts=[new if a.name==last.name else a for a in parts]
    delta=new.mass()-last.mass()
    J=lambda a:math.pi*(a.ro**4-a.ri**4)/2
    compliance=sum((a.z1-a.z0)/J(a) for a in sections)
    overlaps=[p['pair'] for a,b in combinations(parts,2) if (p:=interface(a,b))['status']=='POSITIVE_VOLUME_OVERLAP']
    cross=[p['pair'] for a,b in combinations(parts,2) if {a.owner,b.owner}=={'upper','fore'} and (p:=interface(a,b))['status']!='DISJOINT']
    # The bridge footprint contains the full annular end face; this says nothing about bolts.
    return dict(terminal_adapter=last.name,old_adapter_end_mm=last.z1,new_adapter_end_mm=z,
        old_bridge_box_mm=bridge['box_mm'],shifted_bridge_box_mm=[x0,x1,y0,y1,z,z+b1-b0],
        original_adapter_to_shifted_bridge_gap_mm=z-30,
        proposed_ideal_face_area_mm2=math.pi*(last.ro**2-last.ri**2),
        added_annular_stock_kg=delta,added_polar_inertia_about_elbow_kgm2=delta*(last.ro**2+last.ri**2)/2e6,
        ideal_adapter_torsional_compliance_ratio=1+(z-30)/J(last)/compliance,
        positive_volume_overlap_pairs=overlaps,cross_owner_contact_pairs=cross,
        actual_connection_verified=False)

def stock_fit(web,g):
    """Necessary containment of existing elbow rim/flange/wrap in shifted coarse proxy."""
    names={'rim','flange_negative','flange_positive'}
    stock=[a for a in web['stations'] if a['name'] in names]
    if {a['name'] for a in stock}!=names:raise ValueError('missing pulley stock')
    stock=stock+[web['wrap']]
    lo=min(a['z0'] for a in stock);hi=max(a['z1'] for a in stock)
    h=g['remote_end_full_width_mm']/2;z=g['elbow_proxy_center_z_mm']
    margins=[lo-(z-h),z+h-hi]
    radial=max(a['ro'] for a in stock)
    proxy_r=110/math.pi+3.6
    return dict(stock_axial_extent_mm=[lo,hi],proxy_axial_extent_mm=[z-h,z+h],
        axial_containment_margins_mm=margins,radial_containment_margin_mm=proxy_r-radial,
        existing_stock_enclosed=min(margins)>=-1e-9 and proxy_r-radial>=-1e-9,
        shoulder_stock_enclosure=None,actual_belt_tracking_verified=False)

def update_fore(m,d,extra):
    mass,x,I=d['fore_mass_com_I'];dm=extra['added_annular_stock_kg']
    new_mass=mass+dm;new_x=mass*x/new_mass
    new_I=I+mass*(x-new_x)**2+extra['added_polar_inertia_about_elbow_kgm2']+dm*new_x**2
    return replace(m,arm=replace(m.arm,m2=new_mass,c2=new_x,I2=new_I)),[new_mass,new_x,new_I]

def report(axial,bearing,distal,web,seed,m):
    # The axial trade CLI independently regenerates and verifies bearing first.
    # Match all consumed artifacts to that verified chain and exact case identities.
    canonical=geometry_report()
    _compare(canonical,{k:v for k,v in axial.items() if k!='support_load_trade'},'axial geometry')
    t=axial['support_load_trade']
    if not t['independently_regenerated_parent_checked'] or t['parent_bearing_manifest']!=bearing_manifest(bearing):
        raise ValueError('axial/bearing chain mismatch')
    if bearing['distal_manifest']!=distal_manifest(distal) or distal['parent_manifest']!=web_manifest(web) or distal['integrated_parent_sha256']!=digest(seed):
        raise ValueError('stock parent chain mismatch')
    by={c['case_id']:c for c in web['cases']};ds={c['parent_case_id']:c for c in distal['cases']}
    seeds={c['concept_id']:c for c in seed['candidates']}
    bs={(c['parent_case_id'],c['payload_kg'],c['T_s']):c for c in bearing['cases']}
    if len(by)!=len(web['cases']) or len(ds)!=len(distal['cases']) or set(by)!=set(ds) or len(bs)!=48:
        raise ValueError('stock identity population mismatch')
    selected=[d for d in ds.values() if d['parent_local_pass']]
    if len(selected)!=6:raise ValueError('local parent population changed')
    rows=[]
    for g in axial['cases']:
        if g['candidate_id'] not in FOCUS:continue
        z=g['adjusted']['fore_z_mm']
        for d in selected:
            parent=by[d['parent_case_id']];s=seeds[d['parent_concept_id']]
            if not parent['passes_local_sensitivity'] or parent['bearing']!=d['bearing'] or s['concept_id']!=d['parent_concept_id']:
                raise ValueError('stock identity mismatch')
            fit=stock_fit(parent,g);ext=extension(parent,s,z);alt,fore=update_fore(m,d,ext)
            exclusions=[]
            if not g['adjusted']['meets_proxy_target']:exclusions.append('COARSE_CLEARANCE_TARGET_NOT_MET')
            if not fit['existing_stock_enclosed']:exclusions.append('EXISTING_ELBOW_STOCK_NOT_ENCLOSED')
            if ext['positive_volume_overlap_pairs']:exclusions.append('ANNULAR_STOCK_OVERLAP')
            if ext['cross_owner_contact_pairs']:exclusions.append('ANNULAR_CROSS_OWNER_CONTACT')
            benches=[]
            for b in d['benchmarks']:
                p,T=b['payload_kg'],b['T_s'];v,a=b['velocity_bound_rad_s'],b['acceleration_bound_rad_s2']
                support=bs[d['parent_case_id'],p,T]
                F=force_bound(alt,p,v,a);torque=distal_box_bound(alt,p,v,a,a)
                old_forces={v['loads']['ideal_distal_force_box_bound_N'] for v in support['scenarios'] if v['loads'] is not None}
                if len(old_forces)!=1:raise ValueError('missing parent force')
                oldF=old_forces.pop()
                loads=[]
                for R in REFERENCE_FORCES:
                    base=project(support,oldF,R,30.);new=project(support,F,R,z)
                    loads.append(dict(independent_belt_reaction_hypothesis_N=R,conditional_loads=new,
                        change_from_parent={k:new[k]-base[k] for k in base}))
                benches.append(dict(payload_kg=p,T_s=T,ideal_distal_force_box_bound_N=F,ideal_distal_torque_box_bound_Nm=torque,
                    force_change_N=F-oldF,torque_change_Nm=torque-b['ideal_distal_box_bound_Nm'],loads=loads))
            key=dict(candidate_id=g['candidate_id'],request_id=g['request_id'],parent_case_id=d['parent_case_id'],
                     width_mm=g['remote_end_full_width_mm'],shoulder_z_mm=g['shoulder_proxy_center_z_mm'],
                     elbow_z_mm=g['elbow_proxy_center_z_mm'],fore_z_mm=z)
            rows.append(dict(case_id='stock-handoff-'+digest(key),design_key=key,bearing=d['bearing'],parent_concept_id=d['parent_concept_id'],stock_fit=fit,adapter_extension=ext,
                represented_clearance_margin_mm=g['adjusted']['continuous_lower_bound_mm']-axial['target_before_debit_mm'],
                preliminary_exclusion_reasons=exclusions,passes_partial_stock_screen=not exclusions,
                fore_mass_com_I=fore,total_allocated_mass_kg=d['total_allocated_mass_kg']+ext['added_annular_stock_kg'],
                benchmarks=benches,actual_joint_strength=None,actual_stiffness=None,actual_manufacturing_cost_jpy=None,
                actual_stack_compatible=None,physical_gates='OPEN'))
    if len(rows)!=324 or len({x['case_id'] for x in rows})!=324:raise ValueError('handoff population changed')
    return dict(study_version=VERSION,scope='COARSE_STOCK_AND_EXTENSION_HYPOTHESES_ONLY_OPEN',focus=list(FOCUS),
        axial_sha256=digest(axial),bearing_manifest=bearing_manifest(bearing),distal_manifest=distal_manifest(distal),web_manifest=web_manifest(web),
        case_count=len(rows),existing_elbow_stock_enclosed_count=sum(x['stock_fit']['existing_stock_enclosed'] for x in rows),
        exclusion_summary=[dict(reason=reason,count=sum(reason in x['preliminary_exclusion_reasons'] for x in rows)) for reason in sorted({r for x in rows for r in x['preliminary_exclusion_reasons']})],
        partial_stock_screen_pass_ids=[x['case_id'] for x in rows if x['passes_partial_stock_screen']],
        cases=rows,actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results')
    p.add_argument('--report',type=Path,required=True);a=p.parse_args();d=a.evidence_dir
    load=lambda name:read_json(d/name)
    r=report(load('cad_domestic_axial_trade.json'),load('cad_elbow_bearing_reactions.json'),load('cad_elbow_distal_loads.json'),
        load('cad_elbow_web_relocation.json'),load('cad_integrated_elbow.json'),load_model(ROOT/'config/nominal.toml'))
    a.report.write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
