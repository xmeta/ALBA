"""Continuous-material output stock alternative; no real tooth or mount qualification.

Replace the five output material allocations while retaining their exact
represented geometry. Local section demands, not actual combined stress.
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
from coupled_support_lanes import unique_map
from integrated_elbow import model_from_rows
from harmonized_mechanical_front import canonical_boxes
from spur_stop_reuse import StopPlan,StopReuse
from webbed_spur_reference import mesh_reference
from integrated_pareto import candidate,profile_result

MATERIALS={'steel_reference':(7850.,210000.,.30),'aluminum_reference':(2810.,70000.,.33)}
PARTS={'rotor_extension':2810.,'additional_fore_adapter_extension':2810.,
       'fore_bridge':2810.,'positive_fore_extension':2810.,'spur_wheel_blank':7850.}
# This scope excludes the bearing seat, retention and pad/tube interfaces.

def replace_stock(rows,material):
    rho,E,nu=MATERIALS[material]
    unique_map(rows,lambda x:(x['owner'],x['name']),len(rows))
    changed=[];out=[]
    for r in rows:
        if r['owner']=='fore' and r['name'] in PARTS:
            scale=rho/PARTS[r['name']]
            n=dict(r,mass_kg=r['mass_kg']*scale,I_com_kgm2=r['I_com_kgm2']*scale)
            changed.append(dict(name=r['name'],old_density_kg_m3=PARTS[r['name']],old_mass_kg=r['mass_kg'],
                new_mass_kg=n['mass_kg'],old_I_com_kgm2=r['I_com_kgm2'],new_I_com_kgm2=n['I_com_kgm2']))
            out.append(n)
        else:out.append(dict(r))
    if {x['name'] for x in changed}!=set(PARTS):raise ValueError('material scope')
    return out,changed

def continuous_geometry(parent,layout,wheel):
    geo=parent['geometry'];t=geo['terminal_new'];old=geo['terminal_old']
    b=geo['fore_bridge']['box_mm'];e=layout['extension']['envelope']
    z=layout['placement']['pieces'][0]['z_mm'];ri=t['ri'];ro=t['ro']
    if not (t['z0']==old['z0'] and t['ri']==old['ri']==e['ri_mm'] and t['ro']==old['ro']==e['ro_mm']==wheel['bore_radius_mm']
            and t['z1']==b[4] and b[5]==e['z_mm'][0] and e['z_mm'][0]<z[0]<z[1]==e['z_mm'][1]
            and b[0]<=-ro and b[1]>=ro and b[2]<=-ro and b[3]>=ro):raise ValueError('continuous stock geometry')
    if ro>23. or b[4:]!=[33.,39.]:raise ValueError('bridge pocket/contact scope')
    # The prior bridge pocket starts at x26, outside radius <=23.
    A=math.pi*(ro**2-ri**2);J=math.pi*(ro**4-ri**4)/2
    return dict(ri_mm=ri,ro_mm=ro,area_mm2=A,polar_section_mm4=J,
        terminal_interval_mm=[t['z0'],t['z1']],bridge_interval_mm=b[4:],
        extension_interval_mm=e['z_mm'],wheel_interval_mm=z,
        nominal_continuous_path=['rotor_extension','additional_fore_adapter_extension','fore_bridge','positive_fore_extension','spur_wheel_blank'],
        terminal_to_bridge_face_mm2=A,bridge_to_extension_face_mm2=A,
        wheel_to_extension_radial_interface_mm2=2*math.pi*ro*(z[1]-z[0]),
        actual_manufacturable_union=None,actual_bearing_seat_interface=None,actual_tooth_geometry=None)

def section_reference(g,material,T,mesh,geom):
    rho,E,nu=MATERIALS[material];G=E/(2*(1+nu))
    ri=geom['ri_mm'];ro=geom['ro_mm'];J=geom['polar_section_mm4'];I=J/2
    # Illustrative shaft-like free-section loads: apply full transverse
    # mesh resultant at gear midplane and full transmitted torsion.
    # This ignores bearing/bridge load sharing and is NOT a stress bound.
    F=mesh['normal_force_N'];z=sum(geom['wheel_interval_mm'])/2
    sections=[]
    for name,at in (('terminal_start',geom['terminal_interval_mm'][0]),('bridge_far_face',geom['bridge_interval_mm'][1])):
        L=z-at;B=F*L
        bend=B*ro/I;shear=1000*T*ro/J
        sections.append(dict(section=name,section_z_mm=at,lever_mm=L,nominal_bending_moment_Nmm=B,
            nominal_outer_fiber_bending_MPa=bend,nominal_outer_fiber_torsional_shear_MPa=shear,
            nominal_combined_von_mises_MPa=math.hypot(bend,math.sqrt(3)*shear)))
    # Pure torsion through the two tube segments only; no credit for
    # actual bridge stiffness or tooth/rim compliance.
    L=sum(b-a for a,b in (geom['terminal_interval_mm'],geom['extension_interval_mm']))
    K=G*J/(1000*L)
    rp=g['pinion']['pitch_radius_mm'];rw=g['wheel']['pitch_radius_mm'];alpha=math.pi/9
    R=rp*rw*math.sin(alpha)/(rp+rw)
    Estar=1/((1-.30**2)/210000.+(1-nu**2)/E)
    pressure=math.sqrt(F*Estar/(math.pi*g['wheel']['face_width_mm']*R))
    return dict(material_density_kg_m3=rho,assumed_E_MPa=E,assumed_poisson_ratio=nu,
        tube_segments_only_torsional_stiffness_Nm_rad=K,tube_segments_only_twist_deg=math.degrees(T/K),
        sections=sections,mixed_material_pitch_point_hertz_pressure_MPa=pressure,
        actual_material_grade=None,actual_tooth_capacity=None,actual_section_capacity=None,
        actual_structural_stiffness=None,actual_fatigue_life=None)

def report(m,integrated,parent,web,offset,supported,*,stop_reuse=True,verify_stop_reuse=False,stop_statistics=None):
    ih=digest(integrated);ph=digest(parent);wh=digest(web);oh=digest(offset);sh=digest(supported)
    if offset['study_version']!='alba-positive-offset-spur-v1' or supported['study_version']!='alba-supported-spur-allocation-v1' or any(offset[k]!=v for k,v in (('integrated_sha256',ih),('parent_sha256',ph),('web_sha256',wh))) or any(supported[k]!=v for k,v in (('offset_sha256',oh),('parent_sha256',ph),('web_sha256',wh))):raise ValueError('lineage')
    gs=unique_map([x for x in integrated['cases'] if x['architecture']=='cross' and x['design_id']!='control'],lambda x:(x['case_id'],x['design_id']),12)
    pp=unique_map([x for x in parent['cases'] if x['scenario']=='G_tip_compact'],lambda x:(x['case_id'],x['design_id']),12)
    wc=unique_map(web['cases'],lambda x:tuple(x['source_identity']),432)
    oc=unique_map(offset['cases'],lambda x:tuple(x['source_identity']),864)
    ls=unique_map(offset['layouts'],lambda x:tuple(x['source_identity']),288)
    sc=unique_map(supported['candidates'],lambda x:tuple(x['source_identity']),3456)
    if set(gs)!=set(pp) or set(oc)!={(*k,gap) for k in wc for gap in (22.,30.)} or set(sc)!={(*k,OD,f) for k in oc for OD in (32.,36.) for f in (.25,.75)}:raise ValueError('population')
    motions={k:StopPlan.build([b for b in canonical_boxes(x) if b['kind']=='stop']) for k,x in pp.items()}
    engine=StopReuse(stop_reuse,verify_stop_reuse)
    out=[]
    for k,w in sorted(wc.items()):
        x=oc[(*k,22.)];layout=ls[tuple(x['layout_identity'])];g=w['geometry']
        if x['parent_candidate_id']!=w['id'] or tuple(x['layout_identity'])!=(*k[:-1],22.):raise ValueError('offset identity')
        geo=continuous_geometry(gs[k[:2]],layout,g['wheel'])
        for material in MATERIALS:
            rows,changes=replace_stock(x['mass_ledger'],material)
            alt,u,f=model_from_rows(m,rows)
            _compare(list(u),x['upper_mass_com_I'],'upper unchanged')
            delta=sum(a['new_mass_kg']-a['old_mass_kg'] for a in changes)
            _compare(u[0]+f[0],x['metrics']['moving_allocation_kg']+delta,'mass conservation')
            # Distal load depends only on fore properties. Upper support
            # allocation and spin fraction do not affect this triangle.
            J=x['spin_polar_inertia_kgm2'];N=g['ratio']
            ss=engine.evaluate(alt,motions[k[:2]],N,J)
            wmax=max(ss,key=lambda a:a['transmitted_output_torque_triangle_Nm'])
            T=wmax['transmitted_output_torque_triangle_Nm'];mesh=mesh_reference(g,T)
            section=section_reference(g,material,T,mesh,geo)
            linked=[]
            for gap,OD,frac in itertools.product((22.,30.),(32.,36.),(.25,.75)):
                p=sc[(*k,gap,OD,frac)]
                linked.append(dict(parent_candidate_id=p['id'],source_identity=p['source_identity'],
                    arithmetic_partial_mass_kg=p['metrics']['moving_allocation_kg']+delta))
            metrics=dict(output_stock_mass_kg=sum(a['new_mass_kg'] for a in changes),
                updated_fore_allocation_kg=f[0],transmitted_output_torque_triangle_Nm=T,
                nominal_max_section_von_mises_MPa=max(a['nominal_combined_von_mises_MPa'] for a in section['sections']),
                tube_segments_only_torsional_stiffness_Nm_rad=section['tube_segments_only_torsional_stiffness_Nm_rad'],
                mixed_material_pitch_point_hertz_pressure_MPa=section['mixed_material_pitch_point_hertz_pressure_MPa'])
            q=candidate('monolithic-output',(*k,material),metrics,dict(actual_qualified=None),oh)
            out.append(dict(q,baseline_offset_id=x['id'],parent_web_id=w['id'],material=material,geometry=geo,
                changed_rows=changes,net_material_mass_change_kg=delta,fore_mass_com_I=list(f),upper_mass_com_I=list(u),
                stop_count=len(ss),stop_mesh_witness=wmax,stop_results_sha256=digest(ss),
                section_reference=section,linked_support_sensitivities=linked,
                actual_complete_BOM=None,actual_installed_mass_kg=None,actual_complete_cost_JPY=None,
                actual_joint_capacity=None,actual_full_clearance=None))
    obj={'output_stock_mass_kg':'min','updated_fore_allocation_kg':'min','transmitted_output_torque_triangle_Nm':'min',
         'nominal_max_section_von_mises_MPa':'min','tube_segments_only_torsional_stiffness_Nm_rad':'max',
         'mixed_material_pitch_point_hertz_pressure_MPa':'min'}
    # Material grade and tooth feasibility unresolved; separate cohorts,
    # no cross-material conclusion from lower modulus contact pressure.
    profiles=[profile_result('monolithic_'+mat,obj,(),'Conditional output stock and nominal section loads only.',[x for x in out if x['material']==mat]) for mat in MATERIALS]
    if stop_statistics is not None:stop_statistics.update(engine.statistics())
    return dict(study_version='alba-monolithic-output-v1',integrated_sha256=ih,parent_sha256=ph,web_sha256=wh,offset_sha256=oh,supported_sha256=sh,
        candidate_count=len(out),stop_count=sum(x['stop_count'] for x in out),linked_support_reference_count=sum(len(x['linked_support_sensitivities']) for x in out),
        candidates=out,profiles=profiles,actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',mass_reference_is_exclusion=False,
        limitations=['Single-material stock hypothesis for five disjoint parent allocations, nominal continuous faces, not a CAD solid or manufacturing plan. The original separate bearing seat and retention, tube/pad joints and all mounts remain OPEN. No claim of bore access, machining or real gear teeth.',
            'Steel and aluminum densities and elastic constants illustrative, no grade/heat treatment/allowable. Aluminum gear wear and fatigue not evaluated; lower Hertz pressure is not a material advantage by itself. No friction capacity is assumed for the proposed continuous material interfaces.',
            'Recompute planar distal stop mesh torque from changed fore moments. Section loads use illustrative full mesh force lever and pure torsion only; no actual combined loads, stress concentration, axial loads, bearing reactions, bridge shear, web bending or fatigue. Tube segment stiffness excludes bridge and mesh. Actual assembled stiffness unknown.',
            'Linked support masses are arithmetic material substitution only; no full supported dynamics recomputation or ranking. Separate material profiles; all prior candidates retained. No mass cutoff or actual qualification.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);p.add_argument('--no-stop-reuse',action='store_true');p.add_argument('--verify-stop-reuse',action='store_true');p.add_argument('--stop-profile',type=Path);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    stats={}
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_integrated_link_allocations.json'),load('cad_evidence_mass_tip.json'),load('cad_webbed_spur_reference.json'),load('cad_positive_offset_spur.json'),load('cad_supported_spur_allocation.json'),stop_reuse=not a.no_stop_reuse,verify_stop_reuse=a.verify_stop_reuse,stop_statistics=stats)
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
    if a.stop_profile:
        a.stop_profile.parent.mkdir(parents=True,exist_ok=True)
        a.stop_profile.write_text(json.dumps(stats,indent=2,allow_nan=False)+'\n')
