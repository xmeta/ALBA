"""Conditional tension/reaction sensitivity for the equal-radius remote drive.

Not installed tension sizing or a complete transmitted torque envelope.
"""
import argparse
import json
import math
from pathlib import Path
from envelope import ROOT,load_model
from elbow_distal_loads import report as distal_report,manifest as distal_manifest
from evidence_contract import digest

VERSION='alba-remote-tension-sensitivity-v1'
COMMON_N=(150.,250.,400.,600.,1000.,1100.)
EXTRA_NM=(0.,10.,20.)
SLACK_TARGET_N=0. # strict positivity only, no manufacturer slack allowance

def tension_state(torque,radius,common):
    if not all(math.isfinite(x) for x in (torque,radius,common)) or radius<=0 or common<0:
        raise ValueError('invalid tension inputs')
    diff=torque/radius
    a=common+diff/2;b=common-diff/2
    taut=min(a,b)>SLACK_TARGET_N
    return dict(signed_difference_N=diff,span_a_N=a,span_b_N=b,
                low_span_N=min(a,b),high_span_N=max(a,b),
                status='POSITIVE_TENSION_HYPOTHESIS' if taut else 'SLACK_OR_INFEASIBLE_HYPOTHESIS',
                # Equal pulley radii, parallel spans, no other belt forces.
                conditional_belt_radial_reaction_N=a+b if taut else None)

def scenario(bound,radius,common,extra,proof):
    if not all(math.isfinite(x) for x in (bound,extra,proof)) or bound<0 or extra<0 or proof<=0:
        raise ValueError('invalid scenario')
    # Assume an independent additive signed torque bounded in magnitude by
    # extra. This is not an established bound on real omitted terms.
    t=bound+extra
    plus=tension_state(t,radius,common);minus=tension_state(-t,radius,common)
    diff=t/radius
    taut=plus['conditional_belt_radial_reaction_N'] is not None
    reaction=plus['conditional_belt_radial_reaction_N']
    return dict(ideal_box_Nm=bound,hypothetical_additive_abs_Nm=extra,
                conditional_combined_abs_bound_Nm=t,assumed_common_mode_N=common,
                tension_difference_bound_N=diff,common_mode_strict_lower_boundary_N=diff/2,
                low_span_margin_N=plus['low_span_N'],positive_endpoint=plus,negative_endpoint=minus,
                conditional_positive_tension_over_box=taut,
                conditional_belt_reaction_N=reaction,reference_proof_N=proof,
                reference_proof_minus_belt_only_reaction_N=proof-reaction if taut else None,
                actual_proof_sufficient=None,physical_gates='OPEN')

def report(evidence_dir):
    p=distal_report(evidence_dir);m=load_model(ROOT/'config/nominal.toml')
    radius=m.belts.remote_teeth*m.belts.pitch/(2*math.pi)
    proof=m.belts.remote_proof_reaction
    cases=[]
    for c in p['cases']:
        for b in c['benchmarks']:
            cases.append(dict(parent_case_id=c['parent_case_id'],bearing=c['bearing'],adapter_mode=c['adapter_mode'],
                web_mode=c['web_mode'],side_gap_mm=c['side_gap_mm'],parent_local_pass=c['parent_local_pass'],
                payload_kg=b['payload_kg'],T_s=b['T_s'],
                scenarios=[scenario(b['ideal_distal_box_bound_Nm'],radius,common,extra,proof)
                           for common in COMMON_N for extra in EXTRA_NM]))
    return dict(study_version=VERSION,status='CONDITIONAL_TENSION_SENSITIVITY_ONLY_OPEN',
                parent_manifest=distal_manifest(p),pitch_radius_m=radius,reference_proof_N=proof,
                common_mode_hypotheses_N=list(COMMON_N),additive_torque_hypotheses_Nm=list(EXTRA_NM),cases=cases,
                actual_installed_tension_N=None,actual_transmitted_torque_bound_Nm=None,
                command_guard_approved=False,physical_gates='OPEN',
                limitations=['Assumes fixed common-mode tension under load (equal linear span stiffness, fixed length, negligible other effects). Not installation tension or universal belt behavior.',
                             'Strict positive tensions only; no minimum working slack tension, ratcheting, tooth engagement or vendor rating established.',
                             'Additive torque magnitudes 0/10/20 Nm are illustrative, not quantified loss/inertia/fault bounds.',
                             'Equal-radius open parallel span geometry: belt-only pulley reaction is T_a+T_b when taut; ignores link loads, bearing distribution, belt dynamics and misalignment.',
                             '2 kN reference difference is arithmetic only, not proof sufficiency or safety factor. No guard, hardware release or recommended tension.'])

def manifest(r):
    return dict(study_version=VERSION,parent_report_sha256=r['parent_manifest']['canonical_report_sha256'],canonical_report_sha256=digest(r))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence-dir',type=Path,default=ROOT/'results')
    p.add_argument('--report',type=Path,required=True)
    p.add_argument('--manifest',type=Path,required=True)
    a=p.parse_args();r=report(a.evidence_dir)
    a.report.write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
    a.manifest.write_text(json.dumps(manifest(r),indent=2,allow_nan=False)+'\n')
