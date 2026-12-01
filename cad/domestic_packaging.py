"""Alternative belt packaging sensitivity; never a released CAD configuration."""
import argparse
from dataclasses import replace
import hashlib
import json
import math
from pathlib import Path
from envelope import ROOT,load_model,unit,mul,add,normal,scad,length
from refine_layout import CANDIDATES,candidate_parts,represented_pair_lower_bounds
from domestic_belt_screen import report as catalogue_report,digest
from scope import validate_scope

VERSION='alba-domestic-packaging-v1'
LAYOUT='reduced_chord_and_offset'
HALF_WIDTH_HYPOTHESES=(16.5,22.,25.)
DEBIT_MM=1.

def parts_for(m,q1,q2,layout,center_mm,remote_end_half_mm):
    """Rebuild only J1 fixed-stage span/centers; preserve audited motion groups."""
    validate_scope(m)
    if not all(type(v) in (int,float) and math.isfinite(v) and v>0 for v in (center_mm,remote_end_half_mm)):
        raise ValueError('invalid proxy parameter')
    p=m.belts.pitch*1000
    R=p*m.belts.j1_large_teeth/(2*math.pi);r=p*m.belts.primary_small_teeth/(2*math.pi)
    if center_mm<=R+r:raise ValueError('overlapping J1 pitch circles')
    direction=unit(-150.);M=mul(direction,center_mm)
    parts=candidate_parts(m,q1,q2,layout);out=[];changed=set()
    for part in parts:
        if part.name in ('primary1_input','motor1'):
            part=replace(part,a=M,b=M);changed.add(part.name)
        elif part.name in ('primary1_span-1','primary1_span1'):
            sign=-1 if part.name.endswith('-1') else 1
            d=(R-r)/center_mm
            n=add(mul(direction,d),mul(normal(direction),sign*math.sqrt(1-d*d)))
            part=replace(part,a=mul(n,R),b=add(M,mul(n,r)));changed.add(part.name)
        elif part.group=='remote_end':
            part=replace(part,half=remote_end_half_mm);changed.add(part.name)
        out.append(part)
    if changed!={'primary1_input','motor1','primary1_span-1','primary1_span1','remote_shoulder_flange','remote_elbow_flange'}:
        raise ValueError('proxy part identity changed; re-audit')
    return out

def summarize(m,layout,g,half):
    parts=parts_for(m,0.,0.,layout,g['center_mm'],half)
    rows=represented_pair_lower_bounds(parts)
    minimum=rows[0]['lower_bound_mm'];threshold=m.geometry.link_belt_separation_min*1000
    fixed=[r for r in rows if r['method']=='fixed invariant']
    x=next(p for p in parts if p.name=='motor1')
    return dict(remote_end_proxy_half_mm=half,remote_end_proxy_full_width_mm=2*half,
                j1_motor_center_mm=list(x.a),represented_pair_count=len(rows),
                continuous_proxy_lower_bound_mm=minimum,after_hypothetical_debit_mm=minimum-DEBIT_MM,
                meets_proxy_target_with_debit=minimum-DEBIT_MM>=threshold,
                fixed_pair_lower_bound_mm=min(r['lower_bound_mm'] for r in fixed),
                limiting_pairs=[r for r in rows if math.isclose(r['lower_bound_mm'],minimum,rel_tol=0,abs_tol=1e-9)],
                pair_bounds=rows,actual_clearance=None,actual_mounting_travel_mm=None,
                physical_gates='OPEN')

def report():
    parent=catalogue_report();m=load_model(ROOT/'config/nominal.toml');validate_scope(m)
    layout=CANDIDATES[LAYOUT];nom=parent['nominal_geometry']['j1'];rows=[]
    if not math.isclose(HALF_WIDTH_HYPOTHESES[0],m.belts.remote_width*500+4,abs_tol=1e-9,rel_tol=0):
        raise ValueError('nominal proxy half width changed')
    legacy_center=length(next(p for p in candidate_parts(m,0.,0.,layout) if p.name=='motor1').a)
    legacy=summarize(m,layout,dict(center_mm=legacy_center),HALF_WIDTH_HYPOTHESES[0])
    base=[summarize(m,layout,nom,h) for h in HALF_WIDTH_HYPOTHESES]
    for c in parent['candidates']:
        g=c['stages']['j1'];rows.append(dict(candidate_id=c['candidate_id'],request_id=c['quote_request']['request_id'],
            family=c['family'],j1_length_mm=g['length_mm'],center_mm=g['center_mm'],
            signed_ideal_center_change_mm=g['center_delta_from_nominal_mm'],
            cases=[summarize(m,layout,g,h) for h in HALF_WIDTH_HYPOTHESES],
            actual_pulley_geometry=None,actual_mass_kg=None,actual_manufacturing_cost_jpy=None,
            supplier_approved=False,physical_gates='OPEN'))
    centers=[x['center_mm'] for x in rows]+[nom['center_mm']]
    return dict(study_version=VERSION,status='REPRESENTED_PROXY_SENSITIVITY_ONLY_OPEN',
                parent_report_sha256=digest(parent),nominal_file_sha256=parent['nominal_file_sha256'],
                layout=LAYOUT,forearm_axial_offset_mm=layout.forearm_z_mm,
                threshold_mm=m.geometry.link_belt_separation_min*1000,hypothetical_debit_mm=DEBIT_MM,
                remote_end_half_width_hypotheses_mm=list(HALF_WIDTH_HYPOTHESES),
                legacy_approximate_center_mm=legacy_center,legacy_approximate_center_baseline=legacy,
                exact_nominal_center_mm=nom['center_mm'],exact_minus_legacy_center_mm=nom['center_mm']-legacy_center,
                nominal_baseline=base,candidates=rows,
                ideal_common_radial_mount_center_interval_mm=[min(centers),max(centers)],
                ideal_common_radial_mount_center_span_mm=max(centers)-min(centers),
                actual_installation_tensioning_travel_mm=None,actual_clearance_verified=False,
                hardware_motion_authorized=False,physical_gates='OPEN',
                limitations=['The legacy CAD uses an approximate belt length formula; this separate screen uses exact pitch-circle centers and reports both nominal baselines. No legacy geometry is replaced.',
                    'The J1 motor azimuth and axial lanes remain the existing hypotheses. J1 input disk, motor and span endpoints move; all other proxies are retained.',
                    'Remote end full widths 33/44/50 mm are centered envelope hypotheses, not a supplier drawing or a real axial stack. 44 mm is motivated by G reference LB, not assumed to be a centered dimension.',
                    'The 1 mm debit is a sensitivity, not tolerance proof. The mount interval spans ideal centers only, not tensioning or assembly travel.',
                    '85 enumerated proxy pairs only; no actual teeth, hubs, bearing stack, brakes, balancer, guards, cable routing, external geometry, vibration or material change. No manufacturing, stiffness, mass or capacity approval.'])

def export_scad(directory):
    parent=catalogue_report();m=load_model(ROOT/'config/nominal.toml')
    directory.mkdir(parents=True,exist_ok=True)
    for candidate in parent['candidates']:
        if candidate['candidate_id'] not in ('G-J1-530','G-J1-545'):continue
        for h in (16.5,22.):
            path=directory/('domestic_'+candidate['candidate_id']+'_half'+str(h)+'.scad')
            path.write_text(scad(parts_for(m,30.,-150.,CANDIDATES[LAYOUT],candidate['stages']['j1']['center_mm'],h)))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report',type=Path,required=True)
    p.add_argument('--scad-dir',type=Path);a=p.parse_args()
    a.report.write_text(json.dumps(report(),indent=2,allow_nan=False)+'\n')
    if a.scad_dir:export_scad(a.scad_dir)
