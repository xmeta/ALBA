"""Dimensioned annular stock takeoff and local short-shaft sensitivities.

Not manufacturing drawings, procurement, physical stiffness bounds or a release.
"""
import argparse
import itertools
import json
import math
from pathlib import Path
from bearing_architecture_handoff import report as regenerate_architecture
from envelope import ROOT,load_model
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json

VERSION='alba-stock-elastic-handoff-v1'
KAPPAS=(.5,.75,1.)
NU=(.27,.30)
P=400.
FA=100.
EXTRA_DIAMETER_MM=2.
EXTRA_LENGTH_MM=2.

def short_shaft(segment,F,nu,kappa):
    if not all(type(x) in (int,float) and math.isfinite(x) for x in (F,nu,kappa)) or not (F>=0 and 0<=nu<.5 and 0<kappa<=1):raise ValueError('invalid shear hypothesis')
    L=segment['length_mm'];A=segment['section_area_mm2'];E=segment['assumed_E_MPa']
    end=segment['end_z_mm'];root=segment['root_z_mm'];bend=segment['segment_end_deflection_upper_mm'];theta=segment['segment_rotation_upper_rad'];stress=segment['root_bending_MPa']
    if not all(type(x) in (int,float) and math.isfinite(x) for x in (L,A,E,end,root,bend,theta,stress)) or not (L>0 and A>0 and E>0 and root<end<=0 and math.isclose(L,end-root) and min(bend,theta,stress)>=0):raise ValueError('invalid segment')
    G=E/(2*(1+nu));V=2*P+F
    shear=V*L/(kappa*G*A)
    bend=segment['segment_end_deflection_upper_mm']
    theta=segment['segment_rotation_upper_rad']
    # Common virtual fore attachment axial plane z=31. Rigid continuation
    # of this segment ONLY; excludes every downstream compliance.
    projected=bend+shear+(31-segment['end_z_mm'])*theta
    return dict(poisson_ratio_hypothesis=nu,shear_factor_hypothesis=kappa,
        assumed_G_MPa=G,transverse_force_triangle_N=V,
        bending_only_end_deflection_mm=bend,section_shear_end_deflection_mm=shear,
        model_end_deflection_mm=bend+shear,model_rotation_rad=theta,
        rigid_continuation_to_z31_mm=projected,
        hypothetical_full_axial_force_normal_MPa=FA/A,
        hypothetical_bending_plus_axial_normal_MPa=segment['root_bending_MPa']+FA/A,
        actual_combined_stress_MPa=None,actual_joint_stiffness=None,actual_tcp_deflection_mm=None)

def blank(station):
    a=station;ri,ro,z0,z1,rho=(a[k] for k in ('ri','ro','z0','z1','density'))
    if not all(type(x) in (int,float) and math.isfinite(x) for x in (ri,ro,z0,z1,rho)) or not (0<=ri<ro and z0<z1 and rho>0):raise ValueError('invalid dimensioned stock')
    L=z1-z0;D=2*ro+EXTRA_DIAMETER_MM;H=L+EXTRA_LENGTH_MM
    net=math.pi*(ro**2-ri**2)*L;gross=math.pi*(D/2)**2*H
    return dict(name=a['name'],owner=a['owner'],density_hypothesis_kg_m3=rho,
        finished_envelope_OD_mm=2*ro,finished_envelope_ID_mm=2*ri,finished_envelope_length_mm=L,
        solid_blank_OD_mm=D,solid_blank_length_mm=H,nominal_annular_volume_mm3=net,
        blank_volume_mm3=gross,arithmetic_removed_volume_mm3=gross-net,
        nominal_annular_mass_kg=net*rho*1e-9,blank_mass_kg=gross*rho*1e-9,
        actual_stock_sku=None,actual_machining_minutes=None,actual_price_JPY=None)

def report(m,architecture,common,cross,light,insert,motor,prices,proc,leads):
    if motor['insert_report_sha256']!=digest(insert) or architecture['insert_parent_sha256']!=digest(insert):raise ValueError('insert parent digest mismatch')
    _compare(regenerate_architecture(m,common,cross,light,insert,prices,proc,leads),architecture,'architecture parent')
    source={('cross',x['case_id'],'cross'):x for x in cross['cases']}
    source.update({('paired',x['parent_case_id'],x['variant']):x for x in light['cases'] if x['variant'] in ('control','pockets_shaft')})
    previous={(x['architecture'],x['case_id'],x['variant']):x for x in common['cases']}
    if len(source)!=28 or len(previous)!=28:raise ValueError('architecture population')
    rows=[]
    for c in architecture['cases']:
        key=c['architecture'],c['case_id'],c['variant'];p=source[key];g=previous[key]
        stations=p['annular_stations'] if key[0]=='cross' else p['geometry']['active_annular_stations']
        ledger=p['mass_ledger'] if key[0]=='cross' else p['geometry']['revised_mass_ledger']
        by={(x['owner'],x['name']):x for x in ledger}
        if len(by)!=len(ledger):raise ValueError('duplicate ledger')
        stock=[]
        for a in stations:
            if a['density'] is None:continue
            b=blank(a)
            # Some original paired allocations aggregate adapter extension,
            # so reconcile aggregate only where the identical row exists.
            item=by.get((a['owner'],a['name']))
            b['matching_ledger_row_mass_kg']=item['mass_kg'] if item is not None else None
            b['direct_match_residual_kg']=b['nominal_annular_mass_kg']-item['mass_kg'] if item is not None else None
            b['ledger_match_status']='EXACT_DIRECT' if item is not None and math.isclose(b['direct_match_residual_kg'],0.,abs_tol=1e-12) else ('DIRECT_RESIDUAL_REQUIRES_PARTITION' if item is not None else 'NO_SAME_NAME_ROW')
            stock.append(b)
        if len({x['name'] for x in stock})!=len(stock):raise ValueError('duplicate stock identity')
        if len(stock)!=(11 if key[0]=='cross' else 13):raise ValueError('unexpected solid station population')
        exact=[b for b in stock if b['ledger_match_status']=='EXACT_DIRECT']
        unresolved=[b for b in stock if b['ledger_match_status']!='EXACT_DIRECT']
        partition=dict(exact_direct_count=len(exact),unresolved_count=len(unresolved),unresolved_station_names=[b['name'] for b in unresolved],
            unresolved_station_net_mass_kg=sum(b['nominal_annular_mass_kg'] for b in unresolved),
            unresolved_extension_allocation_kg=sum(x['mass_kg'] for x in ledger if x['name']=='terminal_adapter_extension'),
            actual_cad_union_reconciled=False)
        shoulder=[x for x in ledger if x['owner']=='upper' and x['name'] in ('upper shoulder carrier and bearings','root block/insert')]
        if len(shoulder)!=2:raise ValueError('shoulder allocation mismatch')
        sm=sum(x['mass_kg'] for x in shoulder)
        seg=c['root_segment'];F=g['worst_distal_force_N']
        # Recover OD from parent geometry, not the reported area.
        ro=g['geometry']['shaft_radii_mm'][0] if key[0]=='paired' else g['catalogue']['d']/2
        rows.append(dict(architecture=key[0],case_id=key[1],variant=key[2],bearing=c['bearing'],
            total_allocated_mass_kg=c['total_allocated_mass_kg'],common_point_met=c['common_point_met'],
            root_segment_length_over_diameter=seg['length_mm']/(2*ro),
            local_shear_sensitivities=[short_shaft(seg,F,nu,k) for nu,k in itertools.product(NU,KAPPAS)],
            station_ledger_partition=partition,annular_stock=stock,nominal_annular_stock_mass_kg=sum(x['nominal_annular_mass_kg'] for x in stock),
            hypothetical_solid_blank_mass_kg=sum(x['blank_mass_kg'] for x in stock),
            hypothetical_removed_volume_mm3=sum(x['arithmetic_removed_volume_mm3'] for x in stock),
            shoulder_allocation_rows=shoulder,shoulder_allocation_kg=sm,
            target_gap_kg=c['mass_gap_kg'],arithmetic_gap_even_if_entire_shoulder_removed_kg=c['mass_gap_kg']-sm,
            actual_shoulder_geometry=None,actual_shoulder_reducible_mass_kg=None,
            partial_purchase_JPY=c['partial_purchase_JPY'],actual_complete_BOM_cost_JPY=None,actual_qualified=False))
    if len(rows)!=28 or len({(x['architecture'],x['case_id'],x['variant']) for x in rows})!=28:raise ValueError('handoff population')
    return dict(study_version=VERSION,architecture_parent_sha256=digest(architecture),case_count=len(rows),
        shear_condition_count=6*len(rows),blank_assumptions=dict(extra_diameter_mm=EXTRA_DIAMETER_MM,extra_length_mm=EXTRA_LENGTH_MM,route='separate solid cylindrical blank per annular station; not selected stock or integrated machining'),
        cases=rows,actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Timoshenko-style local shear term with assumed nu/kappa, fixed-root constant-section model only; not a physical bound. Short L/D, 3D end effects, bearing/housing, contact, fillets, mounting, belt and bond compliance unknown.',
        'Common z31 virtual rigid continuation only, not physical TCP displacement. Axial term assumes full force through shaft; no actual load path, torsional or multiaxial failure criterion.',
        'Annular stock takeoff only, separate solid blanks and illustrative 2 mm allowances. Not CAD union, purchased blank dimensions, actual machining removal or cost; holes/teeth/fasteners/bridges and tooling unpriced.',
        'Shoulder allocation gap is arithmetic, not a deletion or design. Actual shoulder geometry, drive load paths and fit remain OPEN. No nominal change or operation.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_bearing_architecture_handoff.json'),load('cad_common_bearing_tension.json'),load('cad_cross_roller_handoff.json'),load('cad_lightweight_subset.json'),load('cad_fore_insert_trade.json'),load('cad_fore_motor_cycle.json'),read_json(ROOT/'bom/price_observations.json'),read_json(ROOT/'bom/focus_procurement_observations.json'),read_json(ROOT/'bom/cross_roller_price_leads.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
