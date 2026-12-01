"""Generate first conditional Pareto cohorts from reproducible ALBA evidence.

Different local models are intentionally NOT pooled into a whole-arm frontier.
Prices/assembled stiffness/accuracy are unknown, never imputed as zero.
"""
import argparse
import json
from pathlib import Path
from pareto import ISSUE_GROUPS, rank
from evidence_contract import (ROOT, SOURCES, VERSION, CONFIG_SHA256,
                               case_key, stable_id, load_evidence)

def candidate(pid,kind,source_row,provenance,metrics,screens,parameters):
    key=case_key(kind,source_row)
    return dict(id=stable_id(kind,key),profile=pid,source=provenance[kind]['path'],
                source_case=key,source_schema_version=VERSION,
                source_sha256=provenance[kind]['canonical_snapshot_sha256'],
                parameters=parameters,metrics={**metrics,'complete_cost_JPY':None,
                                               'assembled_TCP_rms_m':None,'assembled_stiffness_Nm_rad':None},
                screens=screens,physical_issue_groups={k:'OPEN' for k in ISSUE_GROUPS},
                evidence_level='MODEL_PROXY_ONLY')


def group(pid,description,objectives,screens,candidates):
    profile=dict(id=pid,description=description,objectives=objectives,screens=screens,
                 engineering_significance="UNDETERMINED: measurement and model uncertainty not established; exact numerical dominance is not a demonstrated physical advantage.")
    return dict(profile=profile,candidates=candidates,ranking=rank(profile,candidates))


def report(evidence_dir):
    d, provenance=load_evidence(evidence_dir)
    groups=[]; sys=[]
    pid='matched_motion_mass_scenarios'
    for c in d['system']['cases']:
        bs=c['benchmarks']; moves=[x for b in bs for x in b['moves'].values()]
        metrics=dict(moving_mass_kg=c['moving_mass_kg'],
                     peak_motor_Nm=max(max(x['motor_peak_Nm']) for x in moves),
                     peak_bus_W=max(x['bus_peak_W'] for x in moves),
                     ideal_distal_box_Nm=max(b['distal_box_bound_Nm'] for b in bs))
        sys.append(candidate(pid,'system',c,provenance,metrics,
                    {'sampled_peak_guard':all(x['passes_existing_peak_model'] is True for x in moves)},
                    {k:c[k] for k in ('moving_mass_kg','upper_share','elbow_allocation_kg')}))
    groups.append(group(pid,'15 hypothetical elbow-local mass splits; both benchmark payloads/times and all four moves; maxima across same protocol. Not actual architectures. Guard input recorded in source.',
                 {'moving_mass_kg':'min','peak_motor_Nm':'min','peak_bus_W':'min','ideal_distal_box_Nm':'min'},['sampled_peak_guard'],sys))
    pid='cantilever_local_section'; rows=[]
    for c in d['cantilever']['cases']:
        params={k:c[k] for k in ('bearing','spacing_mm','shaft_id_mm')}
        metrics=dict(subtotal_kg=c['subtotal_kg'],root_stress_MPa=c['unnotched_stress_MPa'],radial_ratio=c['C0_over_radial_screen'],shaft_EI_Nm2=c['shaft_EI_Nm2'])
        flags=c['exploratory_filters']
        rows.append(candidate(pid,'cantilever',c,provenance,metrics,{k:flags[k] for k in ('radial_ratio','nominal_bending')},params))
    groups.append(group(pid,'Ideal cantilever section only; retain original ratio >=2 and stress <=150 MPa comparative hypotheses, remove historic 550 g budget as a filter. No full geometry, cost or service qualification.',
                 {'subtotal_kg':'min','root_stress_MPa':'min','radial_ratio':'max','shaft_EI_Nm2':'max'},['radial_ratio','nominal_bending'],rows))
    pid='fork_local_section'; rows=[]
    adaptive=d['moment']['adaptive_fork']
    for c in d['fork']['cases']:
        params={k:c[k] for k in ('reach_mm','rail_width_mm','rail_thickness_mm','post_radius_mm','support_z_mm')}
        match=params==adaptive['candidate']
        lower=adaptive['lower_mm'] if match else c['local_proxy_gap_lower_mm']
        violation=(adaptive['status']=='VIOLATION_SAMPLE') if match else c['local_sampled_min_gap_mm']<3.
        gap_state=False if violation else (True if lower>=3. else None)
        metrics=dict(subtotal_kg=c['subtotal_kg'],shaft_stress_MPa=c['unnotched_shaft_stress_MPa'],rail_stress_MPa=c['isolated_rail_stress_MPa'],rail_deflection_mm=c['isolated_rail_deflection_mm'],local_gap_lower_mm=lower)
        flags=c['exploratory_filters']
        row=candidate(pid,'fork',c,provenance,metrics,{**{k:flags[k] for k in ('radial_ratio','shaft_bending','isolated_rail_stress_hypothesis')},'local_proxy_gap':gap_state},params)
        if match:
            row['supplemental_source']='results/'+SOURCES['moment']+'#adaptive_fork'
            row['supplemental_source_sha256']=provenance['moment']['canonical_snapshot_sha256']
        rows.append(row)
    groups.append(group(pid,'Ideal fork section only, using original local stress/ratio/gap hypotheses except historic mass budget. Selected fork uses adaptive gap certificate; insufficient lower bound without violating sample is unknown.',
                 {'subtotal_kg':'min','shaft_stress_MPa':'min','rail_stress_MPa':'min','rail_deflection_mm':'min','local_gap_lower_mm':'max'},['radial_ratio','shaft_bending','isolated_rail_stress_hypothesis','local_proxy_gap'],rows))
    pid='moment_ring_local_section'; rows=[]
    for c in d['moment']['cases']:
        params={k:c[k] for k in ('bearing','ring_z_mm','forearm_z_mm')}
        compatible=c['status']=='TRADE_ONLY_OPEN'
        if not compatible and c['status']!='INCOMPATIBLE_STATIONS': raise ValueError('unknown station status')
        metrics=dict(subtotal_kg=c.get('subtotal_kg'),root_stress_MPa=c.get('root_stress_proxy_MPa'),equivalent_ratio=c.get('C0_over_proof_plus_sampled'),local_gap_lower_mm=c.get('combined_gap_lower_mm'))
        flags=c.get('filters',{})
        # A lower bound below threshold alone does not demonstrate collision.
        gap=True if flags.get('local_proxy_gap') is True else None
        rows.append(candidate(pid,'moment',c,provenance,metrics,{'stations':compatible,'proof_ratio_2':flags.get('proof_ratio_2'),'root_stress_hypothesis':flags.get('root_stress_hypothesis'),'local_proxy_gap':gap},params))
    groups.append(group(pid,'THK RE single-ring local section; equivalent load and section stress comparison only. Original station, ratio/stress and 4 mm proxy lower-bound screen (includes assumed 1 mm debit) retained, mass budget removed.',
                 {'subtotal_kg':'min','root_stress_MPa':'min','equivalent_ratio':'max','local_gap_lower_mm':'max'},['stations','proof_ratio_2','root_stress_hypothesis','local_proxy_gap'],rows))
    return dict(status='RESEARCH_PARETO_ONLY_OPEN',comparison_contract=VERSION,
                nominal_config_sha256=CONFIG_SHA256,source_provenance=provenance,profiles=groups,
                full_system_cost_performance_front_ids=[],hardware_verified_front_ids=[],
                limitations=['No comparable complete candidate-level BOM, manufacturing cost, as-built inertia, assembled stiffness, accuracy or hardware evidence.',
                             'All physical issue groups OPEN; the physical release register remains authoritative.',
                             'Local section results use historical nominal sampled forces, not the hypothetical replacement arm dynamics; no cross-family or integrated candidate ranking.',
                             'Axis extremes are unweighted representatives within a finite set, not optimized product variants.',
                             'Exact numerical differences do not demonstrate engineering significance; uncertainty has not been established.'])


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--evidence-dir',type=Path,default=ROOT/'results')
    ap.add_argument('--report',type=Path,default=ROOT/'results/pareto_exploration.json')
    args=ap.parse_args();args.report.write_text(json.dumps(report(args.evidence_dir),separators=(',',':'))+'\n')
