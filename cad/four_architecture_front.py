"""Four-architecture common modeled moving-body reference.

Use identical tasks and ideal mechanical power conventions. Spur rotor/pinion
spin is corrected for the moving carrier. No complete installed comparison.
"""
import argparse
import itertools
import json
import math
import sys
from pathlib import Path
import numpy as np
from envelope import ROOT,load_model
sys.path.insert(0,str(ROOT/'optimization'))
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from coupled_support_lanes import unique_map
from integrated_elbow import model_from_rows
from direct_drive_reference import signed
from harmonized_mechanical_front import OBJECTIVES,COMPLETE,tracks,canonical_boxes,integrate_power
from shoulder_root_lightweight import root_load
from integrated_pareto import candidate,profile_result,id_for
from motor_catalogue_reference import RO_IDS
from spur_elbow_reference import MOTORS,RATIOS,WIDTHS
from webbed_spur_reference import WEB_THICKNESSES

def spin_power(w,a,N,J):
    """Derivative of J/2 * [(w1-N*(w2-w1))^2-w1^2]."""
    if type(N) is not int or N not in RATIOS or type(J) not in (int,float) or not math.isfinite(J) or J<=0:raise ValueError('spin reference')
    if w.shape!=a.shape or w.ndim!=2 or w.shape[1]!=2 or not np.all(np.isfinite(w)) or not np.all(np.isfinite(a)):raise ValueError('spin tracks')
    spin=(1+N)*w[:,0]-N*w[:,1]
    acc=(1+N)*a[:,0]-N*a[:,1]
    return J*(spin*acc-w[:,0]*a[:,0])

def evaluate(m,rows,ref,prepared,motion,spin=None,*,signed_fn=signed):
    unique_map(rows,lambda r:(r['owner'],r['name']),len(rows))
    alt,u,f=model_from_rows(m,rows)
    _compare(list(u),ref['upper_mass_com_I'],'upper mass properties')
    _compare(list(f),ref['fore_mass_com_I'],'fore mass properties')
    normal=[]
    for p,move,delta,t,q,w,a in prepared:
        correction=0. if spin is None else spin_power(w,a,*spin)
        for D in (0.,.25,1.):
            tau=signed_fn(alt,p,p,D,q,w,a)
            power=np.sum(tau*w,axis=1)+correction
            plus,minus,net=integrate_power(t,power)
            drag=2*D*abs(math.radians(delta[1]-delta[0]))
            if abs(net-drag)>1e-5:raise ValueError('closed cycle work')
            normal.append(dict(payload_kg=p,setting_kg=p,move=move,drag_Nm=D,sample_count=len(t),
                positive_net_mechanical_work_J=plus,negative_net_mechanical_work_magnitude_J=minus,
                signed_net_mechanical_work_J=net,quadrature_drag_residual_J=net-drag,
                peak_net_mechanical_power_W=float(max(0.,np.max(power)))))
    stops=[]
    for b in motion:
        if b['kind']!='stop':continue
        z=root_load(alt,b['payload_kg'],b['V'],b['a'])
        # Whole assembly external moment: correction to angular momentum
        # derivative along the virtual rigid rotation, not joint N² torque.
        extra=0. if spin is None else spin[0]*spin[1]*sum(b['a'])
        stops.append(dict(payload_kg=b['payload_kg'],setting_kg=b['setting_kg'],pose=b['pose'],ray=b['ray'],
            moving_force_triangle_N=z['planar_moving_mass_force_triangle_N'],
            whole_moment_triangle_Nm=z['gross_whole_assembly_moment_about_shoulder_triangle_Nm']+extra,
            spin_moment_triangle_increment_Nm=extra))
    if len(normal)!=24 or len(stops)!=192:raise ValueError('task count')
    witnesses={
        'max_matched_positive_net_mechanical_work_J':max(normal,key=lambda x:x['positive_net_mechanical_work_J']),
        'max_matched_net_mechanical_power_W':max(normal,key=lambda x:x['peak_net_mechanical_power_W']),
        'max_stop_moving_force_triangle_N':max(stops,key=lambda x:x['moving_force_triangle_N']),
        'max_stop_whole_moment_triangle_Nm':max(stops,key=lambda x:x['whole_moment_triangle_Nm'])}
    metrics=dict(moving_allocation_kg=u[0]+f[0])
    for k,field in zip(witnesses,('positive_net_mechanical_work_J','peak_net_mechanical_power_W','moving_force_triangle_N','whole_moment_triangle_Nm')):
        metrics[k]=witnesses[k][field]
    return metrics,dict(matched_cycle_count=len(normal),stop_count=len(stops),matched_cycles_sha256=digest(normal),stop_results_sha256=digest(stops),witnesses=witnesses)

def report(m,front,parent,integrated,direct,ro,spur,web,src):
    ph=digest(parent);ih=digest(integrated);dh=digest(direct);oh=digest(src);sh=digest(spur)
    for v,expected in (
        (front,dict(study_version='alba-harmonized-mechanical-front-v1',belt_sha256=ph,integrated_sha256=ih,direct_sha256=dh)),
        (ro,dict(study_version='alba-motor-catalogue-reference-v1',parent_sha256=ph,direct_sha256=dh,observation_sha256=oh)),
        (spur,dict(study_version='alba-spur-elbow-reference-v1',parent_sha256=ph,integrated_sha256=ih,observation_sha256=oh)),
        (web,dict(study_version='alba-webbed-spur-reference-v1',spur_sha256=sh,parent_sha256=ph,integrated_sha256=ih,observation_sha256=oh))):
        if any(v[k]!=e for k,e in expected.items()):raise ValueError('lineage')
    pp=unique_map([p for p in parent['cases'] if p['scenario']=='G_tip_compact'],lambda p:(p['case_id'],p['design_id']),12)
    ff=unique_map(front['candidates'],lambda x:(x['kind'],tuple(x['source_identity'])),312)
    if {k[0] for k in ff}!={'belt','cable','direct'} or [sum(k[0]==kind for k in ff) for kind in ('belt','cable','direct')]!=[72,96,144] or {k[1][:2] for k in ff}!=set(pp):raise ValueError('legacy population')
    rr=unique_map(ro['cases'],lambda x:tuple(x['source_identity']),48)
    ww=unique_map(web['cases'],lambda x:tuple(x['source_identity']),432)
    ss=unique_map(spur['cases'],lambda x:tuple(x['source_identity']),144)
    if set(rr)!={(*k,mid,owner) for k in pp for mid in RO_IDS for owner in (('upper','fore') if mid=='ro100-standard' else ('upper',))}:raise ValueError('RO population')
    if set(ss)!={(*k,mid,N,b) for k in pp for mid,N,b in itertools.product(MOTORS,RATIOS,WIDTHS)} or set(ww)!={(*k,t) for k in ss for t in (*WEB_THICKNESSES,k[-1])}:raise ValueError('spur population')
    out=[];prepared=tracks();motions={k:canonical_boxes(p) for k,p in pp.items()}
    def entry(kind,key,metrics,source,source_id,detail,ref,architecture):
        c=candidate(kind,key,metrics,dict(actual_qualified=None),source)
        if c['id']!=source_id:raise ValueError('candidate identity')
        if ref['actual_qualified'] is not False:raise ValueError('qualification scope')
        return dict(c,architecture=architecture,upstream_candidate_id=source_id,comparison_detail=detail,
            upper_mass_com_I=ref['upper_mass_com_I'],fore_mass_com_I=ref['fore_mass_com_I'])
    fh=digest(front)
    for (kind,key),x in sorted(ff.items()):
        # Reuse exactly the previously validated #93 common reference.
        metrics={k:x['metrics'][k] for k in OBJECTIVES}
        _compare(metrics['moving_allocation_kg'],x['upper_mass_com_I'][0]+x['fore_mass_com_I'][0],'legacy mass')
        out.append(entry(kind,key,metrics,fh,x['id'],dict(reused_common_reference=True,matched_cycle_count=24,stop_count=192),x,kind))
    rh=digest(ro);wh=digest(web)
    for kind,group,source,architecture in (('catalogue-ro',rr,rh,'direct'),('webbed-spur',ww,wh,'spur')):
        for key,x in sorted(group.items()):
            spin=None
            if kind=='webbed-spur':
                c=ss[key[:-1]]
                _compare(c['geometry'],x['geometry'],'spur geometry')
                if x['parent_case_id']!=c['id'] or x['reused_control']!=(key[-1]==key[-2]):raise ValueError('spur parent')
                spin=(key[3],x['geometry']['spin_polar_inertia_kgm2'])
            metrics,detail=evaluate(m,x['mass_ledger'],x,prepared,motions[key[:2]],spin)
            oldmass=x['moving_allocation_kg'] if kind=='catalogue-ro' else x['metrics']['moving_allocation_kg']
            _compare(metrics['moving_allocation_kg'],oldmass,'new mass')
            if spin is not None:_compare(metrics['max_stop_whole_moment_triangle_Nm'],x['metrics']['shoulder_stop_triangle_Nm'],'spur shoulder demand')
            detail.update(reused_common_reference=False,spin_correction=None if spin is None else dict(external_ratio=spin[0],rotor_pinion_inertia_kgm2=spin[1]),
                source_cycle_results_sha256=x.get('cycle_results_sha256'),source_stop_results_sha256=x.get('stop_results_sha256'))
            out.append(entry(kind,key,metrics,source,x['id'],detail,x,architecture))
    unique_map(out,lambda x:x['id'],792)
    profiles=[profile_result('four_architecture_modeled_mechanics',OBJECTIVES,(),
        'Identical matched tasks and ideal net mechanical work, spur moving-carrier spin included, transmission loss omitted in ALL cohorts.',out)]
    for a in ('belt','cable','direct','spur'):
        profiles.append(profile_result(a+'_modeled_mechanics',OBJECTIVES,(),'Same common reference, mechanism subset.',[x for x in out if x['architecture']==a]))
    profiles.append(profile_result('complete_system_evidence',COMPLETE,('actual_qualified',),'Complete actual evidence only; missing metrics are not imputed.',out))
    return dict(study_version='alba-four-architecture-front-v1',front_sha256=fh,parent_sha256=ph,integrated_sha256=ih,direct_sha256=dh,ro_sha256=rh,spur_sha256=sh,web_sha256=wh,observation_sha256=oh,
        candidate_count=len(out),reused_candidate_count=312,new_candidate_count=480,new_matched_cycle_count=480*24,new_stop_count=480*192,
        candidates=out,profiles=profiles,complete_system_front_ids=profiles[-1]['ranking']['conditional_front_ids'],
        hardware_verified_front_ids=[],actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',mass_reference_is_exclusion=False,
        limitations=['792 represented allocation candidates: 312 previous common cases, 48 distinct catalogue-RO allocations, 432 spur stock cases (including 144 full-width controls exactly once). Catalogue proxy comparisons without mass substitution are not separate candidates.',
            'Identical modeled links/tool/payload, normal balancer and relative drag assumptions; no separate base/drive extras. Spur corrects rotor and pinion rigid-upper spin, includes their centers and wheel inertia. No transmission loss in any common metric; not actual electrical energy, torque speed or full system dynamics. All stop triangles are conditional full-gravity boxes, not stopping certification.',
            'Preserve architecture-specific prior results for actual questions of scalar motor burden, gear mesh, cable EA, assumed TCP compliance and partial purchase price. No numerical transfer of unlike stiffness/strength/cost values into common axes. Dominance here does not justify discarding a design; incomplete actual objectives remain null. No fixed mass goal or hardware authority.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_harmonized_mechanical_front.json'),load('cad_evidence_mass_tip.json'),load('cad_integrated_link_allocations.json'),load('cad_direct_drive_reference.json'),load('cad_motor_catalogue_reference.json'),load('cad_spur_elbow_reference.json'),load('cad_webbed_spur_reference.json'),read_json(ROOT/'bom/motor_catalogue_observations.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
