"""Harmonized link-only mechanical work and load comparisons for three architectures.

No drive capacity, electrical efficiency, actual installed mass, or physical
qualification is inferred from these conditional common references.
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
from integrated_elbow import model_from_rows,MOVES
from coupled_support_lanes import unique_map
from direct_drive_reference import signed,coordinates,MASSES,SPLITS,RADII
from system_trade import trajectory
from shoulder_root_lightweight import root_load
from focus_equal_task import TASKS
from uncertain_smooth_stop import POSES,DIRECTIONS,VELOCITY_ERROR
from evidence_mass_tip import SCENARIOS
from tendon_drive_concept import DIAMETERS,WALLS,boxes
from integrated_pareto import candidate,profile_result,UNKNOWN,FULL

OBJECTIVES={'moving_allocation_kg':'min','max_matched_positive_net_mechanical_work_J':'min',
    'max_matched_net_mechanical_power_W':'min','max_stop_moving_force_triangle_N':'min',
    'max_stop_whole_moment_triangle_Nm':'min'}
COMPLETE={**OBJECTIVES,**{k:FULL[k] for k in UNKNOWN}}

def integrate_power(t,p):
    """Exact positive/negative areas of piecewise-linear sampled power."""
    t=np.asarray(t,dtype=float);p=np.asarray(p,dtype=float)
    if t.ndim!=1 or t.shape!=p.shape or len(t)<2 or not np.all(np.isfinite(t)) or not np.all(np.isfinite(p)) or not np.all(np.diff(t)>0):
        raise ValueError('invalid sampled power')
    a,b=p[:-1],p[1:];dt=np.diff(t);pos=np.maximum(a,0)+np.maximum(b,0)
    both=(a>=0)&(b>=0);cross=((a<0)&(b>0))|((a>0)&(b<0))
    area=np.zeros(len(dt));area[both]=dt[both]*pos[both]/2
    area[cross]=dt[cross]*pos[cross]**2/(2*np.abs(a[cross]-b[cross]))
    positive=float(np.sum(area));signed_work=float(np.sum(dt*(a+b)/2))
    return positive,max(0.,positive-signed_work),signed_work

def canonical_boxes(parent):
    motion=boxes(parent)
    stops=unique_map([b for b in motion if b['kind']=='stop'],lambda b:(b['payload_kg'],b['setting_kg'],tuple(b['pose']),tuple(b['ray'])),192)
    expected={}
    for (p,v,T),setting,pose,ray in itertools.product(TASKS,(0.,3.,5.),POSES,DIRECTIONS):
        V=[abs(v*x)+VELOCITY_ERROR for x in ray]
        expected[p,setting,tuple(pose),tuple(ray)]=(V,[1.5*x/T for x in V])
    if set(expected)!=set(stops):raise ValueError('stop identity')
    for k,b in stops.items():
        _compare(b['V'],expected[k][0],'stop speed');_compare(b['a'],expected[k][1],'stop acceleration')
    return motion

def tracks():
    out=[]
    for p,T,dwell in ((3.,.5,1.),(5.,.65,2.35)):
        t=np.linspace(0.,T,1001)
        times=np.concatenate((t,[T+dwell],T+dwell+t[1:],[2*(T+dwell)]))
        def join(x,reverse=False):
            return np.concatenate((x,x[-1:],(-x[::-1] if reverse else x[::-1])[1:],x[:1]),axis=0)
        for move,delta in MOVES.items():
            q,w,a=trajectory(T,delta)
            out.append((p,move,delta,times,join(q),join(w,True),join(a)))
    return out

def normal(m,kind,prepared):
    out=[]
    for p,move,delta,t,q,w,a in prepared:
        for setting,D in itertools.product((0.,3.,5.),(0.,.25,1.)):
            tau=signed(m,p,setting,D,q,w,a)
            Q,V=coordinates(tau,w,'relative' if kind=='direct' else 'absolute')
            power=np.sum(tau*w,axis=1)
            err=float(np.max(np.abs(power-np.sum(Q*V,axis=1))))
            if err>1e-10:raise ValueError('power identity')
            Wplus,Wminus,net=integrate_power(t,power)
            # Closed ideal rigid cycle: kinetic and gravitational/balancer
            # potential return to their initial values; only drag dissipates.
            drag=2*D*abs(math.radians(delta[1]-delta[0]))
            out.append(dict(payload_kg=p,setting_kg=setting,drag_Nm=D,move=move,
                sample_count=len(t),duration_s=float(t[-1]),positive_net_mechanical_work_J=Wplus,
                negative_net_mechanical_work_magnitude_J=Wminus,signed_net_mechanical_work_J=net,
                ideal_closed_cycle_drag_work_J=drag,quadrature_drag_residual_J=net-drag,
                peak_net_mechanical_power_W=float(max(0.,np.max(power))),
                peak_net_regeneration_reference_W=float(max(0.,-np.min(power))),
                virtual_work_error_W=err))
    return out

def evaluate(m,kind,rows,ref,prepared,parent):
    unique_map(rows,lambda r:(r['owner'],r['name']),len(rows))
    alt,u,f=model_from_rows(m,rows)
    for value in (*u,*f):
        if not math.isfinite(value):raise ValueError('mass moments')
    _compare(list(u),ref['upper_mass_com_I'],'upper mass')
    _compare(list(f),ref['fore_mass_com_I'],'fore mass')
    cyc=normal(alt,kind,prepared)
    stops=[]
    for b in canonical_boxes(parent):
        if b['kind']!='stop':continue
        z=root_load(alt,b['payload_kg'],b['V'],b['a'])
        stops.append(dict(payload_kg=b['payload_kg'],setting_kg=b['setting_kg'],pose=b['pose'],ray=b['ray'],
            moving_force_triangle_N=z['planar_moving_mass_force_triangle_N'],
            whole_moment_triangle_Nm=z['gross_whole_assembly_moment_about_shoulder_triangle_Nm']))
    matched=[x for x in cyc if x['payload_kg']==x['setting_kg']]
    metrics=dict(moving_allocation_kg=u[0]+f[0],
        max_matched_positive_net_mechanical_work_J=max(x['positive_net_mechanical_work_J'] for x in matched),
        max_matched_net_mechanical_power_W=max(x['peak_net_mechanical_power_W'] for x in matched),
        max_stop_moving_force_triangle_N=max(x['moving_force_triangle_N'] for x in stops),
        max_stop_whole_moment_triangle_Nm=max(x['whole_moment_triangle_Nm'] for x in stops))
    return metrics,cyc,stops

def report(m,belt,cable,direct,integrated):
    if (belt['study_version'],cable['study_version'],direct['study_version'])!=('alba-evidence-mass-tip-v1','alba-tendon-drive-concept-v1','alba-direct-drive-reference-v1'):raise ValueError('version')
    bd=digest(belt);cd=digest(cable);dd=digest(direct);idg=digest(integrated)
    if any(x['parent_sha256']!=bd for x in (cable,direct)) or any(x['integrated_sha256']!=idg for x in (belt,cable,direct)):raise ValueError('lineage')
    pp=unique_map(belt['cases'],lambda x:(x['case_id'],x['design_id'],x['scenario']),72)
    gg=unique_map([x for x in integrated['cases'] if x['architecture']=='cross' and x['design_id']!='control'],lambda x:(x['case_id'],x['design_id']),12)
    keys=set(gg)
    if set(pp)!={(a,b,s[0]) for (a,b),s in itertools.product(keys,SCENARIOS)}:raise ValueError('belt population')
    cc=unique_map(cable['cases'],lambda x:(x['case_id'],x['design_id'],x['diameter_mm'],x['shell_wall_mm']),96)
    if set(cc)!={(a,b,d,w) for (a,b),d,w in itertools.product(keys,DIAMETERS,WALLS)}:raise ValueError('cable population')
    rr=unique_map([x for x in direct['cases'] if x['kind']=='relative'],lambda x:(x['case_id'],x['design_id'],x['package']['active_package_mass_kg'],x['package']['rotor_mass_fraction'],x['package']['outer_radius_mm']),144)
    controls=unique_map([x for x in direct['cases'] if x['kind']=='absolute'],lambda x:(x['case_id'],x['design_id']),12)
    if len(direct['cases'])!=156 or set(controls)!=keys or set(rr)!={(a,b,M,f,R) for (a,b),M,f,R in itertools.product(keys,MASSES,SPLITS,RADII)}:raise ValueError('direct population')
    for k,c in controls.items():_compare(c['mass_ledger'],pp[*k,'G_tip_compact']['mass_ledger'],'direct control')
    prepared=tracks();out=[]
    for kind,group,source in (('belt',pp,bd),('cable',cc,cd),('direct',rr,dd)):
        for key,x in sorted(group.items()):
            p=pp[key] if kind=='belt' else pp[*key[:2],'G_tip_compact']
            rows=x['updated_mass_ledger'] if kind=='cable' else x['mass_ledger']
            ref=x['reconciliation'] if kind=='belt' else x
            z,cyc,stops=evaluate(m,kind,rows,ref,prepared,p)
            mass=ref['moving_link_allocation_kg'] if kind=='belt' else x['updated_mass_kg'] if kind=='cable' else x['moving_allocation_kg']
            _compare(z['moving_allocation_kg'],mass,'mass conservation')
            c=candidate(kind,key,z,dict(actual_qualified=None),source)
            out.append(dict(c,upstream_J1_candidate_id=gg[key[:2]]['J1_candidate_id'],
                upper_mass_com_I=ref['upper_mass_com_I'],fore_mass_com_I=ref['fore_mass_com_I'],
                cycles=cyc,stops=stops))
    profiles=[profile_result('harmonized_link_only',OBJECTIVES,(),'All three architectures; common link-only reference, no drive extras.',out)]
    for kind in ('belt','cable','direct'):
        profiles.append(profile_result(kind+'_link_only',OBJECTIVES,(),'Same references, architecture-specific subset.',[x for x in out if x['kind']==kind]))
    profiles.append(profile_result('complete_system_evidence',COMPLETE,('actual_qualified',),'Actual complete metrics required.',out))
    return dict(study_version='alba-harmonized-mechanical-front-v1',belt_sha256=bd,cable_sha256=cd,direct_sha256=dd,integrated_sha256=idg,
        candidate_count=len(out),cycle_count=sum(len(x['cycles']) for x in out),stop_count=sum(len(x['stops']) for x in out),
        mass_reference_is_exclusion=False,candidates=out,profiles=profiles,
        complete_system_front_ids=profiles[-1]['ranking']['conditional_front_ids'],hardware_verified_front_ids=[],
        actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['All 312 distinct allocation candidates retained; twelve duplicated direct controls checked but not counted twice. Link-only absolute rigid-body mechanics; no base or separate drive inertia, electrical or motor efficiency, actual stopping, external load or actual integrated balancer evidence.',
            'Positive part of TOTAL signed generalized mechanical power is coordinate invariant, unlike sum of per-output positive parts. Integrated via piecewise-linear samples; not electrical energy or feasible regeneration sharing. Closed-cycle drag residual is numerical diagnostic.',
            'Common demand front is limited to these objectives, not complete performance ranking. All architecture-specific prior fronts remain useful; dominated candidates are preserved. No mass cutoff, imputed prices or missing metrics, hardware approval.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_evidence_mass_tip.json'),load('cad_tendon_drive_concept.json'),load('cad_direct_drive_reference.json'),load('cad_integrated_link_allocations.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
