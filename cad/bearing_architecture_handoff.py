"""Equal-P architecture handoff: local shaft elasticity and incomplete purchase costs."""
import argparse
import json
import math
from pathlib import Path
from common_bearing_tension import report as regenerate_common
from envelope import ROOT,load_model
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from focus_equal_task import price_inputs
from linear_stop_region import unique
from fore_insert_trade import demand

VERSION='alba-bearing-architecture-handoff-v1'
P=400.
SLACK=100.
AXIAL=100.
RATIO=3.
E_MPA=200000.  # illustrative steel modulus, not a selected material

def root_segment(P,F,root,end,ro,ri,E=E_MPA):
    """Constant-section Euler-Bernoulli segment, root fixed, end <= 0.
    M(x) triangle bound = 2P*(-x)+F*(31-x), N mm.
    Only root-to-near-bearing-face portion; no bearing/support compliance.
    """
    if not all(type(v) in (int,float) and math.isfinite(v) for v in (P,F,root,end,ro,ri,E)) or not (P>=0 and F>=0 and root<end<=0 and ro>ri>=0 and E>0):raise ValueError('invalid shaft segment')
    L=end-root;I=math.pi*(ro**4-ri**4)/4;A=math.pi*(ro**2-ri**2)
    M0=-2*P*root+F*(31-root);slope=2*P+F
    theta=(M0*L-slope*L**2/2)/(E*I)
    delta=(M0*L**2/2-slope*L**3/6)/(E*I)
    return dict(root_z_mm=root,end_z_mm=end,length_mm=L,section_area_mm2=A,section_I_mm4=I,
        assumed_E_MPa=E,model_scope='FIXED_ROOT_CONSTANT_SECTION_EULER_BERNOULLI_ONLY',root_moment_Nmm=M0,root_bending_MPa=M0*ro/I,
        segment_rotation_upper_rad=theta,segment_end_deflection_upper_mm=delta,
        actual_full_joint_stiffness_Nm_rad=None,actual_tcp_deflection_mm=None)

def cross_prices(leads):
    if leads['schema_version']!='alba-cross-roller-price-leads-v1' or (leads['currency'],leads['tax'],leads['shipping'],leads['lot_robots'])!=('JPY','included','excluded_unknown',1) or type(leads['lot_robots']) is not int or leads['actual_quote'] is not None:raise ValueError('price basis')
    if leads['observed_date']!='2026-12-02':raise ValueError('price observation date')
    by=unique(leads['observations'],'bearing')
    expected={'RE 2008':('RE2008UUC0',20,36,8,3100,.04),'RE 2508':('RE2508UUC0',25,41,8,3830,.05)}
    if set(by)!=set(expected):raise ValueError('price identity')
    for k,x in by.items():
        item,dispatch=('75110926','27日以内出荷') if k=='RE 2008' else ('75110953','16日以内出荷')
        if x['seller']!='MonotaRO' or x['seller_item']!=item or x['url']!='https://www.monotaro.com/p/'+item[:4]+'/'+item[4:]+'/' or x['displayed_dispatch']!=dispatch or x['private_home_delivery'] is not False or x['shipping_surcharge_possible'] is not True or x['returnable'] is not False or x['raw_source_sha256'] is not None or x['actual_stock'] is not None:raise ValueError('listing provenance')
        if any(type(x[v]) not in (int,float) or not math.isfinite(x[v]) or x[v]<=0 for v in ('d_mm','D_mm','B_mm','C0_N','mass_kg')):raise ValueError('catalogue type')
        if tuple(x[v] for v in ('sku','d_mm','D_mm','B_mm','C0_N','mass_kg'))!=expected[k] or type(x['package_qty']) is not int or x['package_qty']!=1 or type(x['package_price_JPY']) is not int or x['package_price_JPY']<0:raise ValueError('price record')
    return by

def report(m,common,cross,light,insert,prices,proc,leads):
    _compare(regenerate_common(m,cross,light,prices,proc),common,'common report')
    cp=cross_prices(leads);skf,_,tube=price_inputs(prices,proc)
    thk=unique([x for x in prices['observations'] if x['sku']=='RE3010UUC0'],'sku')['RE3010UUC0']
    if type(thk['package_qty']) is not int or thk['package_qty']<=0 or type(thk['package_price_JPY']) is not int or thk['package_price_JPY']<0:raise ValueError('RE3010 price')
    sources={('paired',x['parent_case_id'],x['variant']):x for x in light['cases'] if x['variant'] in ('control','pockets_shaft')}
    sources.update({('cross',x['case_id'],'cross'):x for x in cross['cases']})
    ins=unique(insert['cases'],'case_id')
    rows=[]
    for c in common['cases']:
        ident=(c['architecture'],c['case_id'],c['variant']);parent=sources[ident]
        a=next(x for x in c['rows'] if (x['span_reserve_N'],x['assumed_axial_N'],x['strict_ratio_reference'])==(SLACK,AXIAL,RATIO))
        b=next(x for x in a['fixed_points'] if x['mean_N']==P)
        F=c['worst_distal_force_N'];Q=c['worst_remote_torque_Nm'];g=c['geometry'];bearing=c['bearing']
        if c['architecture']=='paired':
            root=g['root_z_mm'];end=g['support_z_mm'][0]-3.5;ro,ri=g['shaft_radii_mm']
            obs=skf[bearing];qty=2;bore=ins[c['case_id']]['design_key']['bore_radius_mm'];K=parent['geometry']['cut_minimum_moment_mm3']
        else:
            cat=c['catalogue'];root=g['root_z_mm'];end=min(0.,g['ring_z_mm']-cat['B']/2);ro=cat['d']/2;ri=ro-3
            obs=thk if bearing=='RE 3010' else cp[bearing];qty=1;bore=parent['design_key']['bore_radius_mm'];K=parent['geometry']['minimum_cut_K_mm3']
        segment=root_segment(P,F,root,end,ro,ri)
        _compare(segment['root_bending_MPa'],b['conditional_demand']['unnotched_root_bending_MPa'],'root stress')
        packages=math.ceil(qty/obs['package_qty']);price=packages*obs['package_price_JPY']
        join=demand(F,Q,30.,bore)
        rows.append(dict(architecture=ident[0],case_id=ident[1],variant=ident[2],bearing=bearing,
            total_allocated_mass_kg=c['total_allocated_mass_kg'],mass_gap_kg=c['total_allocated_mass_kg']-m.arm.moving_arm_mass_target,
            common_point_met=b['strict_interval_met'],bearing_reference_ratio=b['conditional_demand']['reference_C0_over_screen'],
            root_segment=segment,conditional_cut_MPa=Q*1000/K if K>0 else None,conditional_insert=join,
            bearing_sku_price_reference=obs['sku'],bearing_listing_url=obs['url'],bearing_packages=packages,bearing_purchase_JPY=price,
            tube_blank_purchase_JPY=tube['price_jpy_tax_included'],partial_purchase_JPY=price+tube['price_jpy_tax_included'],
            actual_machining_cost_JPY=None,full_machine_cost_JPY=None,actual_qualified=False))
    return dict(study_version=VERSION,common_parent_sha256=digest(common),insert_parent_sha256=digest(insert),price_leads_sha256=digest(leads),
        fixed_reference=dict(mean_N=P,span_reserve_N=SLACK,assumed_axial_N=AXIAL,strict_ratio_reference=RATIO),
        case_count=len(rows),passing_count=sum(x['common_point_met'] for x in rows),cases=rows,
        actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Local root segment compliance only, same illustrative steel E, fixed root and constant section. End is near bearing face clipped to z<=0; segment length differs. Not whole joint/TCP stiffness or combined axial stress.',
        'Independent worst Q and F applied simultaneously as conditional demand, not measured load distribution. Cut and bond values are not capacity.',
        'Partial purchase of bearing package(s) and one fore tube blank only. Actual SKU, supplier delivery, fit, fastening, complete machining and BOM unknown. No final Pareto ranking.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_common_bearing_tension.json'),load('cad_cross_roller_handoff.json'),load('cad_lightweight_subset.json'),load('cad_fore_insert_trade.json'),read_json(ROOT/'bom/price_observations.json'),read_json(ROOT/'bom/focus_procurement_observations.json'),read_json(ROOT/'bom/cross_roller_price_leads.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
