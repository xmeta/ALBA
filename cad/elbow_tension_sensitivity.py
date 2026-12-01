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

VERSION='alba-remote-tension-sensitivity-v2'
COMMON_N=(150.,250.,400.,600.,1000.,1100.)
EXTRA_NM=(0.,10.,20.)
SLACK_TARGET_N=0. # strict positivity only, no manufacturer slack allowance

def finite(*values):
    return all(type(x) in (float,int) and math.isfinite(x) for x in values)

def tension_state(torque,radius,common):
    if not finite(torque,radius,common) or radius<=0 or common<0:
        raise ValueError('invalid tension inputs')
    diff=torque/radius
    a=common+diff/2;b=common-diff/2
    if not finite(diff,a,b):raise ValueError('nonfinite tension result')
    taut=min(a,b)>SLACK_TARGET_N
    reaction=2*common if taut else None
    if taut and not finite(reaction):raise ValueError('nonfinite reaction')
    return dict(signed_difference_N=diff,span_a_N=a,span_b_N=b,
                low_span_N=min(a,b),high_span_N=max(a,b),
                status='POSITIVE_TENSION_HYPOTHESIS' if taut else 'SLACK_OR_INFEASIBLE_HYPOTHESIS',
                # Equal pulley radii, parallel spans, no other belt forces.
                conditional_belt_radial_reaction_N=reaction)

def scenario(bound,radius,common,extra,proof):
    if not finite(bound,extra,proof) or bound<0 or extra<0 or proof<=0:
        raise ValueError('invalid scenario')
    # Assume an independent additive signed torque bounded in magnitude by
    # extra. This is not an established bound on real omitted terms.
    t=bound+extra
    if not finite(t):raise ValueError('nonfinite combined torque')
    plus=tension_state(t,radius,common);minus=tension_state(-t,radius,common)
    diff=plus['signed_difference_N']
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

def classification(x):
    margin=x['reference_proof_minus_belt_only_reaction_N']
    return 'infeasible' if margin is None else 'below_reference' if margin>0 else 'equal_reference' if margin==0 else 'above_reference'

def summarize(cases):
    counts={k:0 for k in ('infeasible','below_reference','equal_reference','above_reference')}
    groups=[]
    for payload,T in sorted({(c['payload_kg'],c['T_s']) for c in cases}):
        for extra in EXTRA_NM:
            rows=[(c['parent_case_id'],x) for c in cases if (c['payload_kg'],c['T_s'])==(payload,T)
                  for x in c['scenarios'] if x['hypothetical_additive_abs_Nm']==extra]
            boundary=max(x['common_mode_strict_lower_boundary_N'] for _,x in rows)
            summaries=[]
            for common in COMMON_N:
                subset=[(i,x) for i,x in rows if x['assumed_common_mode_N']==common]
                local=dict.fromkeys(counts,0)
                for _,x in subset:
                    k=classification(x);local[k]+=1;counts[k]+=1
                valid=[x for _,x in subset if x['conditional_positive_tension_over_box']]
                margins=[x['reference_proof_minus_belt_only_reaction_N'] for x in valid]
                summaries.append(dict(common_mode_N=common,counts=local,
                    min_hypothetical_low_span_N=min(x['low_span_margin_N'] for _,x in subset),
                    max_hypothetical_high_span_N=max(x['positive_endpoint']['high_span_N'] for _,x in subset),
                    min_reference_margin_among_taut_N=min(margins) if margins else None,
                    max_reference_margin_among_taut_N=max(margins) if margins else None))
            groups.append(dict(payload_kg=payload,T_s=T,additive_abs_Nm=extra,
                worst_strict_lower_boundary_N=boundary,
                limiting_parent_case_ids=sorted({i for i,x in rows if x['common_mode_strict_lower_boundary_N']==boundary}),
                by_common_mode=summaries))
    return dict(counts=counts,groups=groups)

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
                summary=summarize(cases),manufacturer_minimum_working_slack_N=None,manufacturer_maximum_working_span_N=None,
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
