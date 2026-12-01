"""Dimensioned low-overhang stock handoff; no assembly release.

Distance bounds cover only named ideal stock pairs. Interface contacts and
unknown shoulder/teeth/fasteners remain unresolved.
"""
import argparse
import itertools
import json
import math
from dataclasses import asdict,replace
from pathlib import Path
from envelope import ROOT,load_model
from domestic_axial_trade import stack_parts,geometry_report
from domestic_stock_handoff import report as regenerate_handoff,FOCUS
from elbow_web_relocation import row as annulus
from elbow_drive_interfaces import distance,span_interval,box_interval,interval_gap
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json

VERSION='alba-low-overhang-interface-v1'
TARGET_MM=3.
FOCUS_WIDTH=44.
FOCUS_SHIFT=-3.
FOCUS_FORE=31.

def radial_gap(a,b):
    return interval_gap((a['ri'],a['ro']),(b['ri'],b['ro']))

def axial_gap(a,b):
    return interval_gap((a['z0'],a['z1']),(b['z0'],b['z1']))

def row(a,b,lower,method,relation,witness=None):
    return dict(pair=[a,b],lower_bound_mm=lower,method=method,relation=relation,
                zero_pose_distance_mm=witness,
                status=('INTENDED_INTERFACE_OPEN' if relation!='separation_required' else
                        'REPRESENTED_GAP_AT_LEAST_3MM' if lower>=TARGET_MM else
                        'REPRESENTED_TARGET_VIOLATION_AT_ZERO' if witness is not None and witness<TARGET_MM else
                        'REPRESENTED_GAP_UNPROVEN'))

def evaluate(m,h,g,web,seed):
    k=h['design_key'];z=k['fore_z_mm'];E=m.arm.L1*1000
    ext=h['adapter_extension'];name=ext['terminal_adapter']
    stations=[annulus(a) for a in web['stations']]
    a,=[x for x in stations if x.name==name]
    extended=replace(a,z1=z)
    stations=[extended if x.name==name else x for x in stations]
    boxes=[dict(b,box_mm=ext['shifted_bridge_box_mm']) if b['name']=='fore_bridge' else b for b in seed['attachment_boxes']]
    bridge,=[b for b in boxes if b['name']=='fore_bridge']
    bi=box_interval(bridge,E)
    parts=stack_parts(m,0.,0.,g['j1_center_mm'],FOCUS_WIDTH/2,FOCUS_SHIFT,FOCUS_SHIFT,z)
    # New extension against all external proxy parts. A coaxial annulus is
    # invariant about the elbow; relative radial intervals of upper/fore
    # capsules and remote drive are invariant under their respective rotations.
    ar=asdict(extended);checks=[]
    for p in parts:
        if p.name=='remote_elbow_flange':
            # Coarse disk intentionally overlaps the actual station population:
            # no double-counted clearance claim.
            continue
        pi=span_interval(p,E)
        if p.group in ('primary1','primary2','motor1','motor2'):
            lower=axial_gap(ar,pi);method='axial only';witness=None
        else:
            lower=distance(ar,pi)['distance_mm'];method='coaxial radial/axial interval';witness=lower
        checks.append(row(name,p.name,lower,method,'separation_required',witness))
    for b in boxes:
        v=box_interval(b,E);gap=distance(ar,v)['distance_mm']
        relation='adapter_bridge_face_open' if b['name']=='fore_bridge' else 'separation_required'
        checks.append(row(name,b['name'],gap,'coaxial radial/axial interval',relation,gap))
    # Shifted bridge against every station, wrap and external proxy. Distances
    # to coaxial annuli are exact for ideal connected rectangular footprints.
    for a in stations+[annulus(web['wrap'])]:
        ai=asdict(a);gap=distance(ai,bi)['distance_mm']
        relation='adapter_bridge_face_open' if a.name==name else 'separation_required'
        checks.append(row('fore_bridge',a.name,gap,'coaxial radial/axial interval',relation,gap))
    # For rotating bridge vs non-coaxial external parts, combine invariant
    # radial intervals about elbow with invariant axial gap; only fixed base
    # parts use axial alone. Overlapping conservative capsules are not a
    # witness of collision between real rectangular stock and other parts.
    for p in parts:
        if p.name=='remote_elbow_flange':continue
        pi=span_interval(p,E)
        relation='fore_tube_join_open' if p.group=='fore' else 'separation_required'
        if p.group in ('primary1','primary2','motor1','motor2'):
            lower=axial_gap(bi,pi);method='axial only'
        else:
            lower=math.hypot(radial_gap(bi,pi),axial_gap(bi,pi));method='invariant radial/axial interval lower bound'
        checks.append(row('fore_bridge',p.name,lower,method,relation))
    for b in boxes:
        if b['name']=='fore_bridge':continue
        v=box_interval(b,E)
        checks.append(row('fore_bridge',b['name'],math.hypot(radial_gap(bi,v),axial_gap(bi,v)),
            'invariant radial/axial interval lower bound','separation_required'))
    # Report named ideal join dimensions without inferring bolts or joint strength.
    fore_tubes=[p for p in parts if p.group=='fore']
    x0,x1,y0,y1,z0,z1=bridge['box_mm']
    joins=[dict(tube=p.name,centerline_start_x_mm=p.a[0]-E,
                bridge_end_x_mm=x1,bridge_tube_axial_overlap_mm=min(z1,p.z+p.half)-max(z0,p.z-p.half),
                bridge_tube_lateral_overlap_mm=min(y1,p.a[1]+p.r)-max(y0,p.a[1]-p.r),
                actual_insert_bond_or_fastener_verified=False) for p in fore_tubes]
    separation=[x for x in checks if x['relation']=='separation_required']
    unresolved=[x for x in separation if x['status']!='REPRESENTED_GAP_AT_LEAST_3MM']
    # Adapter/bridge pair appears in both direction-specific inventories.
    return dict(case_id=h['case_id'],design_key=k,bearing=h['bearing'],
        parent_stock_screen_pass=h['passes_partial_stock_screen'],
        dimensioned_stock=dict(extended_adapter=ar,shifted_bridge=bridge,annular_stations=[asdict(a) for a in stations],
            belt_wrap=web['wrap'],belt_force_lane_mm=0.,shoulder_stock=None),
        fore_tube_join_hypotheses=joins,checks=checks,separation_pair_count=len(separation),
        unresolved_separation_pair_count=len(unresolved),unresolved_separation_pairs=unresolved,
        minimum_separation_lower_bound_mm=min(x['lower_bound_mm'] for x in separation),
        all_represented_separation_targets_met=not unresolved,
        mass_kg=h['total_allocated_mass_kg'],ideal_adapter_compliance_ratio=ext['ideal_adapter_torsional_compliance_ratio'],
        benchmarks=h['benchmarks'],actual_shoulder_stack=None,actual_belt_tracking=None,
        actual_joint_strength=None,actual_stiffness=None,actual_manufacturing_cost_jpy=None,
        actual_qualified=False,physical_gates='OPEN')

def report(handoff,axial,web,seed,m):
    canonical=geometry_report()
    _compare(canonical,{k:v for k,v in axial.items() if k!='support_load_trade'},'axial geometry')
    by={x['case_id']:x for x in web['cases']};seeds={x['concept_id']:x for x in seed['candidates']}
    gb={(x['candidate_id'],x['remote_end_full_width_mm'],x['shoulder_proxy_center_z_mm'],x['elbow_proxy_center_z_mm']):x for x in canonical['cases']}
    out=[]
    for h in handoff['cases']:
        k=h['design_key']
        if (k['candidate_id'] not in FOCUS or k['width_mm']!=FOCUS_WIDTH or
            k['shoulder_z_mm']!=FOCUS_SHIFT or k['elbow_z_mm']!=FOCUS_SHIFT):continue
        g=gb[k['candidate_id'],k['width_mm'],k['shoulder_z_mm'],k['elbow_z_mm']]
        parent=by[k['parent_case_id']]
        if k['fore_z_mm']!=FOCUS_FORE or k['fore_z_mm']!=g['adjusted']['fore_z_mm'] or k['request_id']!=g['request_id']:
            raise ValueError('low-overhang identity mismatch')
        # Resolve the seed through the verified distal/bearing relation at CLI.
        seed_id=h['parent_concept_id']
        out.append(evaluate(m,h,g,parent,seeds[seed_id]))
    if len(out)!=12 or len({x['case_id'] for x in out})!=12:raise ValueError('focus population changed')
    return dict(study_version=VERSION,scope='LOW_OVERHANG_IDEAL_STOCK_INTERFACES_ONLY_OPEN',
        handoff_sha256=digest(handoff),case_count=len(out),cases=out,
        all_represented_separation_targets_met_count=sum(x['all_represented_separation_targets_met'] for x in out),
        actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results')
    p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    axial=load('cad_domestic_axial_trade.json');web=load('cad_elbow_web_relocation.json')
    seed=load('cad_integrated_elbow.json');m=load_model(ROOT/'config/nominal.toml')
    h=load('cad_domestic_stock_handoff.json')
    canonical=regenerate_handoff(axial,load('cad_elbow_bearing_reactions.json'),load('cad_elbow_distal_loads.json'),web,seed,m)
    _compare(canonical,h,'stock handoff')
    a.report.write_text(json.dumps(report(h,axial,web,seed,m),indent=2,allow_nan=False)+'\n')
