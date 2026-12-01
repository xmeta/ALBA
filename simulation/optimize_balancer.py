"""Reject ideal variable-spring geometries failing full-range clearance.

Scoring is an engineering heuristic, not a replacement for finite-size routing.
"""
from pathlib import Path
import csv
import numpy as np
from alba2_model import load_model,payload_gravity_coefficients
ROOT=Path(__file__).resolve().parents[1]; M=load_model(ROOT/'config/nominal.toml')
rho=M.balancer.payload_compensation_fraction
Gp=payload_gravity_coefficients(M,5.0)*rho
rows=[]
for k in np.arange(1500.,6500.,100.):
 for a_mm in np.arange(40.,81.,2.):
  a=a_mm/1000.;bs=Gp/(k*a)
  if np.max(bs)>M.balancer.carriage_max:continue
  if np.any(a-bs < M.geometry.virtual_anchor_min_gap): continue # full payload interval
  fmax=k*(a+bs)
  if np.any(1.5*fmax > M.balancer.spring_pack_proof_force):continue
  score=float(np.max(fmax)+1500*np.max(bs)+300*a)
  rows.append([k,a_mm,bs[0]*1000,bs[1]*1000,fmax[0],fmax[1],np.min(a-bs)*1000,score])
rows.sort(key=lambda x:x[-1]);assert rows,'No feasible ideal spring geometry'
with (ROOT/'results/balancer_sweep.csv').open('w',newline='',encoding='utf-8') as f:
 w=csv.writer(f);w.writerow(['k_N_per_m','a_mm','b1_max_mm','b2_max_mm','max_force1_N','max_force2_N','min_gap_mm','heuristic_score']);w.writerows(rows)
print('Best screening candidate:',rows[0]);print('Finite pulley radius/cable fitting/CAD & empirical map still OPEN')
