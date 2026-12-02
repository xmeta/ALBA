"""Evidence-linked mass allocations and explicit fore tip attachment hypotheses.

No product qualification, verified belt interchangeability or actual tip capacity.
"""
import argparse
import itertools
import json
import math
import sys
from pathlib import Path
from envelope import ROOT,load_model
sys.path.insert(0,str(ROOT/'optimization'))
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from integrated_elbow import rectangle
from integrated_link_allocations import STOCK,tasks,PRIMARY
from shoulder_ownership import reconcile,inventory
from coupled_support_lanes import unique_map
from compact_nested_shoulder import evaluate
from coaxial_shoulder_screen import catalogue
from nested_shoulder import nested_catalogue
from cross_roller_handoff import belt_references
from mass_budget import ledger

MODE='additive_retained'
SCENARIOS=(('control',None,None),('S5M_reference','S5M',None),('G_reference','G',None),
           ('EX_reference','EX',None),('G_tip_compact','G',(4.,20.,6.5)),
           ('G_tip_long','G',(6.,30.,5.5)))
UNKNOWN={('upper','upper shoulder carrier and bearings'),('upper','upper harness/guards'),
         ('fore','elbow encoder/harness/guards'),('fore','tip block/insert')}

def references(m,ref,domestic,proc):
    refs=belt_references(m,ref,domestic)
    masses={x['family']:x['nominal_size_reference_mass_kg'] for x in refs}
    _compare(masses,{'S5M':.0595,'G':.06125,'EX':.05075},'reviewed mass reference')
    tube=proc['tube']
    if (tube['sku'],tube['od_mm'],tube['id_mm'],tube['stock_length_mm'],tube['approx_mass_g'])!=('CPFT1816RC',18,16,1000,81.6):raise ValueError('tube observation identity')
    return dict(belt_mass_kg=masses,belt_reference_rows=refs,
        tube_pair_mass_kg=tube['approx_mass_g']/1000*280/tube['stock_length_mm'],
        tube_observation=tube,actual_installed_mass_kg=None)

def tip_stock(thickness,length,bore,z):
    if (thickness,length,bore) not in ((4.,20.,6.5),(6.,30.,5.5)) or z!=33.:raise ValueError('tip scope')
    # Tool/payload reference stays at x200. Solid 12 mm long plate;
    # two integral pad footprints tile the material outside the plate.
    rows=[rectangle('tip_bridge','fore',188.,200.,-24.,24.,z-thickness/2,z+thickness/2)]
    for sign in (-1,1):
        y=15.*sign
        for tag,lo,hi in (('lower',z-9,z-thickness/2),('upper',z+thickness/2,z+9)):
            rows.append(rectangle('tip_pad_'+tag+'_'+str(sign),'fore',188.,194.,y-9,y+9,lo,hi))
        for name,ri,ro,start,end,rho in (
            ('tip_plug_root',0.,7.8,183.,188.,2810.),
            ('tip_plug_hollow',bore,7.8,188.-length,183.,2810.),
            ('tip_adhesive',7.8,8.,188.-length,188.,1200.)):
            L=end-start;mass=math.pi*(ro**2-ri**2)*L*rho*1e-9
            rows.append(dict(name=name+'_'+str(sign),owner='fore',mass_kg=mass,x_m=(start+end)/2000,
                y_m=y/1000,I_com_kgm2=mass*(L**2/12+(ro**2+ri**2)/4)/1e6,
                x_interval_mm=[start,end],axis_yz_mm=[y,z],ri_mm=ri,ro_mm=ro,density_kg_m3=rho))
    # Fore tube x48..188; original proximal plug length 30 mm.
    # Proposed tip plug and proximal insert are disjoint along x.
    return rows,dict(bridge_thickness_mm=thickness,overlap_mm=length,bore_radius_mm=bore,
        plug_wall_mm=7.8-bore,plug_minimum_area_mm2=math.pi*(7.8**2-bore**2),
        plug_minimum_bending_I_mm4=math.pi*(7.8**4-bore**4)/4,
        ideal_tube_face_contact_mm2_per_tube=math.pi*(9**2-8**2),
        proximal_distal_insert_axial_gap_mm=188.-length-78.,
        tool_reference_x_mm=200.,tool_mass_retained=True,actual_tool_interface=None,
        actual_bond_capacity=None,actual_structural_capacity=None,actual_clearance=None)

def transform(m,case,base,refs,scenario):
    label,family,tip=scenario
    old=base['mass_ledger'];by=unique_map(old,lambda x:(x['owner'],x['name']),len(old))
    canonical=unique_map(ledger(m),lambda x:(x['owner'],x['name']),len(ledger(m)))
    beltkey=('upper','remote belt incl. wrap translation');tipkey=('fore','tip block/insert')
    tubekey=('fore','two trimmed tubes')
    for k in (beltkey,tipkey,tubekey,*sorted(UNKNOWN)):
        for field in ('mass_kg','x_m','I_com_kgm2'):_compare(canonical[k][field],by[k][field],'allocation '+str(k)+' '+field)
    revised=[];changes=[];geom=None
    for row in old:
        k=(row['owner'],row['name'])
        if k==tipkey and tip:
            rows,geom=tip_stock(*tip,case['fore_z_mm'])
            revised.extend(rows)
            changes.append(dict(owner=k[0],name=k[1],old_kg=row['mass_kg'],new_kg=sum(x['mass_kg'] for x in rows),basis='dimensioned tip stock hypothesis'))
            continue
        if family and k in (beltkey,tubekey):
            kg=refs['belt_mass_kg'][family] if k==beltkey else refs['tube_pair_mass_kg']
            changes.append(dict(owner=k[0],name=k[1],old_kg=row['mass_kg'],new_kg=kg,basis='indicative catalogue belt' if k==beltkey else 'approximate listing tube'))
            row=dict(row,mass_kg=kg,I_com_kgm2=row['I_com_kgm2']*kg/row['mass_kg'])
        revised.append(dict(row))
    unique_map(revised,lambda x:(x['owner'],x['name']),len(revised))
    _compare(sum(x['mass_kg'] for x in revised),sum(x['mass_kg'] for x in old)+sum(x['new_kg']-x['old_kg'] for x in changes),'mass balance')
    return dict(case,mass_ledger=revised),changes,geom

def audit(rows):
    # A residual allocation is not a saving opportunity by itself.
    unknown=[dict(x,actual_part_sku=None,actual_mass_kg=None,required_evidence='dimensioned functional assembly and weighed BOM') for x in rows if (x['owner'],x['name']) in UNKNOWN]
    return dict(unresolved_function_rows=unknown,unresolved_function_allocated_kg=sum(x['mass_kg'] for x in unknown),
        largest_rows=sorted(rows,key=lambda x:(-x['mass_kg'],x['owner'],x['name']))[:10],actual_complete_BOM=None)

def report(m,integrated,pockets,ownership,coupled,ref,domestic,proc,e,leads):
    if pockets['integrated_sha256']!=digest(integrated) or pockets['ownership_sha256']!=digest(ownership) or pockets['coupled_sha256']!=digest(coupled) or ownership['integrated_sha256']!=digest(integrated) or ownership['coupled_sha256']!=digest(coupled):raise ValueError('lineage')
    refs=references(m,ref,domestic,proc)
    stock=unique_map(coupled['stocks'],lambda x:tuple(x['stock_key']),72)[STOCK]
    inv=inventory(stock,.5);_compare(inv,ownership['bearing_fraction_sensitivities'][1],'stock')
    focus=unique_map([x for x in integrated['cases'] if x['architecture']=='cross' and x['design_id']!='control'],lambda x:(x['case_id'],x['design_id']),12)
    parents=unique_map(pockets['cases'],lambda x:(x['case_id'],x['design_id']),12)
    if set(focus)!=set(parents):raise ValueError('focus identity')
    inner=catalogue(e)['61903-2RS1'];outer=nested_catalogue(leads)['61908-2RS1']
    out=[]
    for key,case in sorted(focus.items()):
        selected=unique_map(parents[key]['selected'],lambda x:x['label'],5)
        base=selected['floor_0.8']
        for scenario in SCENARIOS:
            label,family,tip=scenario
            revised,changes,geo=transform(m,case,base,refs,scenario)
            alt,rec=reconcile(m,revised,inv,MODE)
            cycles,stops,normal=tasks(alt,case['chord_mm'],case['trim_mm'])
            loads=normal+[x['root_load'] for x in stops]
            F=max(x['planar_moving_mass_force_triangle_N'] for x in loads)
            Q1=max(x['gross_first_absolute_generalized_torque_triangle_Nm'] for x in loads)
            Q2=max(x['gross_second_absolute_generalized_torque_triangle_Nm'] for x in loads)
            a,b=stock['rows'][:2]
            demands=[dict(primary_reaction_reference_N=P,**evaluate(a,b,stock['material_sections'],-125.,-151.,inner,outer,P,F,Q1,Q2,(-94.,-36.75))) for P in PRIMARY]
            if label=='control':
                for actual,field in ((rec,'reconciliation'),(cycles,'cycles'),(stops,'stops'),(normal,'normal_root_loads'),(demands,'shoulder_demands')):_compare(actual,base[field],'control '+field)
            out.append(dict(case_id=key[0],design_id=key[1],scenario=label,belt_mass_family=family,
                allocation_changes=changes,tip_geometry=geo,mass_ledger=revised['mass_ledger'],audit=audit(revised['mass_ledger']),
                reconciliation=rec,target_gap_kg=rec['moving_link_allocation_kg']-m.arm.moving_arm_mass_target,
                cycles=cycles,stops=stops,normal_root_loads=normal,shoulder_demands=demands,
                normal_peak_all=all(x['model_sampled_peak_guard_at_min_bus'] for x in cycles),
                matched_normal_rms_all=all(x['rated_torque_rms_reference_met'] for x in cycles if x['setting_kg']==x['payload_kg']),
                stop_model_all=all(x['bounds']['sufficient_model_inequalities_met'] for x in stops),actual_qualified=False))
    return dict(study_version='alba-evidence-mass-tip-v1',integrated_sha256=digest(integrated),pocket_sha256=digest(pockets),
        ownership_sha256=digest(ownership),coupled_sha256=digest(coupled),reference_sha256=digest(ref),procurement_sha256=digest(proc),
        references=refs,case_count=len(out),normal_cycle_count=sum(len(x['cycles']) for x in out),stop_condition_count=sum(len(x['stops']) for x in out),
        shoulder_demand_count=sum(len(x['shoulder_demands']) for x in out),cases=out,actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Belt masses are indicative manufacturer unit masses at nominal 25 mm/700 mm, not installed masses, compatible SKUs or approved substitutions; same distribution and drive model. Tube approximate listing mass scaled to 280 mm, same laminate geometry and assumed inertia shape.',
            'Tip stock replaces only the old 35 g fore tip block/insert allocation in two hypotheses. Full tool mass retained, unknown fasteners/retention/tool mating/wrench, adhesive allowables, and actual geometry clearance OPEN. No claim of real load capacity.',
            'Unknown carrier and harness/encoder allocations retained. Conditional planar tasks and frozen shoulder stock; no actual full BOM/cost, physical approval or operation.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_integrated_link_allocations.json'),load('cad_pocket_section_trade.json'),load('cad_shoulder_ownership.json'),load('cad_coupled_support_lanes.json'),
        read_json(ROOT/'bom/belt_mass_reference.json'),read_json(ROOT/'config/domestic_belt_candidates.json'),read_json(ROOT/'bom/focus_procurement_observations.json'),
        read_json(ROOT/'bom/shoulder_bearing_leads.json'),read_json(ROOT/'bom/nested_bearing_leads.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
