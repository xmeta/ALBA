"""Relative-joint direct-drive demand sensitivity, not a selected motor.

Use the same rigid moving-link task for absolute-drive controls and
relative-drive conceptual packages. No installed mass/torque capability,
electrical model, verified fit, or motor/brake/stop release.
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
from pareto import ISSUE_GROUPS,rank
from transmission_evidence_ledger import read_json
from integrated_elbow import ring_allocation,model_from_rows,MOVES
from coupled_support_lanes import unique_map
from system_trade import trajectory
from tendon_drive_concept import REMOVED,boxes

MASSES=(.15,.25,.4)
SPLITS=(.25,.5)
RADII=(35.,45.)
INTERFACE=.02

def package(mass,fraction,R,hub):
    if any(type(x) not in (int,float) or not math.isfinite(x) for x in (mass,fraction,R,hub)) or mass not in MASSES or fraction not in SPLITS or R not in RADII or not 0<hub<R-5:raise ValueError('package scope')
    r=(hub+R)/2
    # Effective uniform annulus mass proxies, not motor material or actual
    # electromagnetic sizing. 0.5 mm radial airgap and 20 mm active length
    # are illustrative; mounting/lead/cooling/retention not established.
    rows=[ring_allocation('direct_rotor_allocation','fore',mass*fraction,0.,r-.25,hub),
          ring_allocation('direct_stator_allocation','upper',mass*(1-fraction),.24,R,r+.25),
          ring_allocation('direct_upper_interface_allocation','upper',INTERFACE/2,.24,R,hub),
          ring_allocation('direct_fore_interface_allocation','fore',INTERFACE/2,0.,R,hub)]
    return rows,dict(active_package_mass_kg=mass,rotor_mass_fraction=fraction,outer_radius_mm=R,
        hub_radius_mm=hub,airgap_center_radius_mm=r,airgap_mm=.5,active_length_mm=20.,
        rotor_annulus_mm=[hub,r-.25],stator_annulus_mm=[r+.25,R],
        axial_interval_mm=[-10.,10.],interface_allowance_kg=INTERFACE,
        actual_motor_sku=None,actual_mount_geometry=None,actual_torque_capacity_Nm=None,
        actual_rotor_inertia_kgm2=None,actual_clearance_mm=None,actual_cost_JPY=None)

def coefficients(m,p):
    u=m.arm;mt=p+u.tool_mass
    S=u.m1*u.c1+(u.m2+mt)*u.L1;D=u.m2*u.c2+mt*u.L2
    return (u.I1+u.m1*u.c1**2+(u.m2+mt)*u.L1**2,
            u.I2+u.m2*u.c2**2+mt*u.L2**2,u.L1*D,9.81*S,9.81*D)

def coordinates(tau,w,kind):
    if kind=='absolute':return tau,w
    if kind!='relative':raise ValueError('coordinate scope')
    # phi=(q1,q1+q2); virtual work gives (tau1+tau2,tau2).
    return np.column_stack((tau[:,0]+tau[:,1],tau[:,1])),np.column_stack((w[:,0],w[:,1]-w[:,0]))

def signed(m,p,setting,drag,q,w,a):
    A,B,H,G1,G2=coefficients(m,p)
    delta=q[:,0]-q[:,1];c=np.cos(delta);s=np.sin(delta)
    G=np.array([G1,G2])-9.81*m.balancer.payload_compensation_fraction*setting*np.array([m.arm.L1,m.arm.L2])
    D=np.where(np.abs(w[:,1]-w[:,0])>1e-8,drag*np.sign(w[:,1]-w[:,0]),0.)
    return np.column_stack((A*a[:,0]+H*(c*a[:,1]+s*w[:,1]**2)+G[0]*np.cos(q[:,0])-D,
        B*a[:,1]+H*(c*a[:,0]-s*w[:,0]**2)+G[1]*np.cos(q[:,1])+D))

def samples(m,kind):
    out=[]
    for p,T,dwell in ((3.,.5,1.),(5.,.65,2.35)):
        t=np.linspace(0.,T,1001)
        times=np.concatenate((t,[T+dwell],T+dwell+t[1:],[2*(T+dwell)]))
        dt=np.diff(times)
        def join(x,reverse=False):
            return np.concatenate((x,x[-1:],(-x[::-1] if reverse else x[::-1])[1:],x[:1]),axis=0)
        for name,delta in MOVES.items():
            q,w,a=trajectory(T,delta)
            q,w,a=join(q),join(w,True),join(a)
            for setting,drag in itertools.product((0.,3.,5.),(0.,.25,1.)):
                tau=signed(m,p,setting,drag,q,w,a)
                Q,V=coordinates(tau,w,kind)
                power=Q*V
                err=float(np.max(np.abs(np.sum(power,axis=1)-np.sum(tau*w,axis=1))))
                if err>1e-10:raise ValueError('virtual work')
                rms=np.sqrt(np.sum(dt[:,None]*(Q[:-1]**2+Q[1:]**2)/2,axis=0)/times[-1])
                # Sample-trapezoid positive mechanical work per output;
                # not electrical energy, no regeneration-sharing credit.
                positive=np.maximum(power,0.)
                work=np.sum(dt[:,None]*(positive[:-1]+positive[1:])/2,axis=0)
                out.append(dict(payload_kg=p,setting_kg=setting,drag_Nm=drag,move=name,
                    sample_count=len(times),cycle_duration_s=float(times[-1]),
                    output_peak_torque_Nm=np.max(np.abs(Q),axis=0).tolist(),
                    output_rms_torque_Nm=rms.tolist(),output_peak_speed_rad_s=np.max(np.abs(V),axis=0).tolist(),
                    output_positive_mechanical_work_J=work.tolist(),
                    total_signed_power_identity_max_error_W=err))
    return out

def stop_reference(m,b,kind):
    p=b['payload_kg'];V=b['V'];a=b['a']
    A,B,H,G1,G2=coefficients(m,p)
    h1=math.hypot(a[0],V[0]**2);h2=math.hypot(a[1],V[1]**2)
    # No balancer credit; full gravity and 1 Nm relative drag per axis.
    # The relative shoulder output cancels that internal drag exactly.
    q1=A*a[0]+H*h2+G1;q2=B*a[1]+H*h1+G2
    return dict(payload_kg=p,setting_kg=b['setting_kg'],pose=b['pose'],ray=b['ray'],
        output_torque_triangle_Nm=[q1+1.,q2+1.] if kind=='absolute' else [q1+q2,q2+1.],
        output_speed_triangle_rad_s=list(V) if kind=='absolute' else [V[0],V[0]+V[1]])

def summarize(m,kind,parent):
    cycles=samples(m,kind)
    stops=[stop_reference(m,b,kind) for b in boxes(parent) if b['kind']=='stop']
    matched=[x for x in cycles if x['payload_kg']==x['setting_kg']]
    def per_axis(rows,field):return [max(x[field][i] for x in rows) for i in (0,1)]
    return dict(cycles=cycles,stops=stops,metrics=dict(
        peak_output_torque_Nm=per_axis(cycles,'output_peak_torque_Nm'),
        matched_output_rms_Nm=per_axis(matched,'output_rms_torque_Nm'),
        peak_output_speed_rad_s=per_axis(cycles,'output_peak_speed_rad_s'),
        stop_output_torque_triangle_Nm=per_axis(stops,'output_torque_triangle_Nm'),
        stop_output_speed_triangle_rad_s=per_axis(stops,'output_speed_triangle_rad_s'),
        max_matched_positive_mechanical_work_J=max(sum(x['output_positive_mechanical_work_J']) for x in matched)))

def report(m,parent,integrated):
    if parent['integrated_sha256']!=digest(integrated) or parent['study_version']!='alba-evidence-mass-tip-v1':raise ValueError('lineage')
    focus=unique_map([x for x in parent['cases'] if x['scenario']=='G_tip_compact'],lambda x:(x['case_id'],x['design_id']),12)
    gs=unique_map([x for x in integrated['cases'] if x['architecture']=='cross' and x['design_id']!='control'],lambda x:(x['case_id'],x['design_id']),12)
    if set(focus)!=set(gs):raise ValueError('parent identities')
    out=[]
    for key,p in sorted(focus.items()):
        old=p['mass_ledger'];by=unique_map(old,lambda x:(x['owner'],x['name']),len(old))
        removed=[by[k] for k in sorted(REMOVED)]
        kept=[r for r in old if (r['owner'],r['name']) not in REMOVED]
        hub=next(x['ri'] for x in gs[key]['geometry']['revised_elbow_annular_stations'] if x['name']=='web')
        for spec in (None,*itertools.product(MASSES,SPLITS,RADII)):
            kind='absolute' if spec is None else 'relative'
            if spec is None:rows=old;geo=None
            else:
                new,geo=package(*spec,hub);rows=kept+new
            unique_map(rows,lambda x:(x['owner'],x['name']),len(rows))
            alt,u,f=model_from_rows(m,rows)
            M=u[0]+f[0]
            if spec is None:
                _compare(list(u),p['reconciliation']['upper_mass_com_I'],'control upper')
                _compare(list(f),p['reconciliation']['fore_mass_com_I'],'control fore')
            else:_compare(M,p['reconciliation']['moving_link_allocation_kg']-sum(r['mass_kg'] for r in removed)+spec[0]+INTERFACE,'allocation conservation')
            z=summarize(alt,kind,p);v=z['metrics']
            cid=json.dumps([*key,kind,spec],separators=(',',':'))
            out.append(dict(id=cid,case_id=key[0],design_id=key[1],kind=kind,package=geo,
                moving_allocation_kg=M,upper_mass_com_I=list(u),fore_mass_com_I=list(f),mass_ledger=rows,
                removed_row_ids=[] if spec is None else [list(k) for k in sorted(REMOVED)],
                required_elbow_peak_torque_density_Nm_kg=None if spec is None else v['peak_output_torque_Nm'][1]/spec[0],
                required_elbow_stop_torque_density_Nm_kg=None if spec is None else v['stop_output_torque_triangle_Nm'][1]/spec[0],
                actual_complete_BOM=None,actual_installed_mass_kg=None,actual_cost_JPY=None,
                actual_qualified=False,**z))
    # Compare output demand only in each architecture; separate virtual
    # work invariant and no invented efficiency/capacity. Required torque
    # density is a design burden, not measured motor performance.
    profiles=[]
    for kind in ('absolute','relative'):
        objectives={'moving_allocation_kg':'min','shoulder_peak_Nm':'min','elbow_peak_Nm':'min',
            'shoulder_stop_Nm':'min','elbow_stop_Nm':'min','matched_work_J':'min','elbow_speed_rad_s':'min'}
        if kind=='relative':objectives['required_elbow_stop_density_Nm_kg']='min'
        p=dict(id=kind+'_output_demand_reference',objectives=objectives,screens=[])
        cand=[]
        for x in out:
            if x['kind']!=kind:continue
            v=x['metrics']
            metrics=dict(moving_allocation_kg=x['moving_allocation_kg'],shoulder_peak_Nm=v['peak_output_torque_Nm'][0],
                elbow_peak_Nm=v['peak_output_torque_Nm'][1],shoulder_stop_Nm=v['stop_output_torque_triangle_Nm'][0],
                elbow_stop_Nm=v['stop_output_torque_triangle_Nm'][1],matched_work_J=v['max_matched_positive_mechanical_work_J'],
                elbow_speed_rad_s=v['peak_output_speed_rad_s'][1])
            if kind=='relative':metrics['required_elbow_stop_density_Nm_kg']=x['required_elbow_stop_torque_density_Nm_kg']
            cand.append(dict(id=x['id'],profile=p['id'],metrics=metrics,screens={},physical_issue_groups={k:'OPEN' for k in ISSUE_GROUPS}))
        profiles.append(dict(profile=p,candidates=cand,ranking=rank(p,cand)))
    return dict(study_version='alba-direct-drive-reference-v1',parent_sha256=digest(parent),integrated_sha256=digest(integrated),
        case_count=len(out),cycle_count=sum(len(x['cycles']) for x in out),stop_count=sum(len(x['stops']) for x in out),
        mass_reference_is_exclusion=False,cases=out,profiles=profiles,actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Relative direct-drive package mass and uniform annular inertia allocation only, no actual motor design or electromagnetic capability. Existing support, rotor extension, attachments, service and carrier rows retained. Interface allowance not dimensioned; actual overlap/thermal/retention/guarding OPEN.',
            'Both controls and relative concepts use link-only rigid-body dynamics, excluding all base/pulley/drive extras and separate motor rotor inertia; direct rotor proxy included once in fore link. Normal balancer support and relative drag retained; no claim of real balancer integration.',
            'Output torque/speed and mechanical work, not electrical power/efficiency or actual motor capacity. Stop triangles use same motion boxes, full gravity and no balancer credit; not stop proof. Positive mechanical work sampled per output, not net electrical energy.',
            'Separate architecture-specific demand fronts, not full-system performance or cost dominance. No mass cutoff, actual motor/BOM/fit/stiffness/thermal/fault/lifetime evidence, or hardware release.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_evidence_mass_tip.json'),load('cad_integrated_link_allocations.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
