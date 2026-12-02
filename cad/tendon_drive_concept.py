"""Antagonistic anchored cable and thin drum concept, conditional mechanics.

Same ideal equal-radius absolute-angle transmission kinematics. No tooth,
cable, termination, support, fatigue, clearance or actual motor approval.
"""
import argparse
import itertools
import json
import math
import sys
from dataclasses import replace
from pathlib import Path
from envelope import ROOT,load_model
sys.path.insert(0,str(ROOT/'optimization'))
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from integrated_elbow import ring_allocation,model_from_rows
from coupled_support_lanes import unique_map
from topology_mass_budget import classify
from system_trade import distal_coefficients
from elbow_retention import Annulus

DIAMETERS=(2.,3.,4.,5.)
WALLS=(2.,3.)
FILL=.55
DENSITY=7850.
E=60e9
SLACK=25.
STRESS_REFERENCE=400.
STIFFNESS_REFERENCE=5000.
ANCHOR_MASS=.010
REMOVED={('upper','remote belt incl. wrap translation'),('fore','rim'),('fore','web'),
         ('fore','flange_negative'),('fore','flange_positive')}

def cable_geometry(m,d,wall,hub):
    if type(d) not in (float,int) or type(wall) not in (float,int) or d not in DIAMETERS or wall not in WALLS:raise ValueError('concept dimensions')
    if type(hub) not in (float,int) or not math.isfinite(hub) or not 0<hub<25.:raise ValueError('hub')
    if m.arm.L1!=.24 or m.joint.q2_min_deg!=-150. or m.joint.q2_max_deg!=150.:raise ValueError('layout scope')
    r=m.belts.remote_teeth*m.belts.pitch/(2*math.pi)
    R=r*1000
    if not math.isclose(R,110/math.pi,abs_tol=1e-10):raise ValueError('pitch')
    # Two individually anchored cables, opposite winding, each in its own
    # axial lane. Neutral wrap at BOTH drums 165 degrees; angle excursions
    # transfer wrap from one drum to the other. Routing/anchors are OPEN.
    neutral=165.;sweep=150.
    free=m.arm.L1;strand=free+2*r*math.radians(neutral)
    A=math.pi*d*d/4*FILL
    mass=2*strand*A*1e-6*DENSITY
    floor=R-d/2;ri=floor-wall
    if not hub<ri:raise ValueError('drum web')
    solids=[Annulus('cable_drum_shell','fore',ri,floor,-10.,18.5,2810.),
            Annulus('cable_drum_web','fore',hub,ri,16.,18.5,2810.)]
    lanes=[]
    for sign in (-1,1):
        z=sign*6.;lo=z-d/2;hi=z+d/2
        lanes.append(dict(center_z_mm=z,rope_z_interval_mm=[lo,hi]))
        for side,a,b in (('lower',lo-1.5,lo),('upper',hi,hi+1.5)):
            if a<-10. or b>16.:raise ValueError('guide extent')
            solids.append(Annulus('cable_guide_'+str(sign)+'_'+side,'fore',floor,R+d/2+1.,a,b,2810.))
    # Ring guide envelopes are disjoint in axial/radial interior; do not
    # claim groove shape, bearing retention, fleet angle or termination.
    if lanes[0]['rope_z_interval_mm'][1]+1.5>lanes[1]['rope_z_interval_mm'][0]-1.5:raise ValueError('lane overlap')
    rows=[ring_allocation(a.name,a.owner,a.mass(),0.,a.ro,a.ri) for a in solids]
    rows.append(ring_allocation('cable_output_anchor_allocation','fore',ANCHOR_MASS,0.,R,R))
    rows.append(dict(name='opposed_cable_pair',owner='upper',mass_kg=mass,x_m=.12,
        I_com_kgm2=mass*(.24**2/12+r*r),basis='same uniform translating proxy as prior belt; relative spin omitted'))
    return rows,dict(diameter_mm=d,shell_wall_mm=wall,pitch_radius_mm=R,metal_fill_fraction=FILL,
        effective_metal_area_mm2=A,assumed_density_kgm3=DENSITY,assumed_effective_modulus_Pa=E,
        neutral_wrap_deg=neutral,wrap_range_deg=[neutral-sweep,neutral+sweep],
        winding_travel_each_direction_mm=R*math.radians(sweep),straight_span_m=free,
        single_cable_nominal_length_m=strand,total_cable_length_m=2*strand,cable_mass_kg=mass,
        output_anchor_allocation_kg=ANCHOR_MASS,base_anchor_reference_kg=ANCHOR_MASS,
        base_drum_mass_kg=None,actual_base_inertia_kgm2=None,actual_installed_mass_kg=None,
        drum_annuli=[dict(vars(a)) for a in solids],lanes=lanes,
        drum_stock_mass_kg=sum(a.mass() for a in solids),pitch_diameter_over_cable_diameter=2*R/d,
        reference_torsional_stiffness_straight_span_Nm_rad=2*E*A*1e-6*r*r/free,
        reference_torsional_stiffness_full_length_Nm_rad=2*E*A*1e-6*r*r/strand,
        actual_torsional_stiffness=None,actual_termination_capacity=None,actual_fatigue=None,
        actual_clearance=None,actual_qualified=False)

def load_reference(alt,box):
    p=box['payload_kg'];V=box['V'];a=box['a']
    B,H,G=distal_coefficients(alt,p)
    h=math.hypot(a[0],V[0]**2)
    # Full gravity, 1 Nm drag, existing additive extra inertia retained.
    # No balancer credit, no actual drive efficiency or stopping claim.
    Q=(B+alt.drive.extra_inertia2)*a[1]+H*h+G+1.
    u=alt.arm;mt=p+u.tool_mass
    F=(u.m2+mt)*9.81+(u.m2+mt)*u.L1*h+(u.m2*u.c2+mt*u.L2)*math.hypot(a[1],V[1]**2)
    return dict(torque_triangle_Nm=Q,distal_force_triangle_N=F)

def boxes(parent):
    normal=[]
    for p,T in ((3.,.5),(5.,.65)):
        v=1.875*math.pi/3/T;a=10/math.sqrt(3)*math.pi/3/T**2
        normal.append(dict(payload_kg=p,V=[v,v],a=[a,a],kind='normal'))
    stops=[]
    for s in parent['stops']:
        b=s['bounds']
        stops.append(dict(payload_kg=s['payload_kg'],setting_kg=s['setting_kg'],pose=s['pose'],ray=s['ray'],
            V=b['absolute_speed_box_rad_s'],a=b['absolute_acceleration_box_rad_s2'],kind='stop'))
    unique_map(stops,lambda s:(s['payload_kg'],s['setting_kg'],tuple(s['pose']),tuple(s['ray'])),192)
    return normal+stops

def screen(geo,Q,F):
    if any(type(x) not in (float,int) or not math.isfinite(x) or x<0 for x in (Q,F)):raise ValueError('load reference')
    r=geo['pitch_radius_mm']/1000
    delta=Q/r
    P=delta/2+SLACK
    high=P+delta/2
    stress=high/geo['effective_metal_area_mm2']
    return dict(torque_triangle_Nm=Q,distal_force_triangle_N=F,
        required_tension_difference_N=delta,illustrative_mean_tension_N=P,
        low_span_tension_N=SLACK,high_span_tension_N=high,
        high_span_metal_stress_MPa=stress,illustrative_drum_radial_tension_sum_N=2*P,
        distal_force_plus_tension_triangle_N=F+2*P,
        assumed_stress_reference_MPa=STRESS_REFERENCE,
        reference_stress_met=stress<=STRESS_REFERENCE,
        stiffness_reference_Nm_rad=STIFFNESS_REFERENCE,
        straight_span_reference_met=geo['reference_torsional_stiffness_straight_span_Nm_rad']>=STIFFNESS_REFERENCE,
        full_length_reference_met=geo['reference_torsional_stiffness_full_length_Nm_rad']>=STIFFNESS_REFERENCE,
        actual_capacity=None,actual_drive_qualified=False)

def report(m,parent,integrated,budgets):
    if budgets['parent_sha256']!=digest(parent) or parent['integrated_sha256']!=digest(integrated):raise ValueError('lineage')
    focus=unique_map([x for x in parent['cases'] if x['scenario']=='G_tip_compact'],lambda x:(x['case_id'],x['design_id']),12)
    geom=unique_map([x for x in integrated['cases'] if x['architecture']=='cross' and x['design_id']!='control'],lambda x:(x['case_id'],x['design_id']),12)
    bs=unique_map([x for x in budgets['cases'] if x['scenario']=='G_tip_compact'],lambda x:(x['case_id'],x['design_id']),12)
    if set(focus)!=set(geom) or set(focus)!=set(bs):raise ValueError('parent key set')
    out=[]
    for key,p in sorted(focus.items()):
        rows=p['mass_ledger'];by=unique_map(rows,lambda x:(x['owner'],x['name']),len(rows))
        old=[by[k] for k in sorted(REMOVED)]
        unchanged=[r for r in rows if (r['owner'],r['name']) not in REMOVED]
        removed=sum(r['mass_kg'] for r in old)
        base,u,f=model_from_rows(m,rows)
        extras=p['reconciliation']['modeled_extra_inertia_kgm2']
        drive=replace(m.drive,extra_inertia1=extras[0],extra_inertia2=extras[1])
        base=replace(base,drive=drive)
        _compare(list(u),p['reconciliation']['upper_mass_com_I'],'parent upper')
        _compare(list(f),p['reconciliation']['fore_mass_com_I'],'parent fore')
        motion=boxes(p)
        ref=[load_reference(base,b) for b in motion]
        hub=next(x['ri'] for x in geom[key]['geometry']['revised_elbow_annular_stations'] if x['name']=='web')
        scope=next(x for x in bs[key]['scope_budgets'] if x['scope']=='remote_transmission_only' and x['unallocated_mass_reserve_kg']==.05)
        for d,w in itertools.product(DIAMETERS,WALLS):
            new,g=cable_geometry(m,d,w,hub)
            updated=unchanged+new
            unique_map(updated,lambda x:(x['owner'],x['name']),len(updated))
            alt,u2,f2=model_from_rows(m,updated);alt=replace(alt,drive=drive)
            loads=[load_reference(alt,b) for b in motion]
            Q=max(x['torque_triangle_Nm'] for x in loads);F=max(x['distal_force_triangle_N'] for x in loads)
            M=u2[0]+f2[0];newkg=sum(x['mass_kg'] for x in new)
            _compare(M,u[0]+f[0]-removed+newkg,'mass balance')
            out.append(dict(case_id=key[0],design_id=key[1],diameter_mm=d,shell_wall_mm=w,geometry=g,
                old_mass_kg=u[0]+f[0],removed_row_ids=[list(k) for k in sorted(REMOVED)],removed_allocation_kg=removed,
                replacement_rows=new,replacement_allocation_kg=newkg,updated_mass_kg=M,updated_mass_ledger=updated,
                upper_mass_com_I=list(u2),fore_mass_com_I=list(f2),
                target_gap_kg=M-.55,target_gap_with_50g_reserve_kg=M+.05-.55,
                remote_scope_parent_budget_signed_kg=scope['residual_budget_signed_kg'],
                baseline_reference_max_torque_Nm=max(x['torque_triangle_Nm'] for x in ref),
                baseline_reference_max_force_N=max(x['distal_force_triangle_N'] for x in ref),
                conditional_load=screen(g,Q,F),motion_condition_count=len(loads),
                actual_complete_BOM=None,actual_full_cost_JPY=None,actual_qualified=False))
    return dict(study_version='alba-tendon-drive-concept-v1',parent_sha256=digest(parent),
        integrated_sha256=digest(integrated),budget_sha256=digest(budgets),case_count=len(out),
        motion_condition_count=sum(x['motion_condition_count'] for x in out),cases=out,
        actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Two opposed anchored steel cable and thin aluminum drum stock concept, no actual cable SKU, groove/termination routing, pretension installation, adjustment, fatigue, slip, wear, interference, strength or base-side drum geometry. Existing support/attachment, rotor extension and unknown service allocations retained.',
            'Same ideal equal-radius kinematics only; moving cable pair uses prior translating mass distribution proxy, relative motion inertia and revised base rotor/anchor mass not integrated. Existing extra inertia held fixed, no actual motor/thermal/brake/stop approval. Mass savings are moving allocation comparisons, not total installed mass.',
            'Effective metal area, E, fill, stress reference and 25 N low tension are assumptions. Straight and whole strand compliance references exclude termination, drum, support, frame, hysteresis and distributed contact. 5000 Nm/rad is a comparison target, not qualification.',
            'Updated rigid-body torque/force triangles reuse prior motion boxes, full gravity and 1 Nm drag; no actual belt/tendon guard, normal electrical cycle or stop certificate. No external wrench or axial/tilting load path validation.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_evidence_mass_tip.json'),load('cad_integrated_link_allocations.json'),load('cad_topology_mass_budget.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
