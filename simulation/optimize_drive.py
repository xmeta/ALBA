"""Ratio sweep using separated rotor inertia, loss and power model.

Output represents ratio candidates only; discrete pulley availability and
physical packaging are enforced in separate manufacturability screening.
"""
from pathlib import Path
from dataclasses import replace
import csv,numpy as np
from alba2_model import *
ROOT=Path(__file__).resolve().parents[1];BASE=load_model(ROOT/'config/nominal.toml')
rows=[]
for n1 in np.arange(2.0,4.51,.10):
 for n2 in np.arange(2.0,4.01,.10):
  md=replace(BASE.drive,N1=float(n1),N2=float(n2));m=replace(BASE,drive=md)
  _,_,dq,ddq,tau=simulate_corotation(m,3.0,60.0,.50,n=401)
  mt,om,ph,cu,mech,ax,pbus,ibus=electrical_power_series(m,tau,np.column_stack((dq,dq)),np.column_stack((ddq,ddq)))
  peak_m=np.max(np.abs(mt),axis=0);refl=BASE.motor.rotor_inertia*(n1*n1+n2*n2)
  feasible=bool(np.all(peak_m<=BASE.motor.rated_torque) and np.max(pbus)<=BASE.power.pulse_power)
  rows.append((n1,n2,*peak_m,np.max(pbus),refl,int(feasible)))
with (ROOT/'results/drive_ratio_sweep.csv').open('w',newline='',encoding='utf-8') as f:
 w=csv.writer(f);w.writerow(['N1','N2','motor_peak1_Nm','motor_peak2_Nm','peak_bus_W','rotor_inertia_sum_kgm2','bench_torque_power_pass']);w.writerows(rows)
print('Nominal discrete ratios N1=3.0,N2=2.5 retained; candidates without pulley geometry verification are not manufacturable releases.')
