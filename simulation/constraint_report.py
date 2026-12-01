"""Run nominal 2-D necessary geometry checks and write auditable JSON/CSV.

This explicitly does not close flange, bearing, fastener and whole-robot 3-D
clearance gates. These must be checked in CAD and with fixture prototypes.
"""
import csv
import json
from pathlib import Path
from alba2_model import load_model, validate_nominal_geometry, ideal_balancer_force_envelope, full_unbalanced_gravity

root=Path(__file__).resolve().parents[1]
m=load_model(root/'config/nominal.toml')
report=validate_nominal_geometry(m)
force=ideal_balancer_force_envelope(m,5.0)
gravity=full_unbalanced_gravity(m,5.0)
report['proof']={'ideal_spring_force_N':list(map(float,force)),'spring_proof_N':m.balancer.spring_pack_proof_force,
                 'unbalanced_5kg_gravity_Nm':list(map(float,gravity)),
                 'brake_ratings_Nm':[m.holding_brakes.phi1_static_rated_Nm,m.holding_brakes.phi2_static_rated_Nm]}
root.joinpath('results').mkdir(exist_ok=True)
(root/'results/geometry_constraints.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
with (root/'results/geometry_constraints.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['constraint','measurement','unit','validation_scope'])
 for axis in ('J1_primary','J2_primary'):
  for field,unit in [('center_m','m'),('pitch_circle_clearance_m','m'),('teeth_in_mesh','teeth')]:
   w.writerow([f'{axis}.{field}',report[axis][field],unit,'2D pitch-circle necessary screening'])
 w.writerow(['remote_spar.2D_clearance',report['remote_spar']['two_dimensional_clearance_proxy_m'],'m','2D proxy only; CAD required'])
 for i in range(2):
  w.writerow([f'balancer_axis{i+1}.min_distance',report['balancer']['min_full_load_range_gap_m'][i],'m','ideal full angular and payload range'])
  w.writerow([f'brake_axis{i+1}.static_margin',report['proof']['brake_ratings_Nm'][i]/report['proof']['unbalanced_5kg_gravity_Nm'][i],'x','intact belt only'])
print(json.dumps(report,ensure_ascii=False,indent=2))
