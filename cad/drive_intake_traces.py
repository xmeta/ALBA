"""Synchronized three-drive MODEL port traces for manufacturer intake.

Not actual belt loads or complete selection inputs. No guard or rating.
"""
import argparse
import gzip
import hashlib
import io
import json
import math
from dataclasses import replace
from pathlib import Path
import numpy as np
from envelope import ROOT,load_model
from integrated_elbow import MOVES
from system_trade import trajectory,distal_torque
from alba2_model import inverse_dynamics,balancer_support_torque,electrical_power_series
from elbow_distal_loads import report as distal_report,manifest as distal_manifest
from evidence_contract import digest,_read

VERSION='alba-drive-intake-traces-v3'
SETTINGS=(0.,3.,5.)
N=1001
COLUMNS=('trace_index','sample_index','time_s','q1_rad','q2_rad','w1_rad_s','w2_rad_s',
         'a1_rad_s2','a2_rad_s2','j1_primary_motor_port_torque_Nm','j2_primary_motor_port_torque_Nm',
         'j1_primary_load_port_proxy_Nm','j2_primary_load_port_proxy_Nm',
         'j1_motor_port_speed_rad_s','j2_motor_port_speed_rad_s',
         'remote_ideal_distal_torque_Nm','remote_relative_speed_rad_s',
         'balance1_Nm','balance2_Nm','lumped_extra1_Nm','lumped_extra2_Nm')
HEADER=(','.join(COLUMNS)+'\n').encode('ascii')
PORTS={'j1_primary_motor':(9,13),'j2_primary_motor':(10,14),'j1_primary_load':(11,5),
       'j2_primary_load':(12,6),'j2_remote_ideal':(15,16)}

def model_for(m,c):
    a,b=c['upper_mass_com_I'],c['fore_mass_com_I']
    return replace(m,arm=replace(m.arm,m1=a[0],c1=a[1],I1=a[2],m2=b[0],c2=b[1],I2=b[2]))

def prepare(m,p,T,delta):
    q,w,a=trajectory(T,delta,n=N)
    # Uncompensated inverse dynamics already includes motor rotor inertia.
    gross=np.asarray([inverse_dynamics(m,x,y,z,p,0.) for x,y,z in zip(q,w,a)])
    distal=distal_torque(m,p,q,w,a)
    return q,w,a,gross,distal

def trace(m,p,T,setting,prepared,index):
    q,w,a,gross,distal=prepared
    balance=np.asarray([balancer_support_torque(m,x,setting) for x in q])
    residual=gross-balance
    ratios=np.array([m.drive.N1,m.drive.N2])
    rotor=a*ratios**2*m.motor.rotor_inertia
    load=residual-rotor
    motor,velocity,*_=electrical_power_series(m,residual,w,a)
    # Model motor port of primary transmission, excluding motor acceleration.
    primary=motor-a*ratios*m.motor.rotor_inertia
    extra=a*np.array([m.drive.extra_inertia1,m.drive.extra_inertia2])
    # Rigid distal term plus lumped extras minus upstream compensation.
    if not np.allclose(load[:,1],distal+extra[:,1]-balance[:,1],rtol=1e-11,atol=1e-10):
        raise ValueError('distal load decomposition mismatch')
    n=len(q)
    arr=np.column_stack((np.full(n,index),np.arange(n),np.linspace(0.,T,n),q,w,a,
                         primary,load,velocity,distal,w[:,1]-w[:,0],balance,extra))
    if arr.shape!=(N,len(COLUMNS)) or not np.isfinite(arr).all():raise ValueError('invalid trace')
    return arr

def encode(arr):
    s=io.StringIO()
    np.savetxt(s,arr,delimiter=',',fmt=['%d','%d']+['%.12g']*(len(COLUMNS)-2),newline='\n')
    return s.getvalue().encode('ascii')

def port_summary(arr,tau_index,speed_index):
    t=arr[:,tau_index];w=arr[:,speed_index];power=t*w
    def point(i):
        return dict(sample_index=int(i),time_s=float(arr[i,2]),torque_Nm=float(t[i]),
                    speed_rad_s=float(w[i]),power_W=float(power[i]))
    return dict(min_signed_torque=point(np.argmin(t)),max_signed_torque=point(np.argmax(t)),
                max_abs_torque=point(np.argmax(np.abs(t))),max_abs_speed=point(np.argmax(np.abs(w))),
                max_positive_or_least_negative_power=point(np.argmax(power)),
                min_signed_power=point(np.argmin(power)),
                has_negative_power=bool(np.any(power<0)),has_positive_power=bool(np.any(power>0)))

def verify_gzip(path,r,mf):
    """Check the actual emitted stream against the report and manifest."""
    if mf!=manifest(r):raise ValueError('trace manifest mismatch')
    h=hashlib.sha256();total=0
    with gzip.open(path,'rb') as f:
        header=f.readline()
        if header!=HEADER:raise ValueError('trace header mismatch')
        h.update(header)
        if len(r['traces'])!=r['trace_count']:raise ValueError('trace count mismatch')
        for i,record in enumerate(r['traces']):
            if record['trace_index']!=i or record['sample_count']!=N:
                raise ValueError('trace metadata mismatch')
            block=hashlib.sha256()
            for j in range(N):
                line=f.readline()
                if not line or not line.endswith(b'\n'):
                    raise ValueError('missing or incomplete trace row')
                if not line.startswith(f'{i},{j},'.encode('ascii')):
                    raise ValueError('trace row ordering mismatch')
                h.update(line);block.update(line);total+=1
            if block.hexdigest()!=record['trace_csv_rows_sha256']:
                raise ValueError('trace block digest mismatch')
        if f.read(1):raise ValueError('extra trace data')
    if total!=r['sample_row_count'] or h.hexdigest()!=r['uncompressed_csv_sha256']:
        raise ValueError('trace stream digest mismatch')
    return dict(trace_count=len(r['traces']),sample_row_count=total,uncompressed_csv_sha256=h.hexdigest())

def cycle_array(m,p,T,dwell,setting,prepared,index,outbound):
    """Exact time-reversal of prescribed path under the current model.

    Gross rigid-body dynamics and ideal distal torque are even in velocity;
    motor-port loss is not, so rerun trace with the reversed velocities.
    Dwell is static at each endpoint, represented by its two boundaries.
    """
    if not math.isfinite(dwell) or dwell<=0:raise ValueError('invalid dwell')
    q,w,a,gross,distal=prepared
    rev=(q[::-1],-w[::-1],a[::-1],gross[::-1],distal[::-1])
    returning=trace(m,p,T,setting,rev,index)
    returning[:,2]+=T+dwell
    far=outbound[-1:].copy();far[:,2]=T+dwell
    home=outbound[:1].copy();home[:,2]=2*(T+dwell)
    cycle=np.concatenate((outbound,far,returning[1:],home),axis=0)
    cycle[:,1]=np.arange(len(cycle))
    if not np.all(np.diff(cycle[:,2])>0):raise ValueError('cycle time not increasing')
    return cycle

def split_linear_work(power,dt):
    """Exact signed areas of the piecewise-linear interpolant, not real work."""
    a=power[:-1];b=power[1:]
    pos=dt*(np.maximum(a,0.)+np.maximum(b,0.))/2
    neg=dt*(np.maximum(-a,0.)+np.maximum(-b,0.))/2
    cross=((a>0)&(b<0))|((a<0)&(b>0))
    # On a crossing interval, each sign occupies a triangular subinterval.
    if np.any(cross):
        x=np.maximum(a[cross],b[cross]);y=-np.minimum(a[cross],b[cross])
        pos[cross]=dt[cross]*x*(x/(x+y))/2
        neg[cross]=dt[cross]*y*(y/(x+y))/2
    return float(np.sum(pos)),float(np.sum(neg))

def cycle_summary(arr,T,dwell):
    duration=2*(T+dwell)
    dt=np.diff(arr[:,2])
    def integrate(y):
        return float(np.sum(dt*(y[:-1]+y[1:])/2))
    ports={}
    for name,(i,j) in PORTS.items():
        torque=arr[:,i];speed=arr[:,j];power=torque*speed
        clipped_pos=integrate(np.maximum(power,0.))
        clipped_neg=integrate(np.maximum(-power,0.))
        positive,negative=split_linear_work(power,dt)
        ports[name]=dict(extrema=port_summary(arr,i,j),
            time_weighted_rms_torque_Nm=math.sqrt(integrate(torque**2)/duration),
            positive_mechanical_energy_J=positive,negative_mechanical_energy_magnitude_J=negative,
            net_mechanical_energy_J=positive-negative,
            clipped_sample_trapezoid_positive_J=clipped_pos,
            clipped_sample_trapezoid_negative_J=clipped_neg,
            clipped_minus_split_positive_J=clipped_pos-positive,
            clipped_minus_split_negative_J=clipped_neg-negative,
            mean_absolute_mechanical_power_W=(positive+negative)/duration)
    return dict(move_time_s=T,dwell_each_s=dwell,cycle_time_s=duration,
        cycles_per_min=60/duration,moving_time_fraction=2*T/duration,
        sampled_node_count=len(arr),ports=ports,
        integration_method='torque_squared_trapezoid_and_linear_power_zero_crossing_split',
        actual_duty_cycle=None,actual_thermal_qualification=None)

def report(evidence_dir,output=None):
    parent=distal_report(evidence_dir);m=load_model(ROOT/'config/nominal.toml')
    catalogue=_read(ROOT/'config/belt_catalogue_evidence.json')
    rows=[];h=hashlib.sha256(HEADER)
    if output is not None:output.write(HEADER)
    for c in parent['cases']:
        alt=model_for(m,c)
        for b in c['benchmarks']:
            p,T=b['payload_kg'],b['T_s']
            for name,delta in MOVES.items():
                prepared=prepare(alt,p,T,delta)
                for setting in SETTINGS:
                    index=len(rows);arr=trace(alt,p,T,setting,prepared,index)
                    raw=encode(arr);h.update(raw)
                    if output is not None:output.write(raw)
                    summaries={name:port_summary(arr,*indices) for name,indices in PORTS.items()}
                    peak=summaries['j2_remote_ideal']['max_abs_torque']['torque_Nm']
                    if not math.isclose(abs(peak),b['moves'][name]['sampled_abs_peak_Nm'],rel_tol=1e-10,abs_tol=1e-9):
                        raise ValueError('distal parent peak mismatch')
                    dwell=m.duty.hd_dwell_time if p==m.duty.hd_payload else m.duty.medium_dwell_time
                    cyc=cycle_array(alt,p,T,dwell,setting,prepared,index,arr)
                    rows.append(dict(trace_index=index,parent_case_id=c['parent_case_id'],bearing=c['bearing'],
                       parent_local_pass=c['parent_local_pass'],payload_kg=p,T_s=T,setting_kg=setting,
                       matched_setting=setting==p,move=name,sample_count=N,
                       trace_csv_rows_sha256=hashlib.sha256(raw).hexdigest(),ports=summaries,
                       hypothetical_cycle=cycle_summary(cyc,T,dwell)))
    return dict(study_version=VERSION,status='MODEL_PORT_TRACES_ONLY_OPEN',parent_manifest=distal_manifest(parent),
                catalogue_sha256=digest(catalogue),columns=list(COLUMNS),trace_count=len(rows),
                sample_row_count=len(rows)*N,uncompressed_csv_sha256=h.hexdigest(),traces=rows,
                actual_transmitted_envelope=None,actual_duty_cycle=None,actual_belt_capacity_report=None,
                command_guard_approved=False,physical_gates='OPEN',
                limitations=['Primary load-port is generalized inverse dynamics less reflected motor inertia; includes lumped extra inertia and upstream compensation. Motor-port removes motor acceleration from simplified electrical model torque. Neither is a verified individual belt-stage load.',
                    'Remote torque is ideal rigid-body distal torque, independent of balance setting on a prescribed trajectory. Remote speed is relative to the moving upper carrier, w2-w1; co-rotation has zero relative belt speed even with holding torque.',
                    'Power values use simultaneous model torque and corresponding port angular speed. Remote relative-frame power is not total absolute mechanical power.',
                    'CSV contains outbound moves only. Cycle summaries include time-reversed return and two static dwells using nominal benchmark timings, not actual duty/thermal history. Settings 0/3/5 kg are mismatches/sensitivities, not verified feasible commands.',
                    'Torque squared uses sample trapezoids; work integrates the piecewise-linear signed power interpolant with zero crossings split. Clipped-sample trapezoids retained for comparison. Neither is a rigorous actual work or thermal bound. Negative energy is mechanical magnitude, not recovered electrical energy.',
                    'Unresolved transmission inertia allocation, losses, belt dynamics, disturbances, faults, actual sprockets, measured tensions and manufacturer approval. No hardware release.'])

def manifest(r):
    return dict(study_version=VERSION,parent_report_sha256=r['parent_manifest']['canonical_report_sha256'],
                catalogue_sha256=r['catalogue_sha256'],uncompressed_csv_sha256=r['uncompressed_csv_sha256'],
                canonical_report_sha256=digest(r))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence-dir',type=Path,default=ROOT/'results')
    p.add_argument('--report',type=Path,required=True)
    p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--trace-gzip',type=Path)
    a=p.parse_args()
    if a.trace_gzip:
        with a.trace_gzip.open('wb') as f:
            with gzip.GzipFile(filename='',mode='wb',fileobj=f,mtime=0,compresslevel=3) as out:
                r=report(a.evidence_dir,out)
    else:r=report(a.evidence_dir)
    mf=manifest(r)
    if a.trace_gzip:
        verified=verify_gzip(a.trace_gzip,r,mf)
        print(f"PASS published gzip: {verified['sample_row_count']} rows, {verified['uncompressed_csv_sha256']}")
    a.report.write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
    a.manifest.write_text(json.dumps(mf,indent=2,allow_nan=False)+'\n')
