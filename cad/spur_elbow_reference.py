"""External spur gear elbow concept with moving motor and coupled rotor inertia.

Dimensioned stock proxies and catalogue torque comparisons only. No tooth,
shaft, bearing, brake, fit, thermal, or operational qualification.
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
from direct_drive_reference import coefficients,signed
from harmonized_mechanical_front import tracks,canonical_boxes,integrate_power
from motor_catalogue_reference import observations
from tendon_drive_concept import REMOVED
from integrated_pareto import candidate,profile_result

MOTORS=('ro80-lite','ro100-lite')
RATIOS=(2,3,5)
WIDTHS=(6.,10.)
MODULE=1.5
PINION=20
DENSITY=7850.
ETA=.95
MOUNT=.02

def gear_blank(teeth,bore,width):
    # Full tip-circle annular stock, not exact involute gear volume.
    R=MODULE*(teeth+2)/2
    root=MODULE*(teeth-2.5)/2
    if not 0<bore<root<R or width not in WIDTHS:raise ValueError('gear blank geometry')
    M=math.pi*(R*R-bore*bore)*width*DENSITY*1e-9
    J=M*(R*R+bore*bore)/2e6
    return dict(teeth=teeth,pitch_radius_mm=MODULE*teeth/2,root_radius_reference_mm=root,
        outer_radius_mm=R,bore_radius_mm=bore,face_width_mm=width,blank_mass_kg=M,blank_polar_inertia_kgm2=J)

def layout(obs,N,width,hub):
    if obs['id'] not in MOTORS or type(N) is not int or N not in RATIOS or width not in WIDTHS or hub not in (20.5,23.):raise ValueError('layout scope')
    pin=gear_blank(PINION,6.,width);wheel=gear_blank(PINION*N,hub,width)
    center=pin['pitch_radius_mm']+wheel['pitch_radius_mm']
    x=.24-center/1000;R=obs['outer_diameter_mm']/2000
    def row(name,owner,mass,pos,I,basis):
        return dict(name=name,owner=owner,mass_kg=mass,x_m=pos,I_com_kgm2=I,basis=basis)
    rows=[row('spur_motor_stator','upper',obs['stator_mass_kg'],x,obs['stator_mass_kg']*R*R/2,'uniform disk inertia reference'),
        row('spur_motor_rotor','upper',obs['rotor_mass_kg'],x,obs['rotor_inertia_kgm2'],'catalogue rotor inertia; corrected spin kinematics separately'),
        row('spur_pinion_blank','upper',pin['blank_mass_kg'],x,pin['blank_polar_inertia_kgm2'],'full steel tip-circle annulus'),
        row('spur_wheel_blank','fore',wheel['blank_mass_kg'],0.,wheel['blank_polar_inertia_kgm2'],'full steel tip-circle annulus'),
        row('spur_motor_mount_allowance','upper',MOUNT/2,x,MOUNT/2*R*R/2,'undimensioned mounting mass'),
        row('spur_output_mount_allowance','fore',MOUNT/2,0.,MOUNT/2*(wheel['outer_radius_mm']/1000)**2/2,'undimensioned mounting mass')]
    _compare(obs['rotor_mass_kg']+obs['stator_mass_kg'],obs['kit_mass_kg'],'motor kit')
    J=obs['rotor_inertia_kgm2']+pin['blank_polar_inertia_kgm2']
    return rows,dict(module_mm=MODULE,ratio=N,rotation_sign=-1,center_distance_mm=center,
        motor_axis_upper_x_m=x,pinion=pin,wheel=wheel,assumed_efficiency=ETA,spin_polar_inertia_kgm2=J,
        motor_outer_diameter_mm=obs['outer_diameter_mm'],motor_axial_reference_mm=obs['axial_envelope_reference_mm'],
        gear_plane_z_mm=None,actual_tooth_geometry=None,actual_fit=None,actual_gear_strength=None,
        actual_backlash=None,actual_mount=None,actual_installed_cost_JPY=None)

def torques(tau,w,a,N,J,eta):
    """Rotor/pinion spin absolute w1-N*(w2-w1); upper ledger includes J*w1²/2.

    Relative coordinates q=(phi1,phi2-phi1). Correct the baseline kinetic
    energy by J/2*(spin²-w1²). Motor speed is relative to moving stator.
    Directional loss acts only on transmitted output work, not rotor energy.
    """
    rel=w[:,1]-w[:,0];ar=a[:,1]-a[:,0]
    wm=-N*rel
    spin_acc=a[:,0]-N*ar
    q1=tau[:,0]+tau[:,1]-N*J*ar
    load=tau[:,1]
    ideal=-load/N+J*spin_acc
    # At zero relative speed use ideal transmission torque (no static loss).
    factor=np.where(abs(rel)<=1e-8,1.,np.where(load*rel>=0.,1/eta,eta))
    shaft=-load/N*factor+J*spin_acc
    correction=J*(spin_acc*(w[:,0]+wm)-a[:,0]*w[:,0])
    ideal_power=q1*w[:,0]+ideal*wm
    expected=np.sum(tau*w,axis=1)+correction
    err=float(np.max(abs(ideal_power-expected)))
    if err>1e-10:raise ValueError('virtual work correction')
    loss=(shaft-ideal)*wm
    if np.min(loss)<-1e-10:raise ValueError('negative transmission dissipation')
    return q1,shaft,wm,ideal_power,loss,err

def normal(m,N,J,prepared,*,signed_fn=signed):
    out=[]
    for p,move,delta,t,q,w,a in prepared:
        dt=np.diff(t)
        for setting,D in itertools.product((0.,3.,5.),(0.,.25,1.)):
            tau=signed_fn(m,p,setting,D,q,w,a)
            q1,shaft,wm,power,loss,err=torques(tau,w,a,N,J,ETA)
            rms=lambda z:float(np.sqrt(np.sum(dt*(z[:-1]**2+z[1:]**2)/2)/t[-1]))
            Wplus,_,net=integrate_power(t,power+loss)
            _,_,losswork=integrate_power(t,loss)
            drag=2*D*abs(math.radians(delta[1]-delta[0]))
            out.append(dict(payload_kg=p,setting_kg=setting,move=move,drag_Nm=D,sample_count=len(t),
                shoulder_peak_output_Nm=float(np.max(abs(q1))),shoulder_rms_output_Nm=rms(q1),
                motor_peak_shaft_Nm=float(np.max(abs(shaft))),motor_rms_shaft_Nm=rms(shaft),
                motor_peak_relative_speed_rad_s=float(np.max(abs(wm))),
                positive_total_mechanical_input_work_J=Wplus,transmission_loss_reference_J=losswork,
                net_work_residual_J=net-losswork-drag,virtual_work_error_W=err))
    return out

def stop(m,b,N,J):
    A,B,H,G1,G2=coefficients(m,b['payload_kg']);V=b['V'];a=b['a']
    q1=A*a[0]+H*math.hypot(a[1],V[1]**2)+G1
    q2=B*a[1]+H*math.hypot(a[0],V[0]**2)+G2
    # Full gravity, internal relative drag 1 Nm, no compensation credit.
    # Coupled spin acceleration and shoulder correction bounded separately.
    return dict(payload_kg=b['payload_kg'],setting_kg=b['setting_kg'],pose=b['pose'],ray=b['ray'],
        shoulder_output_triangle_Nm=q1+q2+N*J*(a[0]+a[1]),
        motor_shaft_triangle_Nm=(q2+1)/(N*ETA)+J*((1+N)*a[0]+N*a[1]),
        motor_relative_speed_triangle_rad_s=N*(V[0]+V[1]),
        transmitted_output_torque_triangle_Nm=q2+1)

def report(m,parent,integrated,src):
    if parent['study_version']!='alba-evidence-mass-tip-v1' or parent['integrated_sha256']!=digest(integrated):raise ValueError('lineage')
    focus=unique_map([x for x in parent['cases'] if x['scenario']=='G_tip_compact'],lambda x:(x['case_id'],x['design_id']),12)
    gs=unique_map([x for x in integrated['cases'] if x['architecture']=='cross' and x['design_id']!='control'],lambda x:(x['case_id'],x['design_id']),12)
    if set(focus)!=set(gs):raise ValueError('parent identities')
    obs=observations(src);prepared=tracks();out=[];rank_rows=[]
    for key,p in sorted(focus.items()):
        old=p['mass_ledger'];by=unique_map(old,lambda r:(r['owner'],r['name']),len(old))
        removed=[by[k] for k in sorted(REMOVED)];kept=[r for r in old if (r['owner'],r['name']) not in REMOVED]
        hub=next(x['ri'] for x in gs[key]['geometry']['revised_elbow_annular_stations'] if x['name']=='web')
        motion=[b for b in canonical_boxes(p) if b['kind']=='stop']
        for mid,N,width in itertools.product(MOTORS,RATIOS,WIDTHS):
            o=obs[mid];new,g=layout(o,N,width,hub);rows=kept+new
            unique_map(rows,lambda r:(r['owner'],r['name']),len(rows))
            alt,u,f=model_from_rows(m,rows);M=u[0]+f[0]
            _compare(M,p['reconciliation']['moving_link_allocation_kg']-sum(r['mass_kg'] for r in removed)+sum(r['mass_kg'] for r in new),'mass conservation')
            J=g['spin_polar_inertia_kgm2'];cy=normal(alt,N,J,prepared);st=[stop(alt,b,N,J) for b in motion]
            matched=[x for x in cy if x['payload_kg']==x['setting_kg']]
            peak=max(x['motor_peak_shaft_Nm'] for x in cy);rms=max(x['motor_rms_shaft_Nm'] for x in matched)
            torque=max(x['motor_shaft_triangle_Nm'] for x in st)
            speed=max(x['motor_peak_relative_speed_rad_s'] for x in cy)*30/math.pi
            metrics=dict(moving_allocation_kg=M,motor_peak_utilization=peak/o['peak_torque_Nm'],
                matched_motor_rms_utilization=rms/o['rated_torque_Nm'],motor_stop_triangle_utilization=torque/o['peak_torque_Nm'],
                shoulder_stop_triangle_Nm=max(x['shoulder_output_triangle_Nm'] for x in st),
                matched_positive_mechanical_input_work_J=max(x['positive_total_mechanical_input_work_J'] for x in matched),
                wheel_blank_face_width_mm=width)
            c=candidate('spur',(*key,mid,N,width),metrics,dict(actual_qualified=None),digest(src))
            rank_rows.append(c)
            out.append(dict(id=c['id'],source_identity=c['source_identity'],motor_id=mid,geometry=g,upper_mass_com_I=list(u),fore_mass_com_I=list(f),
                mass_ledger=rows,replacement_rows=new,removed_row_ids=[list(k) for k in sorted(REMOVED)],metrics=metrics,cycles=cy,stops=st,
                scalar_peak_reference_met=peak<=o['peak_torque_Nm'],scalar_matched_rms_reference_met=rms<=o['rated_torque_Nm'],
                scalar_stop_triangle_reference_met=torque<=o['peak_torque_Nm'],normal_motor_peak_speed_rpm=speed,
                rated_speed_scalar_reference_met=speed<=o['rated_speed_rpm'],actual_complete_BOM=None,actual_installed_mass_kg=None,
                actual_complete_cost_JPY=None,actual_qualified=False))
    objectives={'moving_allocation_kg':'min','motor_peak_utilization':'min','matched_motor_rms_utilization':'min',
        'motor_stop_triangle_utilization':'min','shoulder_stop_triangle_Nm':'min','matched_positive_mechanical_input_work_J':'min',
        'wheel_blank_face_width_mm':'max'}
    profile=profile_result('spur_scalar_reference',objectives,(),
        'Conditional spur stock and motor scalar demands; face width is geometric reference, not strength.',rank_rows)
    return dict(study_version='alba-spur-elbow-reference-v1',parent_sha256=digest(parent),integrated_sha256=digest(integrated),observation_sha256=digest(src),
        candidate_count=len(out),cycle_count=sum(len(x['cycles']) for x in out),stop_count=sum(len(x['stops']) for x in out),
        cases=out,profiles=[profile],complete_system_front_ids=[],hardware_verified_front_ids=[],actual_qualified_ids=[],
        mass_reference_is_exclusion=False,hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['External 20-tooth pinion and 40/60/100-tooth wheel, module 1.5, full steel tip-circle blank mass. Root radius reference only. Axial gear plane, tooth profile, shaft/support, mesh/contact/bending strength, lubrication, actual clearance, brake and mounts unresolved. Motor axis on upper-link centerline toward shoulder. No actual part fit.',
            'Link-only baseline; rotor and pinion translations and polar inertias included in upper ledger, correction replaces their upper rigid spin with absolute rotor spin. No legacy base/pulley/extra inertia. Actual gear efficiencies unknown; illustrative directional 95% only. Positive total mechanical work is not electrical energy.',
            'Scalar catalogue comparisons at fixed nominal voltage do not establish torque-speed, continuous thermal or stop capacity. No complete cost, installed mass, actual accuracy or lifetime. No mass cutoff or release. Preserve all earlier cohorts.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_evidence_mass_tip.json'),load('cad_integrated_link_allocations.json'),read_json(ROOT/'bom/motor_catalogue_observations.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
