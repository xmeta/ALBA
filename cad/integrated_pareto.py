"""Current integrated ALBA comparison fronts, without a fixed mass cutoff.

Only compare like-for-like metrics. OPEN research fronts never release hardware.
"""
import argparse
import itertools
import json
import math
import sys
from dataclasses import replace
from pathlib import Path
from envelope import ROOT,load_model
sys.path.insert(0,str(ROOT/'optimization'))
from evidence_contract import digest,_compare
from pareto import rank,ISSUE_GROUPS
from transmission_evidence_ledger import read_json
from integrated_elbow import model_from_rows,MOVES
from coupled_support_lanes import unique_map
from evidence_mass_tip import SCENARIOS
from tendon_drive_concept import DIAMETERS,WALLS,boxes,load_reference

COMMON={'moving_allocation_kg':'min','distal_torque_triangle_Nm':'min','distal_force_triangle_N':'min'}
BELT={**COMMON,'normal_peak_motor_Nm':'min','matched_rms_motor_Nm':'min','normal_source_peak_W':'min',
      'matched_mean_positive_power_W':'min','stop_motor_triangle_Nm':'min','stop_source_triangle_W':'min'}
CABLE={**COMMON,'full_strand_stiffness_reference_Nm_rad':'max','metal_stress_reference_MPa':'min',
       'drum_shell_polar_section_mm4':'max'}
FULL={**COMMON,'complete_installed_mass_kg':'min','complete_cost_JPY':'min','assembled_stiffness_Nm_rad':'max',
      'assembled_TCP_rms_m':'min','actual_cycle_energy_J':'min','actual_thermal_margin_C':'max'}
UNKNOWN=('complete_installed_mass_kg','complete_cost_JPY','assembled_stiffness_Nm_rad',
         'assembled_TCP_rms_m','actual_cycle_energy_J','actual_thermal_margin_C')
PROFILES=(
    ('common_planar_reference',COMMON,(), 'All concepts: identical ideal rigid-body motion-box references only; no comparative drive efficiency, strength, stiffness or cost.'),
    ('belt_model_reference',BELT,('normal_peak','matched_rms','stop_model'), 'Existing belt-model cohort only. Family mass substitutions are references, not approved belt changes.'),
    ('cable_elastic_reference',CABLE,(), 'Cable cohort only: assumed EA, stress and shell section geometry, not actual assembled stiffness/strength.'),
    ('cable_assumed_stress_reference',CABLE,('assumed_stress',), 'Same cable cohort restricted by illustrative 400 MPa reference, not actual allowable.'),
    ('full_system_evidence',FULL,('actual_qualified',), 'Full physical system comparison requires complete evidence; no imputation.')
)

def id_for(kind,*parts):
    return kind+':'+json.dumps(parts,separators=(',',':'),ensure_ascii=True)

def common(m,rows,rec,motion):
    alt,u,f=model_from_rows(m,rows)
    if rec is not None:
        _compare(list(u),rec['upper_mass_com_I'],'upper mass properties')
        _compare(list(f),rec['fore_mass_com_I'],'fore mass properties')
    vals=[load_reference(alt,b) for b in motion]
    return dict(moving_allocation_kg=u[0]+f[0],
        distal_torque_triangle_Nm=max(x['torque_triangle_Nm'] for x in vals),
        distal_force_triangle_N=max(x['distal_force_triangle_N'] for x in vals))

def belt_metrics(p):
    cycles=p['cycles'];stops=p['stops']
    c=unique_map(cycles,lambda x:(x['payload_kg'],x['setting_kg'],x['move'],x['drag_Nm']),72)
    expected=set(itertools.product((3.,5.),(0.,3.,5.),MOVES,(0.,.25,1.)))
    if set(c)!=expected or len(stops)!=192:raise ValueError('task population')
    matched=[x for x in cycles if x['payload_kg']==x['setting_kg']]
    if len(matched)!=24:raise ValueError('matched population')
    return dict(normal_peak_motor_Nm=max(max(x['motor_peak_abs_torque_Nm']) for x in cycles),
        matched_rms_motor_Nm=max(max(x['motor_rms_torque_Nm']) for x in matched),
        normal_source_peak_W=max(x['bus_peak_source_W'] for x in cycles),
        matched_mean_positive_power_W=max(x['mean_positive_bus_power_W'] for x in matched),
        stop_motor_triangle_Nm=max(max(x['bounds']['motor_torque_bound_Nm']) for x in stops),
        stop_source_triangle_W=max(x['bounds']['source_upper_W'] for x in stops))

def candidate(kind,key,metrics,screens,source):
    return dict(id=id_for(kind,*key),kind=kind,source_identity=list(key),source_sha256=source,
        metrics={**metrics,**{k:None for k in UNKNOWN}},screens=screens,
        physical_issue_groups={k:'OPEN' for k in ISSUE_GROUPS},actual_qualified=False)

def profile_result(pid,obj,required,description,candidates):
    p=dict(id=pid,objectives=obj,screens=list(required),scope=description,
           engineering_significance='UNDETERMINED; exact floating-point finite-set ordering, not an engineering margin')
    rows=[dict(c,profile=pid,screens={k:c['screens'].get(k) for k in required}) for c in candidates]
    return dict(profile=p,candidate_ids=sorted(c['id'] for c in rows),ranking=rank(p,rows))

def report(m,parent,tendon):
    if parent['study_version']!='alba-evidence-mass-tip-v1' or tendon['study_version']!='alba-tendon-drive-concept-v1' or tendon['parent_sha256']!=digest(parent):raise ValueError('lineage')
    parents=unique_map(parent['cases'],lambda x:(x['case_id'],x['design_id'],x['scenario']),72)
    keys={(a,b) for a,b,c in parents}
    if len(keys)!=12 or set(parents)!={(a,b,s[0]) for (a,b),s in itertools.product(keys,SCENARIOS)}:raise ValueError('parent population')
    cables=unique_map(tendon['cases'],lambda x:(x['case_id'],x['design_id'],x['diameter_mm'],x['shell_wall_mm']),96)
    if set(cables)!={(a,b,d,w) for (a,b),d,w in itertools.product(keys,DIAMETERS,WALLS)}:raise ValueError('cable population')
    ph=digest(parent);th=digest(tendon);out=[];baseline={}
    for key,p in sorted(parents.items()):
        e=p['reconciliation']['modeled_extra_inertia_kgm2']
        alt=replace(m,drive=replace(m.drive,extra_inertia1=e[0],extra_inertia2=e[1]))
        motion=boxes(p)
        g=common(alt,p['mass_ledger'],p['reconciliation'],motion)
        _compare(g['moving_allocation_kg'],p['reconciliation']['moving_link_allocation_kg'],'belt mass')
        baseline[key]=g
        out.append(candidate('belt',key,{**g,**belt_metrics(p)},
            dict(normal_peak=p['normal_peak_all'],matched_rms=p['matched_normal_rms_all'],stop_model=p['stop_model_all'],actual_qualified=None),ph))
    for key,c in sorted(cables.items()):
        pk=(*key[:2],'G_tip_compact');p=parents[pk];e=p['reconciliation']['modeled_extra_inertia_kgm2']
        alt=replace(m,drive=replace(m.drive,extra_inertia1=e[0],extra_inertia2=e[1]))
        g=common(alt,c['updated_mass_ledger'],c,boxes(p));q=c['conditional_load'];geo=c['geometry']
        _compare(g['moving_allocation_kg'],c['updated_mass_kg'],'cable mass')
        _compare(g['distal_torque_triangle_Nm'],q['torque_triangle_Nm'],'cable torque')
        _compare(g['distal_force_triangle_N'],q['distal_force_triangle_N'],'cable force')
        _compare(baseline[pk]['distal_torque_triangle_Nm'],c['baseline_reference_max_torque_Nm'],'baseline torque')
        _compare(baseline[pk]['distal_force_triangle_N'],c['baseline_reference_max_force_N'],'baseline force')
        shell=next(a for a in geo['drum_annuli'] if a['name']=='cable_drum_shell')
        out.append(candidate('cable',key,{**g,
            'full_strand_stiffness_reference_Nm_rad':geo['reference_torsional_stiffness_full_length_Nm_rad'],
            'metal_stress_reference_MPa':q['high_span_metal_stress_MPa'],
            'drum_shell_polar_section_mm4':math.pi*(shell['ro']**4-shell['ri']**4)/2},
            dict(assumed_stress=q['reference_stress_met'],actual_qualified=None),th))
    profiles=[]
    for pid,obj,required,description in PROFILES:
        cohort=[c for c in out if (not pid.startswith('belt_') or c['kind']=='belt') and (not pid.startswith('cable_') or c['kind']=='cable')]
        profiles.append(profile_result(pid,obj,required,description,cohort))
    return dict(study_version='alba-integrated-pareto-v1',parent_sha256=ph,tendon_sha256=th,
        mass_reference_kg=m.arm.moving_arm_mass_target,mass_reference_is_exclusion=False,
        candidate_count=len(out),candidates=out,profiles=profiles,
        full_system_cost_performance_front_ids=profiles[-1]['ranking']['conditional_front_ids'],
        hardware_verified_front_ids=[],actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Finite conditional comparisons, not a global optimum. No mass threshold, weighted score or forced number of representatives. Axis extremes and dominance witnesses apply only to the named profile.',
            'Common profile omits stiffness, strength, cost and actual drive performance; a dominated common proxy may remain valuable when missing dimensions are resolved. Cable geometry and belt-model electrical metrics are not interchangeable.',
            'Unknown costs and full-system metrics remain null; no physical candidate is promoted. Safety gates are not objectives that can be traded away.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    r=report(load_model(ROOT/'config/nominal.toml'),read_json(a.evidence_dir/'cad_evidence_mass_tip.json'),read_json(a.evidence_dir/'cad_tendon_drive_concept.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
