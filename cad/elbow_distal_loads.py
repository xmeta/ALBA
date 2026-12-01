"""Updated ideal rigid-body distal loads for the web stock hypotheses.

Replace ONLY the five parent solid annular allocations; add all explicit
new annular stock. Bearing allocations and belt allocation unchanged.
No actual transmission/guard capacity or complete mass is established.
"""
import argparse
import json
import math
from pathlib import Path
import numpy as np
from envelope import ROOT,load_model
from integrated_elbow import model_from_rows,ring_allocation,MOVES,resultant_series
from system_trade import trajectory,distal_torque,distal_box_bound
from elbow_web_relocation import report as web_report,row
from elbow_torque_interfaces import evaluate as torque_evaluate,VERSION as TORQUE_VERSION
from elbow_adapter_relief import report as relief_report,manifest as relief_manifest
from evidence_contract import digest,_read

VERSION='alba-distal-stock-load-v2'
REPLACED_SOLIDS={'shaft','hub','adapter','rim','web'}
UNMODELED=['balance setting mismatch and upstream transmission/compensation coupling',
           'direction-dependent transmission losses and rotating/translating belt inertia',
           'installation tension, common-mode tension and actual bearing reactions',
           'external disturbances, stalls, faults, shock and emergency braking',
           'material/joint stiffness, tooth engagement, fatigue and thermal limits']

def updated_rows(m,seed,c):
    old=seed['mass_ledger']
    removed=[r for r in old if r['name'] in REPLACED_SOLIDS]
    if {r['name'] for r in removed}!=REPLACED_SOLIDS or len(removed)!=5:
        raise ValueError('parent annular allocation mismatch')
    retained=[r for r in old if r['name'] not in REPLACED_SOLIDS]
    annuli=[row(a) for a in c['stations']]
    if len({a.name for a in annuli})!=len(annuli):raise ValueError('duplicate station')
    new=[ring_allocation(a.name,a.owner,a.mass(),m.arm.L1 if a.owner=='upper' else 0.,a.ro,a.ri)
         for a in annuli if a.density is not None]
    # Bearing envelopes carry no solid mass; retain the original two bearing
    # ownership allocations rather than double-counting a full envelope.
    return retained+new,removed,new

def evaluate(m,seed,c,relief):
    if (c['design_key']['parent_relief_id']!=relief['relief_id'] or
        relief['design_key']['parent_concept_id']!=seed['concept_id'] or
        c['bearing']!=relief['bearing'] or c['bearing']!=seed['design_key']['bearing'] or
        c['adapter_mode']!=relief['mode']):
        raise ValueError('parent relief/concept identity mismatch')
    rows,removed,new=updated_rows(m,seed,c)
    alt,upper,fore=model_from_rows(m,rows)
    cut=torque_evaluate(c);K=cut['minimum_moment_sum_mm3']
    radius=m.belts.remote_teeth*m.belts.pitch/(2*math.pi)
    benches=[]
    for p,T in ((m.duty.hd_payload,m.duty.hd_move_time),(m.duty.medium_payload,m.duty.medium_move_time)):
        vmax=1.875*math.pi/3/T;amax=10/math.sqrt(3)*math.pi/3/T**2
        bound=distal_box_bound(alt,p,vmax,amax,amax)
        moves={}
        for name,delta in MOVES.items():
            q,w,a=trajectory(T,delta)
            tau=distal_torque(alt,p,q,w,a)
            peak=float(np.max(np.abs(tau)))
            if peak>bound+1e-8:raise ValueError('sample exceeds ideal box bound')
            moves[name]=dict(sample_count=len(tau),sampled_min_signed_Nm=float(np.min(tau)),sampled_max_signed_Nm=float(np.max(tau)),
                sampled_abs_peak_Nm=peak,sampled_effective_tension_difference_N=peak/radius,
                sampled_distal_resultant_N=float(np.max(np.linalg.norm(resultant_series(alt,p,q,w,a),axis=1))),
                conditional_if_full_torque_crosses_cut_MPa=1000*peak/K if K else None)
        benches.append(dict(payload_kg=p,T_s=T,velocity_bound_rad_s=vmax,acceleration_bound_rad_s2=amax,
            ideal_distal_box_bound_Nm=bound,ideal_effective_tension_difference_box_bound_N=bound/radius,
            conditional_if_full_box_torque_crosses_cut_MPa=1000*bound/K if K else None,moves=moves))
    return dict(parent_case_id=c['case_id'],parent_relief_id=relief['relief_id'],parent_concept_id=seed['concept_id'],bearing=c['bearing'],
                adapter_mode=c['adapter_mode'],web_mode=c['design_key']['mode'],side_gap_mm=c['design_key']['side_gap_mm'],
                parent_local_pass=c['passes_local_sensitivity'],removed_parent_rows=removed,replacement_solid_rows=new,
                retained_row_count=len(rows)-len(new),upper_mass_com_I=list(upper),fore_mass_com_I=list(fore),
                total_allocated_mass_kg=upper[0]+fore[0],
                delta_allocated_mass_kg=sum(x['mass_kg'] for x in new)-sum(x['mass_kg'] for x in removed),
                cut_minimum_moment_mm3=K,cut_model_version=TORQUE_VERSION,cut_evidence_sha256=digest(cut),benchmarks=benches,
                transmission_envelope_complete=False,command_guard_approved=False,physical_gates='OPEN')

def report(evidence_dir):
    parent=web_report(evidence_dir)
    from elbow_web_relocation import manifest as web_manifest
    integrated=_read(ROOT/'results/cad_integrated_elbow.json')
    seeds={x['concept_id']:x for x in integrated['candidates']}
    rel=relief_report(evidence_dir)
    by={x['relief_id']:x for x in rel['cases']}
    if len(seeds)!=len(integrated['candidates']) or len(by)!=len(rel['cases']):raise ValueError('duplicate parent identity')
    m=load_model(ROOT/'config/nominal.toml')
    cases=[]
    for c in parent['cases']:
        p=by[c['design_key']['parent_relief_id']]
        cases.append(evaluate(m,seeds[p['design_key']['parent_concept_id']],c,p))
    return dict(study_version=VERSION,status='IDEAL_DISTAL_STOCK_LOAD_ONLY_OPEN',
                parent_manifest=web_manifest(parent),relief_manifest=relief_manifest(rel),integrated_parent_sha256=digest(integrated),
                cases=cases,unmodeled=UNMODELED,
                limitations=['New annular stock replaces the five parent solid rows; bearing split, belt, bridge and other allocations remain provisional. Planar inertia only; axial relocation does not change polar inertia of unchanged stock.',
                  'Sampled minimum-jerk benchmark motion and arbitrary-angle ideal rigid-body kinematic-box bound; not complete transmitted-load or operating envelope.',
                  'Effective tension difference is torque divided by pitch radius, not individual belt tension or shaft reaction.',
                  'Cut values apply conditionally if the entire stated torque crosses the ideal rotor graph. Distributed rotor inertia/body loads and real interfaces are not resolved; these are not actual local traction bounds for the revised physical rotor.',
                  'No accepted command guard, vendor sizing, strength, proof or hardware release.'])

def manifest(r):
    return dict(study_version=VERSION,parent_report_sha256=r['parent_manifest']['canonical_report_sha256'],
                integrated_parent_sha256=r['integrated_parent_sha256'],relief_report_sha256=r['relief_manifest']['canonical_report_sha256'],canonical_report_sha256=digest(r))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence-dir',type=Path,default=ROOT/'results')
    p.add_argument('--report',type=Path,required=True)
    p.add_argument('--manifest',type=Path,required=True)
    a=p.parse_args();r=report(a.evidence_dir)
    a.report.write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
    a.manifest.write_text(json.dumps(manifest(r),indent=2,allow_nan=False)+'\n')
