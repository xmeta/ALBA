"""Ideal monolithic bridge/pad and bonded plug trade; not fabrication approval."""
import argparse
import itertools
import json
import math
from dataclasses import replace
import numpy as np
from pathlib import Path
from transmission_evidence_ledger import read_json
from envelope import ROOT,load_model
from domestic_axial_trade import stack_parts
from elbow_drive_interfaces import box_interval,span_interval,interval_gap
from evidence_contract import digest,_compare
from integrated_elbow import MOVES,resultant_series
from system_trade import trajectory,distal_torque,distal_box_bound
from elbow_bearing_reactions import force_bound
from domestic_axial_trade import project

VERSION='alba-fore-insert-trade-v2'
LENGTHS=(20.,30.,40.)
BORE_RADII=(0.,4.5,5.5,6.5)
SOLID_ROOT_MM=5.
STOP_TIMES=(.1,.2,.5)
ALU=2810.
ADHESIVE=1200. # assumed density only
OUTER=9.
BORE=8.
PLUG=7.8
X=48.
Y=15.
Z=31.
PAD_X0=42.

def rect(name,b):
    x0,x1,y0,y1,z0,z1=b
    if not (x0<x1 and y0<y1 and z0<z1):raise ValueError('invalid rectangular stock')
    mass=(x1-x0)*(y1-y0)*(z1-z0)*ALU*1e-9
    x,y=(x0+x1)/2000,(y0+y1)/2000
    I=mass*((x1-x0)**2+(y1-y0)**2)/12e6
    return dict(name=name,box_mm=b,owner='fore',mass_kg=mass,x_m=x,y_m=y,I_com_kgm2=I)

def pads(bridge):
    x0,x1,y0,y1,z0,z1=bridge
    if not (x0<=PAD_X0<X==x1 and y0==-y1 and 6<y1<=24 and z0==Z and z1==Z+6):
        raise ValueError('unsupported bridge')
    added=[]
    footprints=[]
    for sign in (-1,1):
        c=sign*Y;lo,hi=c-OUTER,c+OUTER
        full=[PAD_X0,X,lo,hi,Z-OUTER,Z+OUTER]
        footprints.append(dict(name='pad'+str(sign),owner='fore',box_mm=full))
        # Exact partition of pad minus old bridge. No double counted material.
        added.append(rect('pad_low'+str(sign),[PAD_X0,X,lo,hi,Z-OUTER,z0]))
        added.append(rect('pad_high'+str(sign),[PAD_X0,X,lo,hi,z1,Z+OUTER]))
        if lo<y0:added.append(rect('pad_side'+str(sign),[PAD_X0,X,lo,y0,z0,z1]))
        if hi>y1:added.append(rect('pad_side'+str(sign),[PAD_X0,X,y1,hi,z0,z1]))
    return footprints,added

def inserts(length,bore_radius=0.):
    if length not in LENGTHS or bore_radius not in BORE_RADII:raise ValueError('unsupported insert hypothesis')
    rows=[]
    for sign in (-1,1):
        def add(name,ri,ro,density,start,end):
            span=end-start
            mass=math.pi*(ro*ro-ri*ri)*span*density*1e-9
            rows.append(dict(name=name+str(sign),owner='fore',x_interval_mm=[start,end],
                axis_yz_mm=[sign*Y,Z],ri_mm=ri,ro_mm=ro,density_kgm3=density,mass_kg=mass,x_m=(start+end)/2000,
                y_m=sign*Y/1000,I_com_kgm2=mass*(span*span/12+(ri*ri+ro*ro)/4)/1e6))
        if bore_radius==0:
            add('plug',0.,PLUG,ALU,X,X+length)
        else:
            add('plug_root',0.,PLUG,ALU,X,X+SOLID_ROOT_MM)
            add('plug_hollow',bore_radius,PLUG,ALU,X+SOLID_ROOT_MM,X+length)
        add('adhesive',PLUG,BORE,ADHESIVE,X,X+length)
    return rows

def section_properties(length,bore_radius):
    if length not in LENGTHS or bore_radius not in BORE_RADII:raise ValueError('unsupported section')
    A0=math.pi*PLUG**2;I0=math.pi*PLUG**4/4;J0=2*I0
    A=math.pi*(PLUG**2-bore_radius**2);I=math.pi*(PLUG**4-bore_radius**4)/4;J=2*I
    L0=length if bore_radius==0 else SOLID_ROOT_MM
    Lh=length-L0
    return dict(bore_radius_mm=bore_radius,wall_mm=PLUG-bore_radius,solid_root_length_mm=L0,
        minimum_area_mm2=A,minimum_bending_I_mm4=I,minimum_polar_J_mm4=J,
        area_ratio=A/A0,bending_I_ratio=I/I0,polar_J_ratio=J/J0,
        axial_compliance_ratio=(L0/A0+Lh/A)/(length/A0),
        pure_moment_bending_compliance_ratio=(L0/I0+Lh/I)/(length/I0),
        pure_torsion_compliance_ratio=(L0/J0+Lh/J)/(length/J0),
        actual_transition_stress_concentration=None,actual_stiffness=None)

def demand(F,T,length,bore_radius=0.):
    """Conditional equilibrium with equal direct-force sharing and axial couple.

    Full parent force and torque are independent envelope values applied to
    downstream joint; not a signed simultaneous load or actual load split.
    """
    if not all(math.isfinite(v) and v>=0 for v in (F,T)) or length not in LENGTHS:raise ValueError('invalid load')
    M=T+X*F/1000
    axial=F/2+M*1000/(2*Y);transverse=F/2
    s=section_properties(length,bore_radius);A=s['minimum_area_mm2'];bond=2*math.pi*PLUG*length
    # Separate illustrative transverse point-force at the distal insert end.
    # This is NOT a bound for arbitrary distributed bond/peel loads.
    moment=transverse*length
    root_bend=moment*PLUG/(math.pi*PLUG**4/4)
    hollow_bend=transverse*(length-s['solid_root_length_mm'])*PLUG/s['minimum_bending_I_mm4'] if bore_radius else None
    return dict(section_moment_triangle_bound_Nm=M,conditional_plug_axial_force_bound_N=axial,
        conditional_plug_transverse_force_bound_N=transverse,
        conditional_uniform_axial_bond_shear_MPa=axial/bond,
        conditional_plug_axial_normal_stress_MPa=axial/A,
        conditional_uniform_plug_transverse_shear_MPa=transverse/A,
        conditional_point_force_root_bending_MPa=root_bend,
        conditional_point_force_hollow_start_bending_MPa=hollow_bend,
        actual_bond_shear_peel_distribution=None,actual_combined_strength=None)

def nonnegative_distance(a,b):
    gap=lambda lo,hi:interval_gap(lo,hi)
    return math.hypot(gap((a['ri'],a['ro']),(b['ri'],b['ro'])),gap((a['z0'],a['z1']),(b['z0'],b['z1'])))

def pad_checks(m,footprints,case,g,seed):
    E=m.arm.L1*1000;out=[]
    parts=stack_parts(m,0.,0.,g['j1_center_mm'],22,-3,-3,31)
    solids=case['dimensioned_stock']['annular_stations']+[case['dimensioned_stock']['belt_wrap']]
    for pad in footprints:
        a=box_interval(pad,E)
        for b in solids:
            out.append(dict(pair=[pad['name'],b['name']],lower_mm=nonnegative_distance(a,b),method='coaxial interval'))
        for p in parts:
            if p.group=='fore' or p.name=='remote_elbow_flange':continue
            b=span_interval(p,E)
            lower=interval_gap((a['z0'],a['z1']),(b['z0'],b['z1'])) if p.group in ('primary1','primary2','motor1','motor2') else nonnegative_distance(a,b)
            out.append(dict(pair=[pad['name'],p.name],lower_mm=lower,method='invariant interval lower bound'))
        for b in seed['attachment_boxes']:
            if b['name']=='fore_bridge':continue
            out.append(dict(pair=[pad['name'],b['name']],lower_mm=nonnegative_distance(a,box_interval(b,E)),method='invariant interval lower bound'))
    return out

def evaluate(m,case,h,g,seed,length,bore_radius):
    bridge=case['dimensioned_stock']['shifted_bridge']['box_mm']
    footprints,stock=pads(bridge);rows=stock+inserts(length,bore_radius)
    section=section_properties(length,bore_radius)
    dm=sum(x['mass_kg'] for x in rows);mass,c,I=h['fore_mass_com_I']
    M=mass+dm;C=(mass*c+sum(x['mass_kg']*x['x_m'] for x in rows))/M
    J=I+mass*(c-C)**2+sum(x['I_com_kgm2']+x['mass_kg']*((x['x_m']-C)**2+x['y_m']**2) for x in rows)
    checks=pad_checks(m,footprints,case,g,seed)
    alt=replace(m,arm=replace(m.arm,m2=M,c2=C,I2=J))
    # Geometry of explicit hypothetical tubes only. Actual internal web/tip/fastener
    # allocations lack solid geometry and are not certified separated.
    joins=[]
    for sign in (-1,1):
        joins.append(dict(pad='pad'+str(sign),tube='fore'+str(sign),relation='INTENDED_PAD_TUBE_END_OPEN',
            nominal_end_plane_x_mm=X,opposite_tube_planar_gap_mm=2*Y-2*OUTER,actual_contact_verified=False))
        plug_names=[('plug'+str(sign))] if bore_radius==0 else ['plug_root'+str(sign),'plug_hollow'+str(sign)]
        joins.append(dict(plug_group_id='plug'+str(sign),plug_primitive_names=plug_names,
            adhesive_primitive_name='adhesive'+str(sign),tube='fore'+str(sign),relation='INTENDED_BONDED_BORE_OPEN',
            radial_adhesive_gap_mm=BORE-PLUG,opposite_bore_gap_mm=2*Y-2*BORE,
            nominal_remaining_tube_length_mm=188-X-length,actual_contact_verified=False))
    # Use updated full distal ideal rigid-body benchmark as a conditional
    # conservative allocation, NOT the true cut-local downstream demand.
    benches=[]
    for b in case['benchmarks']:
        p,T=b['payload_kg'],b['T_s'];mt=p+m.arm.tool_mass
        v=1.875*math.pi/3/T;a=10/math.sqrt(3)*math.pi/3/T**2
        F=(M+mt)*9.81+((M+mt)*m.arm.L1+M*C+mt*m.arm.L2)*math.hypot(a,v*v)
        torque=(J+M*C*C+mt*m.arm.L2**2)*a+m.arm.L1*(M*C+mt*m.arm.L2)*math.hypot(a,v*v)+9.81*(M*C+mt*m.arm.L2)
        moves={}
        for name,delta in MOVES.items():
            q,w,acc=trajectory(T,delta);f=resultant_series(alt,p,q,w,acc);tau=distal_torque(alt,p,q,w,acc)
            u=np.stack([np.cos(q[:,1]),np.sin(q[:,1])],axis=1)
            transverse=np.stack([-u[:,1],u[:,0]],axis=1)
            # Support force on the full distal body is -f; shift demanded moment
            # from elbow to x48 using +r cross f. Equal sharing is hypothetical.
            fx=np.sum(f*u,axis=1);fy=np.sum(f*transverse,axis=1)
            moment=tau+X/1000*fy
            left=-fx/2+moment*1000/(2*Y);right=-fx/2-moment*1000/(2*Y)
            extrema=lambda x:[float(np.min(x)),float(np.max(x))]
            moves[name]=dict(sample_count=len(tau),full_distal_force_local_x_range_N=extrema(fx),
                full_distal_force_local_y_range_N=extrema(fy),full_distal_torque_range_Nm=extrema(tau),
                conditional_shifted_moment_range_Nm=extrema(moment),conditional_axial_plug_ranges_N=[extrema(left),extrema(right)],
                axial_plug_y_order_mm=[-Y,Y],positive_axial_force_direction='positive fore local x on distal body',
                sampled_force_peak_N=float(np.max(np.linalg.norm(f,axis=1))))
        s,root,ro=(10.,-22.,8.5) if case['bearing']=='61903-2RS1' else (12.,-24.,10.)
        support=dict(support_z_mm=[-s,s],root_z_mm=root,shaft_radii_mm=[ro,6.])
        K=case['ideal_rim_to_bridge_path']['minimum_moment_sum_mm3']
        stops=[]
        for duration in STOP_TIMES:
            sv=m.limits.link_absolute_speed_rad_s;sa=sv/duration
            sf=force_bound(alt,p,sv,sa);st=distal_box_bound(alt,p,sv,sa,sa)
            stops.append(dict(duration_s=duration,initial_abs_speed_bound_rad_s=sv,assumed_acceleration_bound_rad_s2=sa,
                ideal_full_distal_force_box_N=sf,ideal_full_distal_torque_box_Nm=st,
                demand=demand(sf,st,length,bore_radius),conditional_full_torque_cut_demand_MPa=1000*st/K,
                independent_reaction_projections=[dict(belt_reaction_hypothesis_N=R,loads=project(support,sf,R,Z)) for R in (800.,2000.)],
                actual_stop_or_fault_envelope=None))
        benches.append(dict(payload_kg=p,T_s=T,updated_full_distal_force_box_N=F,updated_full_distal_torque_box_Nm=torque,
            demand=demand(F,torque,length,bore_radius),signed_full_body_benchmark_samples=moves,
            conditional_full_torque_cut_demand_MPa=1000*torque/K,
            independent_reaction_projections=[dict(belt_reaction_hypothesis_N=R,loads=project(support,F,R,Z)) for R in (800.,2000.)],
            hypothetical_configured_speed_linear_stops=stops))
    key=dict(parent_case_id=case['case_id'],overlap_mm=length,bore_radius_mm=bore_radius,model=VERSION)
    return dict(case_id='fore-insert-'+digest(key),design_key=key,upstream_design_key=case['design_key'],
        bearing=case['bearing'],tube_hypothesis=dict(outer_diameter_mm=18.,inner_diameter_mm=16.,center_y_mm=[-15.,15.],
            x_interval_mm=[48.,188.],center_z_mm=31.,radial_adhesive_gap_mm=BORE-PLUG,overlap_mm=length),
        monolithic_pad_footprints=footprints,additional_material_rows=rows,added_stock_kg=dm,
        insert_section=section,ideal_join_inventory=joins,unmodeled_internal_stock=['actual tube wall and laminate','tip block and inserts','webs, harness and bond fillets'],
        fore_mass_com_I=[M,C,J],total_allocated_mass_kg=h['total_allocated_mass_kg']+dm,
        pad_external_checks=checks,minimum_pad_lower_mm=min(x['lower_mm'] for x in checks),
        pad_unproven_pairs=[x for x in checks if x['lower_mm']<3],
        benchmarks=benches,plug_and_pad_integral_join_hypothesis=True,
        tube_and_plug_actual_bond_verified=False,actual_material_allowables=None,actual_fatigue_life=None,
        actual_manufacturing_cost_jpy=None,actual_qualified=False,physical_gates='OPEN')

def report(low,handoff,axial,web,seed,m):
    from low_overhang_interfaces import report as regenerate
    from evidence_contract import _compare
    _compare(regenerate(handoff,axial,web,seed,m),low,'low overhang')
    parents={x['case_id']:x for x in web['cases']}
    hs={x['case_id']:x for x in handoff['cases']};ss={x['concept_id']:x for x in seed['candidates']}
    rows=[]
    for c in low['cases']:
        k=c['design_key'];p=parents[k['parent_case_id']]
        if p['design_key']['mode']!='positive':continue
        h=hs[c['case_id']]
        g,=[g for g in axial['cases'] if g['candidate_id']==k['candidate_id'] and g['remote_end_full_width_mm']==44 and g['shoulder_proxy_center_z_mm']==g['elbow_proxy_center_z_mm']==-3]
        for L,R in itertools.product(LENGTHS,BORE_RADII):rows.append(evaluate(m,c,h,g,ss[h['parent_concept_id']],L,R))
    if len(rows)!=96 or len({r['case_id'] for r in rows})!=96:raise ValueError('focus population changed')
    return dict(study_version=VERSION,report_revision=2,parent_low_overhang_sha256=digest(low),case_count=len(rows),cases=rows,
        scope='IDEAL_PAD_AND_INSERT_STOCK_CONDITIONAL_LOAD_ONLY_OPEN',actual_qualified_ids=[],
        limitations=['Tube wall and bore dimensions are existing mass hypotheses, not supplier drawings.',
                     'Integral pads and blind hollow inserts with solid root assumed; actual tool access, fillets, transition, joining and cost unknown.',
                     'Adhesive density and 0.2 mm radial gap are hypotheses; no adhesive selection or allowable.',
                     'Pad checks cover listed pairs only. Plugs are inside ideal tubes; actual wall, tip, webs, cable and other internal geometry omitted.',
                     'Direct force sharing and axial couple conditional. Signed samples use full distal body, not cut-local downstream mass. Controlled linear stop hypotheses exclude actual drive inertia, drag, disturbance and fault behavior. No peel, actual torsion, out-of-plane or fatigue verification.'],
        hardware_motion_authorized=False,physical_gates='OPEN')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results')
    p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    result=report(load('cad_low_overhang_interfaces.json'),load('cad_domestic_stock_handoff.json'),
        load('cad_domestic_axial_trade.json'),load('cad_elbow_web_relocation.json'),load('cad_integrated_elbow.json'),load_model(ROOT/'config/nominal.toml'))
    a.report.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
