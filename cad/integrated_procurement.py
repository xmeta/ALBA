"""Candidate-specific partial purchase evidence; never a full cost estimate."""
import argparse
import collections
import itertools
import json
import math
import sys
from pathlib import Path
from envelope import ROOT
sys.path.insert(0,str(ROOT/'optimization'))
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from coupled_support_lanes import unique_map
from integrated_link_allocations import STOCK
from integrated_pareto import profile_result
from harmonized_mechanical_front import OBJECTIVES

SKUS={'RE2008UUC0':[20,36,8],'RE2508UUC0':[25,41,8],
      '61903-2RS1':[17,30,7],'61908-2RS1':[40,62,12],
      'CPFT2018RC':[20,18,1000],'CPFT1816RC':[18,16,1000]}
BASE_UNPRICED=('shoulder shaft, sleeve and seats machining','upper and fore shear webs and laminate process',
    'all other joint attachment stock, machining, bonding, fasteners and retention',
    'base drive, motor, power, control and electronics','balancer and holding brakes',
    'encoder, cables, harness, guards and interfaces','base frame, tooling, assembly, inspection and shipping')
DRIVE_UNPRICED={'belt':('belt and compatible sprockets, tensioning, drive retention',),
    'cable':('actual cable, end fittings, drums, anchors, adjustment and retention',),
    'direct':('actual elbow motor/drive, rotor and stator mounting, cooling and brake',)}

def observations(src):
    if src['schema']!='alba-integrated-procurement-observations-v1' or src['basis']!=dict(region='JP',currency='JPY',tax='included',shipping='excluded_unknown',lot_robots=1,price_kind='public_listing_reference_not_quote'):
        raise ValueError('price basis')
    obs=unique_map(src['observations'],lambda x:x['sku'],6)
    unique_map(src['observations'],lambda x:x['id'],6)
    if set(obs)!=set(SKUS):raise ValueError('SKU population')
    for k,v in obs.items():
        if v['dimensions_mm']!=SKUS[k] or type(v['package_qty']) is not int or v['package_qty']<=0 or type(v['price_JPY']) is not int or v['price_JPY']<=0 or not v['url'].startswith('https://') or v['status'] not in ('UNKNOWN','DELIVERY_RESTRICTED','OUT_OF_STOCK_LISTED'):raise ValueError('invalid price observation '+k)
    if src['actual_quotes'] is not None:raise ValueError('not a quote')
    return obs

def line(obs,sku,qty,role,identities,cut_mm=None):
    o=obs[sku]
    if type(qty) is not int or qty<=0:raise ValueError('quantity')
    n=(qty+o['package_qty']-1)//o['package_qty']
    return dict(role=role,sku=sku,quantity_required=qty,package_qty=o['package_qty'],packages=n,
        package_price_JPY=o['price_JPY'],purchase_reference_JPY=n*o['price_JPY'],
        observation_id=o['id'],availability=o['status'],represented_ids=identities,
        cut_length_mm=cut_mm,actual_procurement_verified=False,actual_installed_cost_JPY=None)

def report(front,belt,cable,direct,integrated,coupled,price):
    if front['study_version']!='alba-harmonized-mechanical-front-v1' or any(front[k]!=digest(v) for k,v in (('belt_sha256',belt),('cable_sha256',cable),('direct_sha256',direct),('integrated_sha256',integrated))) or belt['coupled_sha256']!=digest(coupled):raise ValueError('lineage')
    obs=observations(price)
    gs=unique_map([x for x in integrated['cases'] if x['architecture']=='cross' and x['design_id']!='control'],lambda x:(x['case_id'],x['design_id']),12)
    stocks=unique_map(coupled['stocks'],lambda x:tuple(x['stock_key']),72)
    stock=stocks[STOCK]
    bearings=[r for r in stock['rows'] if r['owner']=='bearing']
    counts=collections.Counter(r['sku'] for r in bearings)
    if counts!={'61903-2RS1':2,'61908-2RS1':2}:raise ValueError('shoulder bearing identities')
    pp=unique_map(belt['cases'],lambda x:(x['case_id'],x['design_id'],x['scenario']),72)
    cc=unique_map(cable['cases'],lambda x:(x['case_id'],x['design_id'],x['diameter_mm'],x['shell_wall_mm']),96)
    dd=unique_map([x for x in direct['cases'] if x['kind']=='relative'],lambda x:(x['case_id'],x['design_id'],x['package']['active_package_mass_kg'],x['package']['rotor_mass_fraction'],x['package']['outer_radius_mm']),144)
    sources={'belt':pp,'cable':cc,'direct':dd}
    fc=unique_map(front['candidates'],lambda x:(x['kind'],tuple(x['source_identity'])),312)
    if set(fc)!={(k,i) for k,v in sources.items() for i in v}:raise ValueError('population')
    out=[];rank_rows=[]
    for (kind,key),c in sorted(fc.items()):
        src=sources[kind][key];p=pp[key] if kind=='belt' else pp[*key[:2],'G_tip_compact']
        geo=gs[key[:2]]['geometry']
        rows=src['updated_mass_ledger'] if kind=='cable' else src['mass_ledger']
        by=unique_map(rows,lambda r:(r['owner'],r['name']),len(rows))
        ring=next(a for a in geo['revised_elbow_annular_stations'] if a['name']=='ring_catalogue')
        dim=[2*ring['ri'],2*ring['ro'],ring['z1']-ring['z0']]
        sku=next(k for k in ('RE2008UUC0','RE2508UUC0') if SKUS[k]==dim)
        elbow_ids=[('upper','ring_catalogue_upper'),('fore','ring_catalogue_fore')]
        _compare(sum(by[k]['mass_kg'] for k in elbow_ids),.04 if sku=='RE2008UUC0' else .05,'elbow bearing mass')
        # Two tube segments cut from one 1m blank for each link.
        # Allowance 3mm per cut is bookkeeping only, not a process plan.
        tube_ids=[('upper','two trimmed tubes'),('fore','two trimmed tubes')]
        cut=[geo['upper_tube_span_mm'],140.]
        if any(not 0<x or 2*(x+3)>1000 for x in cut):raise ValueError('blank length')
        lines=[line(obs,sku,1,'elbow bearing',[list(k) for k in elbow_ids])]
        for s in sorted(counts):
            lines.append(line(obs,s,counts[s],'shoulder bearings',[r['name'] for r in bearings if r['sku']==s]))
        for k,s,L in zip(tube_ids,('CPFT2018RC','CPFT1816RC'),cut):
            lines.append(line(obs,s,1,k[0]+' tube blank',[list(k)],L))
        total=sum(x['purchase_reference_JPY'] for x in lines)
        mapped=set(elbow_ids+tube_ids)
        priced_mass=sum(by[k]['mass_kg'] for k in mapped)
        moving_mass=sum(r['mass_kg'] for r in rows)
        _compare(moving_mass,c['metrics']['moving_allocation_kg'],'moving mass')
        missing=[dict(owner=k[0],name=k[1],allocated_mass_kg=r['mass_kg'],actual_price_JPY=None) for k,r in sorted(by.items()) if k not in mapped]
        _compare(priced_mass+sum(r['allocated_mass_kg'] for r in missing),moving_mass,'coverage')
        rec=p['reconciliation']
        represented=rec['stationary_stock_kg']+rec['coaxial_rotating_stock_kg']
        _compare(represented,stock['summary']['represented_mass_kg'],'shoulder stock mass')
        out.append(dict(id=c['id'],kind=kind,source_identity=list(key),purchase_lines=lines,
            listed_partial_purchase_JPY=total,priced_purchase_line_count=len(lines),
            represented_priced_moving_mass_kg=priced_mass,unpriced_moving_rows=missing,
            represented_unpriced_moving_mass_kg=sum(r['allocated_mass_kg'] for r in missing),
            moving_allocation_kg=moving_mass,represented_shoulder_stock_kg=represented,
            represented_moving_plus_shoulder_subtotal_kg=moving_mass+represented,
            other_unpriced_functions=list(BASE_UNPRICED+DRIVE_UNPRICED[kind]),
            all_listed_items_available_verified=False,actual_complete_cost_JPY=None,
            actual_complete_installed_mass_kg=None,actual_complete_BOM=None,actual_qualified=False))
        rank_rows.append(dict(c,metrics=dict(c['metrics'],listed_partial_purchase_JPY=total)))
    profile=profile_result('partial_purchase_reference',{**OBJECTIVES,'listed_partial_purchase_JPY':'min'},(),
        'Same five common purchase line roles for every candidate; excludes all other costs. Not a total cost front.',rank_rows)
    return dict(study_version='alba-integrated-procurement-v1',front_sha256=digest(front),price_sha256=digest(price),coupled_sha256=digest(coupled),
        basis=price['basis'],observed_date=price['observed_date'],observations=price['observations'],
        alternative_observations=price['alternatives'],observation_history=price['observation_history'],candidate_count=len(out),purchase_line_count=sum(len(x['purchase_lines']) for x in out),
        cases=out,partial_profile=profile,full_cost_front_ids=[],actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Listing arithmetic only; not quotes or procurement-ready BOM. Upper tube listed out of stock, restricted bearing delivery, older or indexed observations. Generic cross bearing suffix and laminate suitability remain OPEN.',
            'Full blank purchases, no prorating offcuts or per-ring half mass pricing. Shoulder stock shown separately from moving allocations; potential legacy carrier duplication and other missing base parts remain unresolved. Represented subtotal is not installed system mass.',
            'Unpriced rows and functions explicitly unknown. No fabricated labor, shipping, material or drive cost, no actual total-cost dominance or physical qualification.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load('cad_harmonized_mechanical_front.json'),load('cad_evidence_mass_tip.json'),load('cad_tendon_drive_concept.json'),load('cad_direct_drive_reference.json'),load('cad_integrated_link_allocations.json'),load('cad_coupled_support_lanes.json'),read_json(ROOT/'bom/integrated_procurement_observations.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
