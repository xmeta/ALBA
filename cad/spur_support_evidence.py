"""Catalogue-linked support cartridge and face-load diagnostics for positive spur.

No actual bearing selection, capacity, fatigue life, mount or joint design.
The new stock mass subtotal is NOT substituted in prior dynamic demands.
"""
import argparse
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
from positive_offset_spur import refined_inventory
from spur_supported_packaging import annular,pair,pair_box
from harmonized_mechanical_front import canonical_boxes

OUTER_DIAMETERS=(32.,36.)
MU=(.1,.2,.3)
AL_DENSITY=2810.
STEEL_DENSITY=7850.

def observations(src):
    if src['schema']!='alba-spur-support-catalogue-v1' or src['observed_date']!='2026-12-03':raise ValueError('observation snapshot')
    o=src['manufacturer'];r=src['retailer']
    expected=dict(name='NSK',sku='6001DDU',dimensions_mm=[12,28,8],mass_kg=.022,basic_dynamic_radial_rating_N=5600,
        basic_static_radial_rating_N=2370,grease_limiting_speed_rpm=18000,shaft_abutment_diameter_min_mm=14,
        shaft_abutment_diameter_max_mm=15.5,housing_abutment_diameter_max_mm=26,abutment_fillet_max_mm=.3,
        bearing_chamfer_min_mm=.3,radial_clearance='CN',seal='DDU',actual_stock=None)
    for k,v in expected.items():_compare(v,o[k],'manufacturer '+k)
    if r['sku']!=o['sku'] or r['package_units']!=1 or r['minimum_order_units']!=3 or r['unit_price_JPY_tax_included']!=419 or r['actual_quote'] is not None or r['availability']!='UNAVAILABLE_TEXT_PRESENT_CHECKOUT_UNVERIFIED' or src['actual_installed_capacity'] is not None or src['actual_landed_cost_JPY'] is not None:raise ValueError('retail scope')
    if r['reported_manufacturer_suggested_price_JPY_ex_tax']!=900 or r['suggested_price_source_kind']!='retailer_reported_manufacturer_suggested_price' or 'standard_price_JPY_ex_tax' in o or r['business_only'] is not True or (r['listed_dynamic_radial_rating_N'],r['listed_static_radial_rating_N'])!=(5100,2390):raise ValueError('price and rating provenance')
    if tuple(x.get('source_kind') for x in (o,))!=('manufacturer_product_page',) or o['url']!='https://www.nsk.com/jp-ja/engineering/products/bearings/ball-bearings/deep-groove-ball-bearings/single-row-deep-groove-ball-bearings/6001ddu-apn.html' or r['url']!='https://www.kaunet.com/kaunet/goods/A0N30586/':raise ValueError('source URL')
    return o,r

def stock(a,rho):
    ri=a['ri_mm'];ro=a['ro_mm'];L=a['z_mm'][1]-a['z_mm'][0]
    M=math.pi*(ro**2-ri**2)*L*rho*1e-9
    return dict(envelope=a,density_kg_m3=rho,length_mm=L,mass_kg=M,polar_inertia_kgm2=M*(ri**2+ro**2)/2e6)

def cartridge(p,o,OD):
    if type(OD) not in (int,float) or OD not in OUTER_DIAMETERS or p['motor_side']!=1:raise ValueError('cartridge scope')
    _,_,_,near,far,_=p['pieces'];xy=near['xy']
    if any((b['ri_mm']*2,b['ro_mm']*2,b['z_mm'][1]-b['z_mm'][0])!=tuple(o['dimensions_mm']) for b in (near,far)) or xy!=far['xy']:raise ValueError('bearing envelope')
    z0,z1=near['z_mm'];z2,z3=far['z_mm']
    if z1>=z2:raise ValueError('bearing spacing')
    # Sleeve and central abutment ring are disjoint in volume. Spacer
    # contacts inner ring faces nominally; actual fit and preload unknown.
    parts=[stock(annular('cartridge_outer_sleeve',xy,14.,OD/2,(z0,z3),'upper'),AL_DENSITY),
           stock(annular('cartridge_outer_spacer',xy,13.,14.,(z1,z2),'upper'),AL_DENSITY),
           stock(annular('shaft_inner_spacer',xy,6.,7.25,(z1,z2),'spin'),STEEL_DENSITY)]
    return dict(outer_diameter_mm=OD,inner_abutment_diameter_mm=14.5,outer_abutment_opening_mm=26.,
        central_gap_mm=z2-z1,stock_parts=parts,bearing_quantity=2,bearing_catalogue_pair_mass_kg=2*o['mass_kg'],
        represented_new_stock_mass_kg=sum(x['mass_kg'] for x in parts)+2*o['mass_kg'],
        abutment_diameter_reference_met=o['shaft_abutment_diameter_min_mm']<=14.5<=o['shaft_abutment_diameter_max_mm'] and 26.<=o['housing_abutment_diameter_max_mm'],
        actual_abutment_fillet=None,actual_bearing_ring_mass_split=None,actual_preload=None,actual_mount=None,actual_axial_retention=None)

def local_check(inv,layout,c):
    p=layout['placement'];ext=layout['extension']['envelope'];checks=[]
    pieces=[x['envelope'] for x in c['stock_parts']]
    for i,a in enumerate(pieces):
        for b in inv['annuli']+inv['swept_fore_envelopes']+p['pieces']+[ext]+pieces[:i]:
            checks.append(dict(pair=[a['name'],b['name']],signed_gap_mm=pair(a,b)))
        for b in inv['fixed_boxes']:
            checks.append(dict(pair=[a['name'],b['name']],signed_gap_mm=pair_box(a,b['box_mm'])))
    neg=[x for x in checks if x['signed_gap_mm']<-1e-9]
    return dict(checks=checks,negative_pairs=neg,contact_pairs=[x for x in checks if abs(x['signed_gap_mm'])<=1e-9],
        nonnegative_represented_envelopes=layout['screen']['nonnegative_represented_envelopes'] and not neg,actual_full_clearance=None)

def radial_reference(load,o,speed):
    if type(load) not in (int,float) or not math.isfinite(load) or load<=0 or not math.isfinite(speed) or speed<0:raise ValueError('radial reference')
    C=o['basic_dynamic_radial_rating_N'];C0=o['basic_static_radial_rating_N']
    return dict(assumed_pure_radial_constant_load_N=load,static_rating_to_radial_load_ratio=C0/load,
        hypothetical_constant_radial_L10_million_revolutions=(C/load)**3,
        stop_relative_speed_triangle_rpm=speed,grease_limiting_speed_to_stop_triangle_ratio=o['grease_limiting_speed_rpm']/speed if speed else None,
        actual_equivalent_load=None,actual_static_safety_factor=None,actual_life_hours=None,actual_oscillation_life=None,actual_capacity=None)

def face_reference(ext,T):
    a=ext['envelope'];ri=a['ri_mm'];ro=a['ro_mm']
    if type(T) not in (int,float) or not math.isfinite(T) or T<=0 or not 0<ri<ro:raise ValueError('face reference')
    A=math.pi*(ro**2-ri**2);r=(2/3)*(ro**3-ri**3)/(ro**2-ri**2)
    # Uniform pressure, pure torque, no separating or bending load. Both
    # faces in series carry T; preload is per face, not a bolt specification.
    return dict(output_torque_triangle_Nm=T,annular_area_mm2=A,effective_radius_uniform_pressure_mm=r,
        necessary_peak_tangential_traction_lower_bound_MPa=1000*T/(A*r),
        assumed_uniform_pressure_friction_cases=[dict(assumed_mu=mu,clamp_force_per_face_N=1000*T/(mu*r),
            uniform_pressure_MPa=1000*T/(mu*r*A)) for mu in MU],
        actual_fastener_preload=None,actual_friction_coefficient=None,actual_joint_capacity=None,actual_joint_stiffness=None)

def procurement(o,r):
    out=[]
    for lot in (1,10):
        need=2*lot;qty=max(need,r['minimum_order_units'])
        out.append(dict(robot_lot=lot,required_bearings=need,retailer_reported_suggested_subtotal_JPY_ex_tax=need*r['reported_manufacturer_suggested_price_JPY_ex_tax'],
            unavailable_retail_hypothetical_quantity=qty,unavailable_retail_hypothetical_subtotal_JPY_tax_included=qty*r['unit_price_JPY_tax_included'],
            actual_orderable_quote_JPY=None,actual_shipping_JPY=None,actual_landed_cost_JPY=None))
    return out

def report(integrated,offset,parent,src):
    ih=digest(integrated);oh=digest(offset);sh=digest(src)
    if offset['study_version']!='alba-positive-offset-spur-v1' or offset['integrated_sha256']!=ih or offset['parent_sha256']!=digest(parent):raise ValueError('lineage')
    o,r=observations(src)
    gs=unique_map([x for x in integrated['cases'] if x['architecture']=='cross' and x['design_id']!='control'],lambda x:(x['case_id'],x['design_id']),12)
    ls=unique_map(offset['layouts'],lambda x:tuple(x['source_identity']),288)
    cs=unique_map(offset['cases'],lambda x:tuple(x['source_identity']),864)
    if {tuple(x['layout_identity']) for x in cs.values()}!=set(ls) or {k[:2] for k in ls}!=set(gs):raise ValueError('population')
    pp=unique_map([x for x in parent['cases'] if x['scenario']=='G_tip_compact'],lambda x:(x['case_id'],x['design_id']),12)
    if set(pp)!=set(gs):raise ValueError('motion population')
    speed_boxes={k:max((b for b in canonical_boxes(v) if b['kind']=='stop'),key=lambda b:sum(b['V'])) for k,v in pp.items()}
    inv={k:refined_inventory(v) for k,v in gs.items()}
    layouts={};out=[]
    for k,l in sorted(ls.items()):
        for OD in OUTER_DIAMETERS:
            c=cartridge(l['placement'],o,OD)
            layouts[(*k,OD)]=dict(source_identity=list((*k,OD)),cartridge=c,screen=local_check(inv[k[:2]],l,c))
    for k,x in sorted(cs.items()):
        lk=tuple(x['layout_identity']);l=ls[lk];p=l['placement']
        if lk!=(*k[:-2],k[-1]):raise ValueError('layout identity')
        v=x['support_reference'];T=x['mesh_reference']['output_torque_triangle_Nm']
        N=k[3]
        witness=speed_boxes[k[:2]]
        speed=N*sum(witness['V'])*30/math.pi
        near=radial_reference(v['near_signed_reaction_N'],o,speed)
        far=radial_reference(abs(v['far_signed_reaction_N']),o,speed)
        face=face_reference(l['extension'],T)
        for OD in OUTER_DIAMETERS:
            row=layouts[(*lk,OD)]
            M=row['cartridge']['represented_new_stock_mass_kg']
            out.append(dict(source_identity=list((*k,OD)),parent_candidate_id=x['id'],layout_identity=row['source_identity'],
                parent_scalar_reference_met=x['scalar_reference_met'],stop_speed_witness=witness,bearing_references=dict(near=near,far=far),face_reference=face,
                added_support_stock_reference_kg=M,parent_moving_allocation_kg=x['metrics']['moving_allocation_kg'],
                arithmetic_partial_mass_kg=x['metrics']['moving_allocation_kg']+M,
                actual_mass_ownership_reconciled=False,actual_installed_mass_kg=None,actual_complete_BOM=None,
                actual_complete_cost_JPY=None,actual_qualified=False))
    return dict(study_version='alba-spur-support-evidence-v1',integrated_sha256=ih,offset_sha256=oh,observation_sha256=sh,parent_sha256=digest(parent),
        observations=src,geometry_count=len(layouts),case_count=len(out),
        nonnegative_local_geometry_count=sum(x['screen']['nonnegative_represented_envelopes'] for x in layouts.values()),
        purchase_references=procurement(o,r),layouts=[layouts[k] for k in sorted(layouts)],cases=out,
        actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',mass_reference_is_exclusion=False,
        limitations=['Catalogue 6001DDU matches nominal envelope, not selected bearing. Manufacturer ratings used; unavailable retailer listing has conflicting ratings and minimum three, not an orderable quote.',
            'Cartridge sleeve and central abutment rings are dimensioned stock only. Both bearing outer races and inner races have nominal face interfaces; fillets, axial retention, preload, fits, mount to upper link, shaft-to-rotor and actual bearing internal geometry unresolved. No clearance certificate.',
            'Radial reaction reference uses prior stop mesh force and ideal two-support statics only. Constant pure radial L10 is a hypothetical rotation reference, not oscillatory bearing life or duty-cycle prediction; no actual equivalent load, lubrication, temperature, static safety or capacity conclusion.',
            'Mass subtotal is arithmetic only; bearing ring ownership, possible allowance overlap, missing mounting/retention and updated dynamics unresolved. No reranking or capacity screening with stale demand. Pure torque face friction calculation is not a preload specification; no bending, separating load, bolt or surface verification. Retain all upstream cases.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load('cad_integrated_link_allocations.json'),load('cad_positive_offset_spur.json'),load('cad_evidence_mass_tip.json'),read_json(ROOT/'bom/spur_support_catalogue.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
