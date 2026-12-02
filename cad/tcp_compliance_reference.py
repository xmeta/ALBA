"""Conditional planar TCP compliance references, not assembled stiffness.

Tube-only strain energy plus independent ideal rotational springs. A common
relative-joint spring hypothesis is applied identically to all mechanisms;
a separate cable-only calculation uses the existing assumed strand EA.
"""
import argparse
import itertools
import json
import math
import sys
from pathlib import Path
import numpy as np
from envelope import ROOT
sys.path.insert(0,str(ROOT/'optimization'))
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from coupled_support_lanes import unique_map
from integrated_pareto import profile_result
from harmonized_mechanical_front import OBJECTIVES

MODULI=(70e9,140e9)
COUPLING=('independent_tubes','ideal_axial_coupling')
SPRINGS=(1000.,5000.,10000.)
ANGLES=tuple(range(-150,151,30))
LOAD=5.15*9.81
OBJECTIVE='max_sampled_directional_compliance_m_N'

def positive(*v):
    if any(type(x) not in (float,int) or not math.isfinite(x) or x<=0 for x in v):raise ValueError('positive finite input required')

def section(od,id_,offset,coupling):
    positive(od,id_,offset)
    if id_>=od or coupling not in COUPLING:raise ValueError('tube section')
    A=math.pi*(od**2-id_**2)/4
    I=math.pi*(od**4-id_**4)/64
    return dict(pair_area_m2=2*A,pair_Iz_m4=2*I+(2*A*offset**2 if coupling==COUPLING[1] else 0.),
        single_tube_area_m2=A,single_tube_Iz_m4=I,actual_effective_EI=None)

def link_matrix(E,A,I,theta,length,other):
    # other: lever from midpoint of the represented tube span to TCP,
    # including distal link for the upper span. Under a planar point force
    # unit-load axial force is e.F; bending moment is perpendicular(r).F.
    positive(E,A,I,length)
    e=np.array([math.cos(theta),math.sin(theta)])
    t=np.array([-e[1],e[0]])
    r=np.asarray(other,dtype=float)
    if r.shape!=(2,) or not np.all(np.isfinite(r)):raise ValueError('lever')
    h=np.array([-r[1],r[0]])
    return length/(E*A)*np.outer(e,e)+(length*np.outer(h,h)+length**3/12*np.outer(t,t))/(E*I)

def geometry(parent,coupling):
    c=parent['chord_mm'];t=parent['trim_mm'];span=parent['geometry']['upper_tube_span_mm']
    positive(c,t,span)
    _compare(span,240.-2*t,'upper tube length')
    upper=section(.020,.018,c/1000,coupling)
    fore=section(.018,.016,.015,coupling)
    return dict(upper=upper,fore=fore,upper_length_m=span/1000,fore_length_m=.14,
        upper_midpoint_m=.12,fore_midpoint_m=.118,coupling=coupling)

def matrices(g,E,K,angle,coordinates='relative'):
    positive(E,*K)
    if len(K)!=2 or type(angle) not in (int,float) or angle not in ANGLES or coordinates not in ('relative','absolute'):raise ValueError('spring/pose scope')
    phi=math.radians(angle);e1=np.array([1.,0.]);e2=np.array([math.cos(phi),math.sin(phi)])
    upper=g['upper'];fore=g['fore']
    Cu=link_matrix(E,upper['pair_area_m2'],upper['pair_Iz_m4'],0.,g['upper_length_m'],(.24-g['upper_midpoint_m'])*e1+.20*e2)
    Cf=link_matrix(E,fore['pair_area_m2'],fore['pair_Iz_m4'],phi,g['fore_length_m'],(.20-g['fore_midpoint_m'])*e2)
    j1=.24*np.array([-e1[1],e1[0]]);j2=.20*np.array([-e2[1],e2[0]])
    J=np.column_stack((j1+j2 if coordinates=='relative' else j1,j2))
    Cj=(J/np.array(K))@J.T
    return Cu,Cf,Cj

def evaluate(g,E,K,coordinates):
    poses=[]
    for angle in ANGLES:
        U,F,J=matrices(g,E,K,angle,coordinates)
        C=U+F+J
        eig=np.linalg.eigvalsh(C)
        if not np.all(np.isfinite(eig)) or eig[0]<=0:raise ValueError('compliance matrix')
        # Worst force direction at sampled pose, not global pose bound.
        poses.append(dict(relative_angle_deg=angle,upper_tube_compliance_m_N=U.tolist(),
            fore_tube_compliance_m_N=F.tolist(),spring_compliance_m_N=J.tolist(),total_compliance_m_N=C.tolist(),
            principal_compliance_m_N=eig.tolist(),directional_max_m_N=float(eig[-1]),
            point_force_displacement_reference_mm=float(1000*LOAD*eig[-1]),
            downward_point_force_displacement_mm=float(1000*np.linalg.norm(C@np.array([0.,-LOAD]))),
            actual_TCP_error_mm=None))
    worst=max(poses,key=lambda x:x['directional_max_m_N'])
    return dict(poses=poses,max_sampled_directional_compliance_m_N=worst['directional_max_m_N'],
        max_sampled_point_force_displacement_reference_mm=worst['point_force_displacement_reference_mm'],
        worst_sampled_relative_angle_deg=worst['relative_angle_deg'],actual_assembled_compliance=None)

def report(front,integrated,cable):
    if front['study_version']!='alba-harmonized-mechanical-front-v1' or cable['study_version']!='alba-tendon-drive-concept-v1' or front['integrated_sha256']!=digest(integrated) or front['cable_sha256']!=digest(cable) or cable['integrated_sha256']!=digest(integrated):raise ValueError('lineage')
    gs=unique_map([x for x in integrated['cases'] if x['architecture']=='cross' and x['design_id']!='control'],lambda x:(x['case_id'],x['design_id']),12)
    cc=unique_map(cable['cases'],lambda x:(x['case_id'],x['design_id'],x['diameter_mm'],x['shell_wall_mm']),96)
    fc=unique_map(front['candidates'],lambda x:x['id'],312)
    if set(x['kind'] for x in fc.values())!={'belt','cable','direct'} or [sum(x['kind']==k for x in fc.values()) for k in ('belt','cable','direct')]!=[72,96,144]:raise ValueError('cohorts')
    if {tuple(x['source_identity'][:2]) for x in fc.values()}!=set(gs) or {tuple(x['source_identity']) for x in fc.values() if x['kind']=='cable'}!=set(cc):raise ValueError('candidate identity')
    out=[];profiles=[]
    for E,mode,K in itertools.product(MODULI,COUPLING,SPRINGS):
        pid='common:'+json.dumps([E,mode,K],separators=(',',':'))
        cache={k:evaluate(geometry(g,mode),E,(K,K),'relative') for k,g in gs.items()}
        cohort=[]
        for cid,c in sorted(fc.items()):
            k=tuple(c['source_identity'][:2]);v=cache[k]
            cohort.append(dict(c,metrics=dict(c['metrics'],**{OBJECTIVE:v[OBJECTIVE]})))
        profiles.append(profile_result(pid,{**OBJECTIVES,OBJECTIVE:'min'},(),
            'Equal hypothetical relative-joint spring stiffness for all architectures, tube-only compliance.',cohort))
        out.append(dict(profile_id=pid,assumed_E_Pa=E,tube_coupling=mode,assumed_spring_K_Nm_rad=[K,K],
            spring_coordinates='relative',geometry_results=[dict(case_id=k[0],design_id=k[1],geometry=geometry(gs[k],mode),**v) for k,v in sorted(cache.items())],
            candidate_count=len(cohort)))
    # This cohort uses a distinct, explicitly assumed transmission spring.
    # Do NOT rank its values against the common artificial spring profiles.
    cable_results=[];cohort=[]
    for cid,c in sorted(fc.items()):
        if c['kind']!='cable':continue
        k=tuple(c['source_identity']);g=cc[k]['geometry']
        K=g['reference_torsional_stiffness_full_length_Nm_rad']
        positive(K)
        v=evaluate(geometry(gs[k[:2]],COUPLING[1]),MODULI[0],(5000.,K),'absolute')
        cable_results.append(dict(id=cid,assumed_E_Pa=MODULI[0],tube_coupling=COUPLING[1],
            assumed_spring_K_Nm_rad=[5000.,K],spring_coordinates='absolute',**v))
        cohort.append(dict(c,metrics=dict(c['metrics'],**{OBJECTIVE:v[OBJECTIVE]})))
    profiles.append(profile_result('cable_assumed_strand_compliance',{**OBJECTIVES,OBJECTIVE:'min'},(),
        'Cable-only full-strand assumed spring, ideal coupled tubes, 70 GPa and J1 5000 Nm/rad. No assembled stiffness claim.',cohort))
    return dict(study_version='alba-tcp-compliance-reference-v1',front_sha256=digest(front),integrated_sha256=digest(integrated),cable_sha256=digest(cable),
        candidate_count=len(fc),common_profile_count=len(out),common_candidate_profile_count=len(fc)*len(out),
        common_geometry_evaluation_count=sum(len(x['geometry_results']) for x in out),
        cable_candidate_count=len(cable_results),relative_angles_deg=list(ANGLES),point_force_reference_N=LOAD,
        common_scenarios=out,cable_cases=cable_results,profiles=profiles,actual_assembled_stiffness=None,actual_TCP_accuracy=None,
        actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',mass_reference_is_exclusion=False,
        limitations=['Static small-deflection planar point-force strain-energy reference, only two represented tube spans and ideal independent rotational springs. No shear, torsion, web, end bridge, insert, shaft, bearing, interface, backlash, local joint compliance, self-weight or actual laminate properties. No verified upper/lower bounds on assembled compliance.',
            '70/140 GPa effective axial/bending modulus and independent versus ideal coupled tube sections are hypotheses, not catalogue or measured properties. Same artificial relative joint spring for all common profiles, not actual transmission stiffness; cable-only uses assumed full-strand EA reference and absolute spring coordinates.',
            'Eleven relative poses, worst force direction by matrix eigenvalue at each sampled pose; no continuous pose certificate or dynamic tracking/settling estimate. Payload plus tool point force magnitude only, no actual external wrench or payload COM eccentricity.',
            'Keep all 312 allocation candidates and all prior fronts. Partial compliance Pareto profiles do not establish physical or full-system dominance; no mass threshold, hardware approval or procurement release.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load('cad_harmonized_mechanical_front.json'),load('cad_integrated_link_allocations.json'),load('cad_tendon_drive_concept.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
