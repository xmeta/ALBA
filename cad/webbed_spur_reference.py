"""Webbed spur wheel stock, nominal tooth demand and axial placement references.

Not a manufactured gear geometry, ISO/AGMA strength check or complete fit.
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
from integrated_pareto import candidate,profile_result
from harmonized_mechanical_front import tracks,canonical_boxes
from motor_catalogue_reference import observations
from spur_elbow_reference import layout,normal,stop,MOTORS,RATIOS,WIDTHS,MODULE,DENSITY,ETA

WEB_THICKNESSES=(2.,4.)
RIM_RADIAL=3.
HUB_RADIAL=2.
ALPHA=math.radians(20.)
E_MPA=210000.
NU=.30
G_PA=E_MPA*1e6/(2*(1+NU))
AXIAL_GAP=2.
OVERHANGS=(10.,20.)
SOURCES={
    'lewis':'https://calcengines.com/mechanical/gears/gear-tooth-bending-stress-calculator/',
    'contact_ratio':'https://mechcodex.com/learn/machine-design/gear-contact-ratio',
    'line_contact':'https://gmay.me/lab/hertz-line-contact-calculator'
}

def annulus(ri,ro,t):
    if any(type(v) not in (int,float) or not math.isfinite(v) for v in (ri,ro,t)) or not 0<ri<ro or t<=0:raise ValueError('annulus')
    M=math.pi*(ro**2-ri**2)*t*DENSITY*1e-9
    J=M*(ri**2+ro**2)/2e6
    # axisymmetric thin annulus, uniform circumferential traction at
    # radial boundaries, no spoke, tooth or hub-interface compliance.
    C=(1/(ri/1000)**2-1/(ro/1000)**2)/(4*math.pi*G_PA*t/1000)
    return dict(ri_mm=ri,ro_mm=ro,thickness_mm=t,mass_kg=M,polar_inertia_kgm2=J,axisymmetric_torsional_compliance_rad_Nm=C)

def wheel_stock(wheel,web):
    ri=wheel['bore_radius_mm'];ro=wheel['outer_radius_mm'];root=wheel['root_radius_reference_mm'];b=wheel['face_width_mm']
    h=ri+HUB_RADIAL;r=root-RIM_RADIAL
    if not ri<h<r<root<ro or type(web) not in (float,int) or web not in (*WEB_THICKNESSES,b):raise ValueError('web geometry')
    # Three radially disjoint rings; centered thin web, full-width
    # outer rim and hub; tip-circle envelope is not actual tooth volume.
    parts=[annulus(ri,h,b),annulus(h,r,web),annulus(r,ro,b)]
    M=sum(x['mass_kg'] for x in parts);J=sum(x['polar_inertia_kgm2'] for x in parts)
    C=sum(x['axisymmetric_torsional_compliance_rad_Nm'] for x in parts)
    return dict(web_thickness_mm=web,hub_radial_width_mm=HUB_RADIAL,rim_below_root_mm=RIM_RADIAL,
        radial_web_span_mm=r-h,web_span_to_thickness=(r-h)/web,
        actual_fillet_and_tool_access=None,annuli=parts,mass_kg=M,polar_inertia_kgm2=J,removed_stock_mass_kg=wheel['blank_mass_kg']-M,
        ideal_axisymmetric_wheel_stiffness_Nm_rad=1/C,actual_wheel_stiffness=None,actual_manufactured_mass=None)

def mesh_reference(g,T):
    if type(T) not in (int,float) or not math.isfinite(T) or T<=0:raise ValueError('torque reference')
    p=g['pinion'];w=g['wheel'];rp=p['pitch_radius_mm'];rw=w['pitch_radius_mm'];b=w['face_width_mm']
    Ft=1000*T/rw;Fr=Ft*math.tan(ALPHA);Fn=Ft/math.cos(ALPHA)
    # Standard unshifted 20 degree full-depth involute reference.
    rbp=rp*math.cos(ALPHA);rbw=rw*math.cos(ALPHA)
    approach=math.sqrt(w['outer_radius_mm']**2-rbw**2)-rw*math.sin(ALPHA)
    recess=math.sqrt(p['outer_radius_mm']**2-rbp**2)-rp*math.sin(ALPHA)
    contact=(approach+recess)/(math.pi*MODULE*math.cos(ALPHA))
    def lewis(z):
        Y=math.pi*(.154-.912/z)
        return Ft/(b*MODULE*Y)
    rho1=rp*math.sin(ALPHA);rho2=rw*math.sin(ALPHA)
    rho=1/(1/rho1+1/rho2);Estar=E_MPA/(2*(1-NU**2))
    a=math.sqrt(4*Fn*rho/(math.pi*b*Estar))
    hertz=2*Fn/(math.pi*a*b)
    shaft=[]
    # Illustrative solid 12 mm pinion shaft, nominal transmitted torque,
    # one cantilever overhang and transverse force. No shaft design.
    radius=p['bore_radius_mm'];I=math.pi*radius**4/4
    for L in OVERHANGS:
        bend=Fn*L*radius/I
        shear=Ft*rp*radius/(2*I)
        shaft.append(dict(assumed_overhang_mm=L,nominal_bending_MPa=bend,nominal_torsional_shear_MPa=shear,
            nominal_von_mises_MPa=math.hypot(bend,math.sqrt(3)*shear),ideal_tip_deflection_mm=Fn*L**3/(3*E_MPA*I)))
    return dict(output_torque_triangle_Nm=T,pressure_angle_deg=20.,transverse_tangential_force_N=Ft,
        transverse_separating_force_N=Fr,normal_force_N=Fn,standard_contact_ratio_reference=contact,
        ideal_unshifted_no_base_circle_interference_reference=approach<=rp*math.sin(ALPHA) and recess<=rw*math.sin(ALPHA),
        pinion_lewis_nominal_bending_MPa=lewis(p['teeth']),wheel_lewis_nominal_bending_MPa=lewis(w['teeth']),
        pitch_point_hertz_pressure_MPa=hertz,pitch_point_contact_half_width_mm=a,shaft_sensitivities=shaft,
        actual_tooth_capacity=None,actual_fatigue_life=None,actual_support_reactions=None,actual_backlash=None)

def axial_reference(g):
    b=g['wheel']['face_width_mm'];R=g['motor_outer_diameter_mm']/2
    overlap=R+g['wheel']['outer_radius_mm']-g['center_distance_mm']
    # Only motor body versus wheel tip-circle outer envelopes: hypothetical
    # axial separation toward negative z, no claim against other stocks.
    gear=[-b/2,b/2];motor=[-b/2-AXIAL_GAP-g['motor_axial_reference_mm'],-b/2-AXIAL_GAP]
    return dict(projected_radial_overlap_mm=max(0.,overlap),gear_axial_interval_mm=gear,motor_axial_interval_mm=motor,
        hypothetical_axial_gap_mm=gear[0]-motor[1],combined_axial_span_mm=gear[1]-motor[0],
        motor_vs_wheel_envelopes_disjoint_in_hypothesis=True,actual_assembly_clearance=None,actual_shaft_geometry=None)

def report(m,parent,integrated,src,spur):
    if spur['study_version']!='alba-spur-elbow-reference-v1' or any(spur[k]!=digest(v) for k,v in (('parent_sha256',parent),('integrated_sha256',integrated),('observation_sha256',src))):raise ValueError('lineage')
    obs=observations(src);prepared=tracks()
    focus=unique_map([x for x in parent['cases'] if x['scenario']=='G_tip_compact'],lambda x:(x['case_id'],x['design_id']),12)
    gs=unique_map([x for x in integrated['cases'] if x['architecture']=='cross' and x['design_id']!='control'],lambda x:(x['case_id'],x['design_id']),12)
    old=unique_map(spur['cases'],lambda x:tuple(x['source_identity']),144)
    if set(gs)!=set(focus) or set(old)!={(*k,mid,N,w) for k in focus for mid,N,w in itertools.product(MOTORS,RATIOS,WIDTHS)}:raise ValueError('population')
    out=[];rank_rows=[]
    source_digest=digest(spur)
    motions={k:[b for b in canonical_boxes(p) if b['kind']=='stop'] for k,p in focus.items()}
    for k,c in sorted(old.items()):
        mid,N,b=k[2:];g=c['geometry'];o=obs[mid];hub=next(x['ri'] for x in gs[k[:2]]['geometry']['revised_elbow_annular_stations'] if x['name']=='web')
        _compare(g,layout(o,N,b,hub)[1],'parent layout')
        for web in (b,*WEB_THICKNESSES):
            stock=wheel_stock(g['wheel'],web);rows=[]
            for r in c['mass_ledger']:
                if r['name']=='spur_wheel_blank' and r['owner']=='fore':
                    rows.append(dict(r,mass_kg=stock['mass_kg'],I_com_kgm2=stock['polar_inertia_kgm2'],basis='webbed full tip-circle stock reference'))
                else:rows.append(dict(r))
            unique_map(rows,lambda r:(r['owner'],r['name']),len(rows))
            alt,u,f=model_from_rows(m,rows);mass=u[0]+f[0]
            _compare(mass,c['metrics']['moving_allocation_kg']-stock['removed_stock_mass_kg'],'mass conservation')
            if web==b:
                _compare(list(u),c['upper_mass_com_I'],'control upper');_compare(list(f),c['fore_mass_com_I'],'control fore')
                cy=c['cycles'];st=c['stops']
            else:
                J=g['spin_polar_inertia_kgm2'];cy=normal(alt,N,J,prepared);st=[stop(alt,x,N,J) for x in motions[k[:2]]]
            matched=[x for x in cy if x['payload_kg']==x['setting_kg']]
            peak=max(cy,key=lambda x:x['motor_peak_shaft_Nm']);rms=max(matched,key=lambda x:x['motor_rms_shaft_Nm'])
            braking=max(st,key=lambda x:x['motor_shaft_triangle_Nm']);trans=max(st,key=lambda x:x['transmitted_output_torque_triangle_Nm'])
            mesh=mesh_reference(g,trans['transmitted_output_torque_triangle_Nm'])
            metrics=dict(moving_allocation_kg=mass,motor_peak_utilization=peak['motor_peak_shaft_Nm']/o['peak_torque_Nm'],
                matched_motor_rms_utilization=rms['motor_rms_shaft_Nm']/o['rated_torque_Nm'],motor_stop_triangle_utilization=braking['motor_shaft_triangle_Nm']/o['peak_torque_Nm'],
                shoulder_stop_triangle_Nm=max(x['shoulder_output_triangle_Nm'] for x in st),matched_positive_mechanical_input_work_J=max(x['positive_total_mechanical_input_work_J'] for x in matched),
                pinion_lewis_nominal_bending_MPa=mesh['pinion_lewis_nominal_bending_MPa'],pitch_point_hertz_pressure_MPa=mesh['pitch_point_hertz_pressure_MPa'],
                ideal_axisymmetric_wheel_stiffness_Nm_rad=stock['ideal_axisymmetric_wheel_stiffness_Nm_rad'])
            q=candidate('webbed-spur',(*k,web),metrics,dict(actual_qualified=None),source_digest)
            rank_rows.append(q)
            out.append(dict(id=q['id'],source_identity=q['source_identity'],parent_case_id=c['id'],geometry=g,wheel_stock=stock,
                mass_ledger=rows,upper_mass_com_I=list(u),fore_mass_com_I=list(f),metrics=metrics,mesh_reference=mesh,axial_reference=axial_reference(g),
                normal_peak_witness=peak,matched_rms_witness=rms,stop_motor_witness=braking,stop_mesh_witness=trans,
                cycle_count=len(cy),stop_count=len(st),cycle_results_sha256=digest(cy),stop_results_sha256=digest(st),reused_control=web==b,actual_complete_BOM=None,actual_complete_cost_JPY=None,actual_qualified=False))
    objectives={k:'min' for k in ('moving_allocation_kg','motor_peak_utilization','matched_motor_rms_utilization','motor_stop_triangle_utilization',
        'shoulder_stop_triangle_Nm','matched_positive_mechanical_input_work_J','pinion_lewis_nominal_bending_MPa','pitch_point_hertz_pressure_MPa')}
    objectives['ideal_axisymmetric_wheel_stiffness_Nm_rad']='max'
    profile=profile_result('webbed_spur_nominal_reference',objectives,(),
        'Nominal geometry, demand and wheel-only compliance; no capacity, fatigue or fit conclusion.',rank_rows)
    return dict(study_version='alba-webbed-spur-reference-v1',spur_sha256=source_digest,parent_sha256=digest(parent),integrated_sha256=digest(integrated),
        observation_sha256=digest(src),formula_reference_urls=SOURCES,candidate_count=len(out),new_case_count=sum(not x['reused_control'] for x in out),
        new_cycle_count=sum(x['cycle_count'] for x in out if not x['reused_control']),new_stop_count=sum(x['stop_count'] for x in out if not x['reused_control']),
        cases=out,profiles=[profile],complete_system_front_ids=[],hardware_verified_front_ids=[],actual_qualified_ids=[],
        mass_reference_is_exclusion=False,hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Full-width hub and tip-circle rim with centered reduced-width continuous web; no tooth volume, fillets, holes, tolerance or real CAD. Steel density and E/nu assumed, uniform radial torque traction only; wheel stiffness is not mesh or assembled stiffness.',
            'Nominal single-pair static Lewis and pitch-point Hertz references under transmitted stop triangle; no ISO/AGMA load, dynamic, root/rim, contact fatigue, alignment or material allowables. Cantilever shaft diagnostic not actual support loading. No safety pass inferred.',
            'Axial motor-wheel envelope separation only under an assumed placement; other retained components, shaft extension, bearing seats, assembly and swept clearances not evaluated. No actual clearance or fit.',
            'All 144 controls and 288 new web sensitivities kept; no fixed mass cutoff, no hardware or procurement authorization. Prior architecture fronts remain distinct.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_evidence_mass_tip.json'),load('cad_integrated_link_allocations.json'),read_json(ROOT/'bom/motor_catalogue_observations.json'),load('cad_spur_elbow_reference.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
