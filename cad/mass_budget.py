"""Assumption ledger, NOT CAD mass properties. SI units in dynamics interface."""
import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path
import math
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'simulation'))
from alba2_model import load_model,simulate_corotation,electrical_power_series
from scope import validate_scope


def ledger(m):
    validate_scope(m)
    # x = distance along owning link; I = COM planar inertia about Z.
    # density and mass allocations are engineering hypotheses; no vendor CAD.
    rows=[]
    def add(name,owner,kg,x,I,source):
        rows.append(dict(name=name,owner=owner,mass_kg=kg,x_m=x,I_com_kgm2=I,basis=source))
    for owner,L,outer,inner,offset,span in [('upper',.24,.020,.018,.018,.144),('fore',.20,.018,.016,.015,.140)]:
        x=.12 if owner=='upper' else .118
        mass=2*math.pi/4*(outer**2-inner**2)*span*1600
        add('two trimmed tubes',owner,mass,x,mass*(span**2/12+offset**2+(outer**2+inner**2)/16),'geometry; CFRP density 1600 kg/m3 assumed')
        web=2*span*(2*offset)*.0005*1600
        add('two shear webs',owner,web,x,web*(span**2+(2*offset)**2)/12,'flat 0.5 mm laminate proxy')
        for label,pos in [('root',.018),('tip',L-.018)]:
            add(label+' block/insert',owner,.045 if owner=='upper' else .035,pos,.000025,'mass and COM inertia allocation; shape unknown')
    add('upper shoulder carrier and bearings','upper',.050,0,.000035,'allocation')
    add('remote belt incl. wrap translation','upper',.070,.12,.070*(.24**2/12+.035**2),'0.10 kg/m hypothesis; spin/internal relative motion omitted')
    add('upper harness/guards','upper',.035,.12,.035*.24**2/12,'allocation; routing unknown')
    add('elbow pulley/hub/bearing rotating set','fore',.085,0,.085*.030**2,'allocation; gyration radius 30 mm')
    add('elbow encoder/harness/guards','fore',.040,.08,.00006,'allocation')
    # Rotating base output components do not translate, but add generalized inertia.
    add('J1 90T output pulley/hub','phi1_base',.180,0,.180*.060**2,'allocation; gyration radius 60 mm')
    add('J2 compound output pulley/hub','phi2_base',.180,0,.180*.050**2,'allocation; gyration radius 50 mm')
    add('J1 motor 30T input pulley','motor1',.045,0,.045*.020**2,'allocation; gyration radius 20 mm')
    add('J2 motor 30T input pulley','motor2',.045,0,.045*.020**2,'allocation; gyration radius 20 mm')
    return rows


def evaluate(m,rows,scale):
    validate_scope(m)
    if rows != ledger(m):
        raise ValueError("Ledger does not match the supported nominal configuration")
    def combine(owner):
        rr=[r for r in rows if r['owner']==owner]; mass=sum(r['mass_kg'] for r in rr)*scale
        com=sum(r['mass_kg']*r['x_m'] for r in rr)*scale/mass
        I=sum(r['I_com_kgm2']+r['mass_kg']*(r['x_m']-com)**2 for r in rr)*scale
        return mass,com,I
    a,b=combine('upper'),combine('fore')
    def spin(owner): return scale*sum(r['I_com_kgm2'] for r in rows if r['owner']==owner)
    # Keep nominal nonzero extras as a minimum uncertainty reserve, not add them
    # blindly on top of the separately represented base-pulley inertia.
    e1=max(m.drive.extra_inertia1,spin('phi1_base')+m.drive.N1**2*spin('motor1'))
    e2=max(m.drive.extra_inertia2,spin('phi2_base')+m.drive.N2**2*spin('motor2'))
    alt=replace(m,arm=replace(m.arm,m1=a[0],c1=a[1],I1=a[2],m2=b[0],c2=b[1],I2=b[2]),drive=replace(m.drive,extra_inertia1=e1,extra_inertia2=e2))
    benchmarks=[]
    for payload,T in [(3,.5),(5,.65)]:
        _,_,dq,ddq,tau=simulate_corotation(alt,payload,60,T)
        mtau,*_=electrical_power_series(alt,tau,np.column_stack([dq,dq]),np.column_stack([ddq,ddq]))
        benchmarks.append(dict(payload_kg=payload,time_s=T,motor_peak_Nm=np.max(np.abs(mtau),axis=0).tolist()))
    return dict(allocation_scale=scale,moving_mass_kg=a[0]+b[0],upper_mass_com_I=list(a),forearm_mass_com_I=list(b),extra_inertia_reserve=[e1,e2],benchmarks=benchmarks)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--report',type=Path,default=ROOT/'results/cad_mass_sensitivity.json')
    args=ap.parse_args()
    m=load_model(ROOT/'config/nominal.toml'); rows=ledger(m)
    report=dict(scope='Assumed allocation sensitivity; not CAD-derived. Nominal config unchanged.',
                omitted=['belt relative-motion inertia','actual brakes/shaft/fastener mass and axial-offset adapters','3D bearing and out-of-plane loads','non-coincident payload COM'],ledger=rows,cases=[evaluate(m,rows,x) for x in [1.,1.25,1.5]])
    args.report.write_text(json.dumps(report,indent=2)+'\n')
    for c in report['cases']: print(c)
