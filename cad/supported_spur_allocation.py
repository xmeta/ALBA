"""Support stock ownership sensitivity with moving-carrier spin correction.

All bearing mass is represented once, but ring mass allocation is hypothetical.
Not an installed BOM, verified mount, or capacity/oscillatory life result.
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
from integrated_elbow import model_from_rows,ring_allocation
from integrated_pareto import candidate,profile_result
from harmonized_mechanical_front import tracks,canonical_boxes,OBJECTIVES
from four_architecture_front import evaluate
from spur_elbow_reference import normal,stop
from direct_drive_reference import signed
from shared_cycle_kernel import PreparedCycles
from webbed_spur_reference import mesh_reference
from spur_supported_packaging import support_reference
from spur_support_evidence import observations,radial_reference,face_reference
from motor_catalogue_reference import observations as motor_observations

# Bearing effective spin fractions are sensitivity assumptions only.
# No claim of an inner-ring/ball/cage mass decomposition.
FRACTIONS=(.25,.75)

def support_rows(c,x,fraction,o):
    if type(fraction) is not float or fraction not in FRACTIONS:raise ValueError('spin fraction')
    x0=(240+x['placement']['pieces'][3]['xy'][0])/1000
    rows=[];spin=0.
    for s in c['stock_parts']:
        a=s['envelope'];r=ring_allocation(a['name'],'upper',s['mass_kg'],x0,a['ro_mm'],a['ri_mm'])
        _compare(r['I_com_kgm2'],s['polar_inertia_kgm2'],'support stock inertia')
        rows.append(r)
        if a['owner']=='spin':spin+=r['I_com_kgm2']
        elif a['owner']!='upper':raise ValueError('support owner')
    d,D,_=o['dimensions_mm'];M=o['mass_kg']
    for index in range(2):
        # Both fractions use the same full annulus polar inertia per mass,
        # so only effective spin varies; actual internal rotor inertia unknown.
        for name,share in (('effective_spin',fraction),('effective_fixed',1-fraction)):
            r=ring_allocation('support_bearing_'+str(index)+'_'+name,'upper',M*share,x0,D/2,d/2)
            rows.append(r)
            if name=='effective_spin':spin+=r['I_com_kgm2']
    _compare(sum(r['mass_kg'] for r in rows),c['represented_new_stock_mass_kg'],'catalogue pair mass addition')
    return rows,spin

def report(m,parent,offset,support,web,src,motors,*,cycle_reuse=True,verify_cycle_reuse=False,cycle_statistics=None):
    ph=digest(parent);oh=digest(offset);sh=digest(support);wh=digest(web)
    if support['study_version']!='alba-spur-support-evidence-v1' or support['offset_sha256']!=oh or support['parent_sha256']!=ph or support['observation_sha256']!=digest(src) or offset['web_sha256']!=wh or offset['parent_sha256']!=ph or offset['observation_sha256']!=digest(motors):
        raise ValueError('lineage')
    o,_=observations(src);obs=motor_observations(motors)
    pp=unique_map([x for x in parent['cases'] if x['scenario']=='G_tip_compact'],lambda x:(x['case_id'],x['design_id']),12)
    ls=unique_map(offset['layouts'],lambda x:tuple(x['source_identity']),288)
    cs=unique_map(offset['cases'],lambda x:tuple(x['source_identity']),864)
    wc=unique_map(web['cases'],lambda x:tuple(x['source_identity']),432)
    sl=unique_map(support['layouts'],lambda x:tuple(x['source_identity']),576)
    sc=unique_map(support['cases'],lambda x:tuple(x['source_identity']),1728)
    if set(sc)!={(*k,OD) for k in cs for OD in (32.,36.)} or set(sl)!={(*k,OD) for k in ls for OD in (32.,36.)} or {k[:-1] for k in cs}!=set(wc) or {k[:2] for k in cs}!=set(pp):raise ValueError('population')
    if verify_cycle_reuse and not cycle_reuse:raise ValueError('audit requires reuse')
    prepared=tracks();cycles=PreparedCycles(prepared) if cycle_reuse else None
    motion={k:canonical_boxes(v) for k,v in pp.items()}
    out=[];rank_rows=[]
    for k,s in sorted(sc.items()):
        x=cs[k[:-1]];lk=(*x['layout_identity'],k[-1]);layout=sl[lk];l=ls[lk[:-1]]
        if tuple(s['layout_identity'])!=lk or s['parent_candidate_id']!=x['id']:raise ValueError('support identity')
        g=wc[k[:-2]]['geometry'];N=k[3];motor=obs[k[2]]
        for frac in FRACTIONS:
            extra,spin=support_rows(layout['cartridge'],l,frac,o)
            rows=list(x['mass_ledger'])+extra
            unique_map(rows,lambda r:(r['owner'],r['name']),len(rows))
            alt,u,f=model_from_rows(m,rows);M=u[0]+f[0]
            _compare(list(f),x['fore_mass_com_I'],'fore unchanged')
            _compare(M,s['arithmetic_partial_mass_kg'],'mass addition')
            J=x['spin_polar_inertia_kgm2']+spin
            provider=cycles.candidate(alt,verify_cycle_reuse) if cycles is not None else signed
            cy=normal(alt,N,J,prepared,signed_fn=provider)
            st=[stop(alt,b,N,J) for b in motion[k[:2]] if b['kind']=='stop']
            matched=[a for a in cy if a['payload_kg']==a['setting_kg']]
            peak=max(cy,key=lambda a:a['motor_peak_shaft_Nm']);rms=max(matched,key=lambda a:a['motor_rms_shaft_Nm'])
            braking=max(st,key=lambda a:a['motor_shaft_triangle_Nm']);mesh_w=max(st,key=lambda a:a['transmitted_output_torque_triangle_Nm'])
            T=mesh_w['transmitted_output_torque_triangle_Nm'];mesh=mesh_reference(g,T)
            v=support_reference(l['placement'],mesh['normal_force_N'],T/N)
            speed=max(a['motor_relative_speed_triangle_rad_s'] for a in st)*30/math.pi
            # All added stock is on upper, so the planar distal load
            # and ideal gear load stay unchanged by this allocation.
            _compare(T,x['mesh_reference']['output_torque_triangle_Nm'],'unchanged distal mesh demand')
            common,detail=evaluate(m,rows,dict(upper_mass_com_I=list(u),fore_mass_com_I=list(f)),prepared,motion[k[:2]],(N,J),signed_fn=provider)
            if cycles is not None and provider.matched:raise ValueError('unconsumed matched cycle')
            _compare(common['max_stop_whole_moment_triangle_Nm'],max(a['shoulder_output_triangle_Nm'] for a in st),'common whole moment')
            metrics=dict(common,motor_peak_utilization=peak['motor_peak_shaft_Nm']/motor['peak_torque_Nm'],
                matched_motor_rms_utilization=rms['motor_rms_shaft_Nm']/motor['rated_torque_Nm'],
                motor_stop_triangle_utilization=braking['motor_shaft_triangle_Nm']/motor['peak_torque_Nm'])
            c=candidate('supported-spur-allocation',(*k,frac),metrics,dict(actual_qualified=None),sh)
            rank_rows.append(c)
            out.append(dict(c,parent_candidate_id=x['id'],support_source_identity=list(k),layout_identity=list(lk),
                assumed_effective_bearing_spin_mass_fraction=frac,added_rows=extra,added_spin_inertia_kgm2=spin,
                upper_mass_com_I=list(u),fore_mass_com_I=list(f),spin_polar_inertia_kgm2=J,
                cycle_count=len(cy),stop_count=len(st),cycle_results_sha256=digest(cy),stop_results_sha256=digest(st),
                comparison_detail=detail,normal_peak_witness=peak,matched_rms_witness=rms,stop_motor_witness=braking,stop_mesh_witness=mesh_w,
                mesh_reference=mesh,support_reference=v,
                bearing_references=dict(near=radial_reference(v['near_signed_reaction_N'],o,speed),far=radial_reference(abs(v['far_signed_reaction_N']),o,speed)),
                face_reference=face_reference(l['extension'],T),
                scalar_reference_met=all(metrics[k]<=1 for k in ('motor_peak_utilization','matched_motor_rms_utilization','motor_stop_triangle_utilization')),
                actual_mass_ownership_reconciled=False,actual_complete_BOM=None,actual_installed_mass_kg=None,actual_complete_cost_JPY=None))
    objectives={**OBJECTIVES,'motor_peak_utilization':'min','matched_motor_rms_utilization':'min','motor_stop_triangle_utilization':'min'}
    # Keep hypotheses separate: a designer cannot choose the unknown bearing
    # internal effective spin fraction as a design improvement.
    profiles=[profile_result('support_spin_'+str(f),objectives,(),
        'Conditional stock mass and dynamics at fixed hypothetical bearing spin fraction; no capacity or complete-system claim.',[r for r in out if r['assumed_effective_bearing_spin_mass_fraction']==f]) for f in FRACTIONS]
    if cycle_statistics is not None:cycle_statistics.update(cycles.statistics() if cycles is not None else dict(enabled=False))
    return dict(study_version='alba-supported-spur-allocation-v1',parent_sha256=ph,offset_sha256=oh,support_sha256=sh,web_sha256=wh,
        observation_sha256=digest(src),motor_observation_sha256=digest(motors),candidate_count=len(out),
        cycle_count=sum(x['cycle_count'] for x in out),stop_count=sum(x['stop_count'] for x in out),
        candidates=out,profiles=profiles,actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',mass_reference_is_exclusion=False,
        limitations=['Both NSK bearing masses and all three cartridge stock annuli added once to upper planar allocation at pinion center. Retain all old allowances, including possible overlap, until actual BOM reconciled. Full mount, retention, fasteners, actual seats and installed mass unknown.',
            'Bearing effective spin shares .25/.75 with full annulus inertia per unit mass are illustrative scenarios, not bounds or measured internal ring/ball/cage inertia. Spacer spins with shaft. Correct rigid-upper polar energy to absolute shaft spin once. Actual bearing internal motions unknown.',
            'Updated ideal planar demands and scalar motor rating comparisons only. Distal gear-load triangle unchanged when adding upper-only stock; no actual dynamic bearing/shaft load, axial preload, thermal, service life, stiffness or capacity claim. No verified mounting or physical adoption.',
            'Separate Pareto profiles at fixed spin hypotheses, no optimization over uncertainty, no mass cutoff, retain all upstream alternatives.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);p.add_argument('--no-cycle-reuse',action='store_true');p.add_argument('--verify-cycle-reuse',action='store_true');p.add_argument('--cycle-profile',type=Path);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    stats={}
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_evidence_mass_tip.json'),load('cad_positive_offset_spur.json'),load('cad_spur_support_evidence.json'),load('cad_webbed_spur_reference.json'),read_json(ROOT/'bom/spur_support_catalogue.json'),read_json(ROOT/'bom/motor_catalogue_observations.json'),cycle_reuse=not a.no_cycle_reuse,verify_cycle_reuse=a.verify_cycle_reuse,cycle_statistics=stats)
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
    if a.cycle_profile:
        a.cycle_profile.parent.mkdir(parents=True,exist_ok=True)
        a.cycle_profile.write_text(json.dumps(stats,indent=2,allow_nan=False)+'\n')
