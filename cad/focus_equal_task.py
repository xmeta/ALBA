"""Equal-task physical evidence handoff; partial price and demand only."""
import argparse
from dataclasses import replace
import itertools
import json
import math
from pathlib import Path
from uncertain_smooth_stop import bound,DIRECTIONS,POSES
from linear_stop_region import unique
from envelope import ROOT,load_model
from evidence_contract import digest
from transmission_evidence_ledger import read_json
from domestic_axial_trade import project
from fore_insert_trade import demand

VERSION='alba-focus-equal-task-v2'
TASKS=((3.,4.,.2),(5.,3.,.3))

def price_inputs(prices,procurement):
    if prices['schema_version']!='alba-price-observations-v1' or procurement['schema_version']!='alba-focus-procurement-observations-v1':raise ValueError('price schema')
    basis=prices['basis']
    if type(basis['lot_robots']) is not int:raise ValueError('lot type')
    if (basis['region'],basis['currency'],basis['tax'],basis['shipping'],basis['lot_robots'])!=('JP','JPY','included','excluded_unknown',1):raise ValueError('price basis')
    price=unique([x for x in prices['observations'] if x['manufacturer']=='SKF'],'sku')
    cat=unique(procurement['bearing_catalog_leads'],'sku')
    def positive(v):return type(v) in (int,float) and math.isfinite(v) and v>0
    def yen(v):return type(v) is int and v>=0
    if set(price)!=set(cat) or set(cat)!={'61804-2RS1','61903-2RS1'}:raise ValueError('bearing SKU mismatch')
    for sku,o in price.items():
        if type(o['package_qty']) is not int or o['package_qty']<=0 or not yen(o['package_price_JPY']) or not positive(cat[sku]['static_rating_reference_N']):raise ValueError('invalid bearing observation')
    tube=procurement['tube']
    if any(type(tube[k]) not in (int,float) for k in ('od_mm','id_mm','stock_length_mm')):raise ValueError('tube dimension type')
    if tube['sku']!='CPFT1816RC' or (tube['od_mm'],tube['id_mm'])!=(18,16) or tube['stock_length_mm']!=1000 or not positive(tube['approx_mass_g']) or not yen(tube['price_jpy_tax_included']):raise ValueError('tube observation mismatch')
    return price,cat,tube

def report(m,motor,remote,insert,smooth,prices,procurement):
    if motor['insert_report_sha256']!=digest(insert) or remote['insert_report_sha256']!=digest(insert) or smooth['motor_report_sha256']!=digest(motor):raise ValueError('parent digest mismatch')
    mm=unique(motor['cases'],'case_id');rs=unique(remote['cases'],'case_id');ins=unique(insert['cases'],'case_id')
    if len(mm)!=16 or set(mm)!=set(unique(smooth['cases'],'case_id')):raise ValueError('focus mismatch')
    price,cat,tube=price_inputs(prices,procurement);rows=[]
    for cid,c in sorted(mm.items()):
        old=ins[cid];rr=rs[cid];K=rr['cut_minimum_moment_mm3']
        if old['fore_mass_com_I']!=c['fore_mass_com_I'] or rr['fore_mass_com_I']!=c['fore_mass_com_I'] or old['design_key']!=c['design_key'] or rr['design_key']!=c['design_key'] or old['bearing']!=c['bearing'] or rr['bearing']!=c['bearing'] or not math.isfinite(K) or K<=0:raise ValueError('mass/design/bearing/cut mismatch')
        u,f=c['upper_mass_com_I'],c['fore_mass_com_I'];alt=replace(m,arm=replace(m.arm,m1=u[0],c1=u[1],I1=u[2],m2=f[0],c2=f[1],I2=f[2]))
        cases=[]
        for (p,v,T),setting,pose,ray in itertools.product(TASKS,(0.,3.,5.),POSES,DIRECTIONS):
            normal=[x for x in rr['scenarios'] if x['payload_kg']==p]
            Q=max(x['normal_bound_Nm'] for x in normal);F=max(x['normal_force_bound_N'] for x in normal)
            b=bound(alt,p,setting,1.,pose,[v*x for x in ray],T,Q,F)
            cycles=[x for x in c['cycles'] if x['payload_kg']==p and x['setting_kg']==setting]
            if len(cycles)!=12:raise ValueError('normal cycle mismatch')
            cases.append(dict(payload_kg=p,setting_kg=setting,pose_deg=list(pose),ray=list(ray),duration_s=T,
                normal_rms_reference_all=all(x['rated_torque_rms_reference_met'] for x in cycles),
                normal_peak_reference_all=all(x['model_sampled_peak_guard_at_min_bus'] for x in cycles),bounds=b))
        lo=max(x['bounds']['common_interval_N'][0] for x in cases);hi=min(x['bounds']['common_interval_N'][1] for x in cases)
        P=(lo+hi)/2 if lo<hi else None
        s,root,ro=(10.,-22.,8.5) if c['bearing']=='61903-2RS1' else (12.,-24.,10.)
        support=dict(support_z_mm=[-s,s],root_z_mm=root,shaft_radii_mm=[ro,6.])
        for x in cases:
            b=x['bounds'];F,Q=b['combined_force_bound_N'],b['combined_remote_bound_Nm']
            x['conditional_support']=project(support,F,2*P,31.) if P is not None else None
            x['conditional_insert']=demand(F,Q,30.,old['design_key']['bore_radius_mm'])
            x['conditional_cut_MPa']=1000*Q/K
        obs=price[c['bearing']];bearing_packages=math.ceil(2/obs['package_qty']);bearing_cost=bearing_packages*obs['package_price_JPY']
        # Two 140 mm forearm tubes from one listed 1 m blank. Full blank
        # purchase price, not prorated material cost. No coupon stock booked.
        tube_cost=tube['price_jpy_tax_included']
        rows.append(dict(case_id=cid,design_key=c['design_key'],upstream_design_key=old['upstream_design_key'],bearing=c['bearing'],
            allocated_arm_mass_kg=c['total_allocated_mass_kg'],mass_target_delta_kg=c['total_allocated_mass_kg']-m.arm.moving_arm_mass_target,
            fixed_common_interval_N=[lo,hi],illustrative_shared_midpoint_N=P,
            all_stop_model_inequalities_met=all(x['bounds']['sufficient_model_inequalities_met'] for x in cases),
            all_normal_peak_reference_met=all(x['normal_peak_reference_all'] for x in cases),
            all_normal_rms_reference_met=all(x['normal_rms_reference_all'] for x in cases),
            matched_normal_rms_reference_met=all(x['normal_rms_reference_all'] for x in cases if x['payload_kg']==x['setting_kg']),
            max_support_right_N=max(x['conditional_support']['right_radial_triangle_bound_N'] for x in cases) if P is not None else None,
            max_unnotched_root_MPa=max(x['conditional_support']['unnotched_root_bending_triangle_bound_MPa'] for x in cases) if P is not None else None,
            max_average_bond_shear_MPa=max(x['conditional_insert']['conditional_uniform_axial_bond_shear_MPa'] for x in cases),
            max_plug_normal_MPa=max(x['conditional_insert']['conditional_plug_axial_normal_stress_MPa'] for x in cases),
            bearing_static_catalog_reference_N=cat[c['bearing']]['static_rating_reference_N'],
            bearing_packages=bearing_packages,bearing_package_qty=obs['package_qty'],
            partial_purchase_JPY=bearing_cost+tube_cost,bearing_pair_purchase_JPY=bearing_cost,tube_blank_purchase_JPY=tube_cost,
            unpriced=['belts and sprockets','upper tubes','shaft/hub/adapter/bridge/pads/inserts','adhesive and process','motors and electronics','balancer/brakes','fasteners/guards','machining/assembly/shipping'],
            full_machine_cost_JPY=None,actual_qualified=False,cases=cases))
    # Partial nondominance only with non-null support demand and fixed task;
    # price component, mass and demands do NOT establish final Pareto rank.
    metrics=('allocated_arm_mass_kg','partial_purchase_JPY','max_unnotched_root_MPa','max_plug_normal_MPa','max_average_bond_shear_MPa')
    for x in rows:
        x['model_gate_exclusion_reasons']=[reason for reason,ok in [('STOP_INEQUALITIES',x['all_stop_model_inequalities_met']),('MATCHED_NORMAL_RMS',x['matched_normal_rms_reference_met']),('ALL_NORMAL_PEAK',x['all_normal_peak_reference_met']),('COMMON_INTERVAL',x['illustrative_shared_midpoint_N'] is not None)] if not ok]
    eligible=[x for x in rows if not x['model_gate_exclusion_reasons']]
    def dominates(a,b):return all(a[k]<=b[k] for k in metrics) and any(a[k]<b[k] for k in metrics)
    front=[x['case_id'] for x in eligible if not any(dominates(y,x) for y in eligible)]
    for x in rows:
        x['partial_dominators']=[y['case_id'] for y in eligible if x in eligible and dominates(y,x)]
    return dict(study_version=VERSION,scope='EQUAL_TASK_PARTIAL_DEMAND_AND_PRICE_ONLY_OPEN',case_count=len(rows),condition_count=sum(len(x['cases']) for x in rows),
        input_digests=dict(motor=digest(motor),remote=digest(remote),insert=digest(insert),smooth=digest(smooth),prices=digest(prices),procurement=digest(procurement)),
        tasks=[dict(payload_kg=p,nominal_ray_speed_rad_s=v,stop_duration_s=T) for p,v,T in TASKS],
        front_metrics=list(metrics),partial_model_front_ids=front,actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',cases=rows)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_fore_motor_cycle.json'),load('cad_fore_remote_envelope.json'),load('cad_fore_insert_trade.json'),load('cad_uncertain_smooth_stop.json'),read_json(ROOT/'bom/price_observations.json'),read_json(ROOT/'bom/focus_procurement_observations.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
