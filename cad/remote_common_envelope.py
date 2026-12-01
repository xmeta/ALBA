"""Common-mode tension, support and cut screens; hypothetical controlled stops.

No release, actual fault envelope, or hardware guard authorization.
"""
import argparse
import json
import math
from pathlib import Path
from envelope import ROOT,load_model
from remote_inertia_drag import report as drag_report,manifest as drag_manifest,FRACTIONS,DRAGS
from elbow_bearing_reactions import report as bearing_report,manifest as bearing_manifest,force_bound,weights,BELT_Z,FORE_Z
from elbow_distal_loads import report as distal_report,manifest as distal_manifest
from elbow_tension_sensitivity import COMMON_N,tension_state
from system_trade import distal_coefficients
from drive_intake_traces import model_for
from integrated_elbow import MOVES
from evidence_contract import digest

VERSION='alba-remote-common-envelope-v4'
STOP_TIMES=(.1,.2,.5)

def common_group(m,moves,f,D,P,base,c):
    if set(moves)!=set(MOVES):raise ValueError('incomplete move set')
    bounds={};projections={}
    for name,row in moves.items():
        z,=[x for x in row['scenarios'] if (x['downstream_fraction'],x['relative_drag_Nm'])==(f,D)]
        t,=[x for x in z['move_specific_tension_projections'] if x['common_mode_N']==P]
        bounds[name]=z['move_specific_conditional_box_bound_Nm']
        projections[name]=t
    worst=max(bounds.values())
    limiting=sorted(n for n,B in bounds.items() if B==worst)
    lo=min(x['positive_endpoint']['low_span_N'] for x in projections.values())
    hi=max(x['positive_endpoint']['high_span_N'] for x in projections.values())
    all_taut=all(x['conditional_positive_tension'] for x in projections.values())
    R=2*P if all_taut else None
    if (lo>0)!=all_taut:raise ValueError('inconsistent common tension')
    loads=None
    if all_taut:
        # Counterrotation retains the generic ideal bound plus nonnegative
        # terms, so all-move tautness implies the old E=0 row is taut.
        old,=[x for x in base['scenarios'] if x['assumed_common_mode_N']==P and x['hypothetical_additive_abs_Nm']==0.]
        if old['conditional_belt_reaction_N']!=R or old['loads'] is None:raise ValueError('inconsistent support parent')
        loads=old['loads']
    K=c['cut_minimum_moment_mm3']
    return dict(downstream_fraction=f,relative_drag_Nm=D,common_mode_N=P,
                move_bounds_Nm=bounds,max_conditional_bound_Nm=worst,limiting_moves=limiting,
                min_hypothetical_span_N=lo,max_hypothetical_span_N=hi,
                all_moves_positive_tension=all_taut,conditional_belt_only_reaction_N=R,
                reference_margin_N=m.belts.remote_proof_reaction-R if all_taut else None,
                conditional_ideal_support_loads=loads,
                cut_minimum_moment_mm3=K,
                conditional_if_full_bound_torque_crosses_cut_MPa=1000*worst/K if K>0 else None,
                cut_connected=K>0,actual_proof_sufficient=None,physical_gates='OPEN')

def stop_support_projection(alt,p,v,a,R,base):
    """Same validated force lanes, but a separate controlled-stop force box."""
    s0,s=base['support_z_mm'];root=base['root_z_mm'];ro,ri=base['shaft_radii_mm']
    if not (s>0 and s0==-s and root<s0 and ro>ri>=0):raise ValueError('invalid support geometry')
    F=force_bound(alt,p,v,a)
    coeff=weights(FORE_Z,s)
    M=(abs(BELT_Z-root)*R+abs(FORE_Z-root)*F)/1000
    section=math.pi*(ro**4-ri**4)/(4*ro)
    return dict(ideal_distal_force_box_bound_N=F,
                left_radial_triangle_bound_N=R/2+abs(coeff[0])*F,
                right_radial_triangle_bound_N=R/2+abs(coeff[1])*F,
                root_bending_triangle_bound_Nm=M,
                unnotched_root_bending_triangle_bound_MPa=M*1000/section)

def screening_reasons(both,connected,local_pass):
    return [name for name,failed in (
        ('NORMAL_AND_STOP_POSITIVE_TENSION_NOT_ESTABLISHED',not both),
        ('IDEAL_CUT_DISCONNECTED',not connected),
        ('PARENT_LOCAL_SCREEN_NOT_PASSED',not local_pass)) if failed]

def speed_scope(m,b):
    v=b['velocity_bound_rad_s'];limit=m.limits.link_absolute_speed_rad_s
    if not (math.isfinite(v) and math.isfinite(limit) and 0<v<=limit):
        raise ValueError('unsupported benchmark speed scope')
    return dict(scope='BENCHMARK_INITIAL_ABSOLUTE_SPEED_BOX_ONLY',
                per_axis_initial_abs_speed_bounds_rad_s=[v,v],
                configured_per_axis_abs_speed_limit_rad_s=[limit,limit],
                benchmark_to_configured_speed_ratio=v/limit,
                configured_minus_benchmark_rad_s=limit-v,
                covers_configured_speed_box=v==limit,
                actual_validated_command_speed_bound_rad_s=None)

def stop_projection(m,c,b,f,D,P,duration,base,nominal):
    """Assume bounded initial absolute speeds and simultaneous linear stop.

    The commanded velocity ramp is not an emergency stop capability claim.
    No disturbance, tracking error, discontinuity impact or static friction.
    """
    v=b['velocity_bound_rad_s'];a=v/duration
    alt=model_for(m,c);B,H,G=distal_coefficients(alt,b['payload_kg'])
    torque=(B+f*m.drive.extra_inertia2)*a+H*math.hypot(a,v*v)+G+D
    radius=m.belts.remote_teeth*m.belts.pitch/(2*math.pi)
    state=tension_state(torque,radius,P)
    R=state['conditional_belt_radial_reaction_N'];stop_taut=R is not None
    normal_taut=nominal['all_moves_positive_tension'];both=normal_taut and stop_taut
    maxbound=max(torque,nominal['max_conditional_bound_Nm'])
    combined=tension_state(maxbound,radius,P)
    if both!=(combined['conditional_belt_radial_reaction_N'] is not None):raise ValueError('combined tension mismatch')
    limiting=([n for n in nominal['limiting_moves']] if nominal['max_conditional_bound_Nm']==maxbound else [])+(['controlled_stop'] if torque==maxbound else [])
    K=c['cut_minimum_moment_mm3']
    L=stop_support_projection(alt,b['payload_kg'],v,a,R,base) if stop_taut else None
    combined_loads=None;governing=None
    if both:
        normal=nominal['conditional_ideal_support_loads']
        if normal is None or L is None:raise ValueError('missing support projection')
        combined_loads={key:max(normal[key],value) for key,value in L.items()}
        governing={key:[phase for phase,val in (('normal',normal[key]),('controlled_stop',value)) if val==combined_loads[key]] for key,value in L.items()}
    reasons=screening_reasons(both,K>0,c['parent_local_pass'])
    # Separate sensitivity, not the benchmark result and not a verified speed limit.
    limit=m.limits.link_absolute_speed_rad_s;la=limit/duration
    lt=(B+f*m.drive.extra_inertia2)*la+H*math.hypot(la,limit*limit)+G+D
    ls=tension_state(lt,radius,P)
    return dict(stop_time_s=duration,initial_abs_speed_bound_rad_s=v,
                abs_acceleration_bound_rad_s2=a,conditional_torque_box_Nm=torque,
                conditional_tension_difference_bound_N=torque/radius,
                positive_endpoint=state,negative_endpoint=tension_state(-torque,radius,P),
                conditional_positive_tension=stop_taut,
                conditional_stop_ideal_support_loads=L,
                conditional_if_full_stop_bound_torque_crosses_cut_MPa=1000*torque/K if K>0 else None,
                combined_normal_and_stop_positive_tension=both,
                combined_classification='both' if both else 'normal_only' if normal_taut else 'stop_only' if stop_taut else 'neither',
                combined_max_conditional_bound_Nm=maxbound,combined_limiting_conditions=limiting,
                combined_strict_mean_lower_boundary_N=maxbound/(2*radius),
                combined_min_hypothetical_span_N=combined['low_span_N'],combined_max_hypothetical_span_N=combined['high_span_N'],
                combined_conditional_belt_only_reaction_N=combined['conditional_belt_radial_reaction_N'],
                combined_conditional_ideal_support_bounds=combined_loads,
                combined_support_bound_governing_phases=governing,
                conditional_screen_all_three_predicates=not reasons,
                conditional_screen_exclusion_reasons=reasons,
                configured_speed_stop_sensitivity=dict(scope='CONFIGURED_SPEED_HYPOTHESIS_NOT_VALIDATED',
                    per_axis_initial_abs_speed_bounds_rad_s=[limit,limit],abs_acceleration_bound_rad_s2=la,
                    conditional_torque_box_Nm=lt,strict_mean_lower_boundary_N=lt/(2*radius),
                    min_hypothetical_span_N=ls['low_span_N'],max_hypothetical_span_N=ls['high_span_N'],
                    conditional_positive_tension=ls['conditional_belt_radial_reaction_N'] is not None,
                    actual_stop_feasible=None,actual_fault_envelope=None),
                combined_conditional_if_full_bound_torque_crosses_cut_MPa=1000*maxbound/K if K>0 else None,
                cut_connected=K>0,actual_proof_sufficient=None,
                actual_stop_feasible=None,actual_fault_envelope=None,physical_gates='OPEN')

def screening_summary(cases):
    out=[]
    for T in STOP_TIMES:
        bins={(connected,local):dict(count=0,parent_case_ids=set())
              for connected in (False,True) for local in (False,True)}
        included=set();excluded={};total=0;reason_counts={}
        for c in cases:
            for z in c['scenarios']:
                stop,=[x for x in z['hypothetical_controlled_stops'] if x['stop_time_s']==T]
                reasons=stop['conditional_screen_exclusion_reasons']
                if stop['conditional_screen_all_three_predicates']:included.add(c['parent_case_id'])
                else:
                    excluded.setdefault(c['parent_case_id'],set()).update(reasons)
                    for reason in reasons:reason_counts[reason]=reason_counts.get(reason,0)+1
                if stop['combined_normal_and_stop_positive_tension']:
                    row=bins[stop['cut_connected'],c['parent_local_pass']]
                    row['count']+=1;row['parent_case_ids'].add(c['parent_case_id']);total+=1
        out.append(dict(stop_time_s=T,both_tension_count=total,
            both_tension_cross_tab=[dict(cut_connected=k[0],parent_local_pass=k[1],
                scenario_count=v['count'],parent_case_ids=sorted(v['parent_case_ids'])) for k,v in bins.items()],
            conditional_screen_candidate_parent_ids=sorted(included),
            excluded_in_at_least_one_scenario={k:sorted(v) for k,v in sorted(excluded.items())},
            exclusion_reason_scenario_counts=reason_counts,
            hardware_qualified_parent_ids=[]))
    return out

def configured_speed_summary(cases,proof):
    rows=[]
    for p in sorted({c['payload_kg'] for c in cases}):
        for S in STOP_TIMES:
            for P in COMMON_N:
                records=[(c,z,stop,stop['configured_speed_stop_sensitivity'])
                         for c in cases if c['payload_kg']==p
                         for z in c['scenarios'] if z['common_mode_N']==P
                         for stop in z['hypothetical_controlled_stops'] if stop['stop_time_s']==S]
                worst=max(x[3]['strict_mean_lower_boundary_N'] for x in records)
                good=[x for x in records if x[3]['conditional_positive_tension']]
                bins=[dict(cut_connected=k,parent_local_pass=l,
                           scenario_count=sum(x[2]['cut_connected']==k and x[0]['parent_local_pass']==l for x in good))
                      for k in (False,True) for l in (False,True)]
                rows.append(dict(payload_kg=p,stop_time_s=S,common_mode_N=P,scenario_count=len(records),
                    positive_tension_count=len(good),not_positive_tension_count=len(records)-len(good),
                    worst_strict_mean_lower_boundary_N=worst,
                    limiting_scenarios=[dict(parent_case_id=c['parent_case_id'],downstream_fraction=z['downstream_fraction'],
                         relative_drag_Nm=z['relative_drag_Nm']) for c,z,_,q in records if q['strict_mean_lower_boundary_N']==worst],
                    min_hypothetical_span_N=min(x[3]['min_hypothetical_span_N'] for x in records),
                    max_hypothetical_span_N=max(x[3]['max_hypothetical_span_N'] for x in records),
                    belt_only_reference_margin_N=proof-2*P if good else None,
                    positive_tension_cut_local_cross_tab=bins,
                    benchmark_three_predicates_and_configured_stop_positive_count=sum(x[2]['conditional_screen_all_three_predicates'] for x in good),
                    actual_stop_feasible=None,physical_gates='OPEN'))
    return rows

def report(evidence_dir):
    d=distal_report(evidence_dir);dr=drag_report(evidence_dir);br=bearing_report(evidence_dir)
    dm=distal_manifest(d)
    if dr['parent_manifest']!=dm or br['distal_manifest']!=dm:raise ValueError('parent mismatch')
    m=load_model(ROOT/'config/nominal.toml')
    groups={};support={}
    for x in dr['cases']:
        key=(x['parent_case_id'],x['payload_kg'],x['T_s'])
        group=groups.setdefault(key,{})
        if x['move'] in group:raise ValueError('duplicate move')
        group[x['move']]=x
    for x in br['cases']:
        key=(x['parent_case_id'],x['payload_kg'],x['T_s'])
        if key in support:raise ValueError('duplicate support')
        support[key]=x
    cases=[];counts={'infeasible':0,'below_reference':0,'equal_reference':0,'above_reference':0}
    stop_counts=[dict(stop_time_s=T,counts=dict(both=0,normal_only=0,stop_only=0,neither=0)) for T in STOP_TIMES]
    for c in d['cases']:
        for b in c['benchmarks']:
            key=(c['parent_case_id'],b['payload_kg'],b['T_s'])
            base=support[key];moves=groups[key]
            if base['bearing']!=c['bearing'] or base['parent_concept_id']!=c['parent_concept_id'] or base['parent_relief_id']!=c['parent_relief_id'] or any(x['bearing']!=c['bearing'] for x in moves.values()):
                raise ValueError('support identity mismatch')
            rows=[]
            for f in FRACTIONS:
                for D in DRAGS:
                    for P in COMMON_N:
                        x=common_group(m,moves,f,D,P,base,c)
                        margin=x['reference_margin_N']
                        category='infeasible' if margin is None else 'below_reference' if margin>0 else 'equal_reference' if margin==0 else 'above_reference'
                        counts[category]+=1
                        x['classification']=category
                        x['hypothetical_controlled_stops']=[stop_projection(m,c,b,f,D,P,T,base,x) for T in STOP_TIMES]
                        for counter,stop in zip(stop_counts,x['hypothetical_controlled_stops']):
                            counter['counts'][stop['combined_classification']]+=1
                        rows.append(x)
            cases.append(dict(parent_case_id=key[0],payload_kg=key[1],T_s=key[2],bearing=c['bearing'],
                parent_local_pass=c['parent_local_pass'],speed_scope=speed_scope(m,b),parent_relief_id=c['parent_relief_id'],
                parent_concept_id=c['parent_concept_id'],scenarios=rows))
    if len(cases)!=len(groups) or len(cases)!=len(support):raise ValueError('unexpected parent population')
    return dict(study_version=VERSION,status='COMMON_CONDITIONAL_SCREEN_ONLY_OPEN',
                drag_manifest=drag_manifest(dr),bearing_manifest=bearing_manifest(br),distal_manifest=dm,
                common_mode_hypotheses_N=list(COMMON_N),stop_time_hypotheses_s=list(STOP_TIMES),
                classification_counts=counts,combined_stop_classification_counts=stop_counts,
                conditional_screen_summary=screening_summary(cases),
                configured_speed_summary=configured_speed_summary(cases,m.belts.remote_proof_reaction),cases=cases,
                release_readiness=dict(status='BLOCKED_MISSING_PHYSICAL_EVIDENCE',hardware_motion_authorized=False,
                    missing=['manufacturer-approved belt/sprocket selection and working span limits','identified actual stage inertia and losses','measured installed and loaded tensions','actual external disturbance and stop/fault envelope','validated braking, structural proof and fatigue','validated transmitted torque command guard']),
                actual_installed_tension_N=None,manufacturer_working_span_limits_N=None,
                actual_transmitted_envelope=None,actual_stop_fault_envelope=None,command_guard_approved=False,physical_gates='OPEN',
                limitations=['Common loaded mean P fixed across four prescribed nominal moves; no installation tension or actual belt capacity. All-move strict positivity is not a safe operating margin.',
                    'Reuse ideal support load lanes and belt-only force 2P from matched E=0 parent row only when all moves taut. Not actual bearing loads; added inertia is pure torque proxy, drag is a couple, no extra transverse forces identified.',
                    'Cut stress lower bound applies only if full stated bound torque crosses the cut; not actual traction or allowable. Disconnected cut remains unqualified even if positive tension.',
                    'Separate hypothetical controlled linear ramp from independent absolute speeds bounded by nominal benchmark vmax to zero in 0.1/0.2/0.5 s; arbitrary angles; no disturbance, shock, brake capability, tracking, jerk or fault dynamics. No feasibility, emergency-stop rating or actual fault bound.',
                    'Stop support bounds use the stop-specific ideal distal force box and same validated lanes. Combined support bounds are componentwise maxima, not simultaneous peaks; only returned if both nominal and stop taut. Cut connection is independent of positivity.',
                    'Cross-tab counts are scenario counts, not qualified designs; candidate IDs are conditional, excluded IDs can overlap across different scenario assumptions. Configured-speed sensitivity is separate from benchmark conjunction; not a validated command or stop envelope.',
                    'Release readiness is a static missing-evidence record, not executable safety control or authorization. No legacy E addition, proof acceptance, hardware release or guard. Manufacturer limits and measured loads are missing.'])

def manifest(r):
    return dict(study_version=VERSION,drag_report_sha256=r['drag_manifest']['canonical_report_sha256'],
                bearing_report_sha256=r['bearing_manifest']['canonical_report_sha256'],
                distal_report_sha256=r['distal_manifest']['canonical_report_sha256'],canonical_report_sha256=digest(r))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence-dir',type=Path,default=ROOT/'results')
    p.add_argument('--report',type=Path,required=True)
    p.add_argument('--manifest',type=Path,required=True)
    a=p.parse_args();r=report(a.evidence_dir)
    a.report.write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
    a.manifest.write_text(json.dumps(manifest(r),indent=2,allow_nan=False)+'\n')
