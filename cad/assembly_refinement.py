"""Source-conditioned local design corrections; never installed qualification."""
import copy
import math
import sys
from assembly_narrow_phase import primitive_pair, POSITIVE, SEPARATED
from assembly_geometry import pose_assembly, ROOT
sys.path.insert(0, str(ROOT/'optimization'))
from robust_pareto import rank, ISSUE_GROUPS
from evidence_contract import digest


def ilm_partition(motor, fraction):
    # TQ drawing 317934.0101 sheet 1, rotor OD 86 +/- .05, bore 74 H7.
    # Use the generous outer bound and nominal minimum bore; no density model.
    if motor['id']!='ilm115x50' or motor['sku']!='ILM115x50 star-serial' or fraction not in (.15,.20,.25):
        raise ValueError('ILM variant or scenario')
    if motor['kit_mass_kg']!=2.18 or motor['rotor_inertia_kgm2']!=.00079:
        raise ValueError('ILM catalogue transcription')
    m=motor['kit_mass_kg']*fraction
    lo=m*.037**2; hi=m*.043025**2
    return dict(drawing_url=motor['drawing_url'],drawing_sheet=1,
                rotor_outer_diameter_max_mm=86.05,rotor_bore_min_reference_mm=74.,
                assumed_rotor_mass_kg=m,necessary_inertia_interval_kgm2=[lo,hi],
                catalogue_rotor_inertia_kgm2=motor['rotor_inertia_kgm2'],
                minimum_rotor_mass_kg=motor['rotor_inertia_kgm2']/.043025**2,
                necessary_condition_met=lo<=motor['rotor_inertia_kgm2']<=hi,
                actual_mass_split=None,actual_feasibility='unknown')


def ilm_electrical(m, partition):
    """Steady balanced sinusoidal star reference, not an inverter/thermal rating."""
    peak=m['peak_output_torque_Nm'][1]; stop=m['stop_output_torque_triangle_Nm'][1]
    rms=m['matched_output_rms_Nm'][1]; speed=m['stop_output_speed_triangle_rad_s'][1]
    if not all(math.isfinite(v) and v>=0 for v in (peak,stop,rms,speed)):
        raise ValueError('electrical model input')
    rows=[]
    for temp in (20.,60.,100.):
        for factor in (.8,1.):
            R=.254*(1+.00393*(temp-20))/2
            kt=.640*factor; I=stop/kt
            P=1.5*R*(rms/kt)**2
            # Hypothetical isotropic L=terminal L/2, i_d=0, no field weakening.
            E=kt*speed/1.5
            V=math.hypot(E+R*I,15*speed*.00157/2*I)
            rows.append(dict(assumed_winding_C=temp,assumed_Kt_factor=factor,
                peak_current_amplitude_A=peak/kt,stop_current_amplitude_A=I,
                matched_copper_loss_W=P,stop_rectangle_phase_voltage_peak_V=V,
                ideal_48V_SVPWM_phase_limit_V=48/math.sqrt(3),
                ideal_voltage_screen_met=V<=48/math.sqrt(3),
                copper_only_Rth_K_W_for_assumed_40K_rise=40/P if P else None))
    return dict(scenarios=rows,geometry_condition_met=partition['necessary_condition_met'],
                assumption='Copper alpha .00393/K, Kt factor sensitivity; terminal R/2 and L/2, isotropic steady sinusoidal model, independent stop torque/speed rectangle. Not simultaneous measured loads.',
                thermal_path=['winding to stator','stator to fitted housing','housing to ambient'],
                actual_contact_resistance_K_W=None,actual_winding_limit_C=None,
                actual_regeneration_capacity=None,actual_controller_current_A=None,
                actual_thermal_capacity=None)


def correct_geometry(g):
    """Move known conflicting provisional envelopes; retain original witnesses."""
    g=copy.deepcopy(g); parts={c['id']:c for c in g['components']}
    edits=[]
    def relocate(name,z,targets,reason):
        c=parts[name]; before=copy.deepcopy(c)
        if c['geometry_status']!='PROVISIONAL_ENVELOPE':
            raise ValueError('cannot move source stock')
        c['center_mm'][2]=z; c['reference_center_mm'][2]=z
        c['source']+='; axial placement revision (unqualified envelope)'
        pairs=[dict(pair=[name,t],before=primitive_pair(before,parts[t]),
                    after=primitive_pair(c,parts[t])) for t in targets]
        if not all(p['after']==SEPARATED for p in pairs):
            raise ValueError('local placement correction failed')
        edits.append(dict(component_id=name,before_center_mm=before['center_mm'],
                          after_center_mm=c['center_mm'],reason=reason,
                          neutral_pose_pair_checks=pairs,actual_mount=None,
                          required_evidence='Dimensioned load path, fastening, full guard coverage, mass/inertia, tolerance, and independent safety review'))
    if 'spur_supported_shaft' in parts:
        relocate('load_retention',-38.,['spur_wheel_hub','spur_wheel_web','spur_wheel_rim','positive_fore_extension'],
                 'Move provisional local holding envelope off positive-z gear plane; independent structural connection still missing.')
    if 'direct_motor_kit' in parts and g.get('variant_dimensions',{}).get('motor_id')=='ilm115x50':
        relocate('elbow_guard',-36.,['direct_motor_kit'],
                 'Separate existing guard placeholder from motor kit; protective coverage and attachment must be redesigned.')
    g['placement_corrections']=edits
    return pose_assembly(g,0.,0.)


def support_interfaces(g, base):
    """Extend nominal fit evidence for supported spur; no inferred tolerances."""
    out=copy.deepcopy(base); parts={c['id']:c for c in g['components']}
    if 'spur_supported_shaft' not in parts:
        return out
    pairs=[('spur_supported_shaft','spur_support_near'),('spur_supported_shaft','spur_support_far'),
           ('spur_support_near','cartridge_outer_sleeve'),('spur_support_far','cartridge_outer_sleeve'),
           ('spur_supported_shaft','shaft_inner_spacer'),('spur_supported_shaft','spur_pinion'),
           ('positive_fore_extension','spur_wheel_hub')]
    for a,b in pairs:
        x,y=parts[a],parts[b]; r,h,_=x['dimensions_mm']; _,j,ri=y['dimensions_mm']
        off=math.dist(x['center_mm'][:2],y['center_mm'][:2])
        span=max(0.,min(x['center_mm'][2]+h/2,y['center_mm'][2]+j/2)-max(x['center_mm'][2]-h/2,y['center_mm'][2]-j/2))
        out['checks'].append(dict(male_id=a,female_id=b,interface='supported spur nominal fit',
             nominal_male_diameter_mm=2*r,nominal_female_diameter_mm=2*ri,
             nominal_diametral_gap_mm=2*(ri-r),nominal_axis_offset_mm=off,
             nominal_axial_engagement_mm=span,nominal_contact_only=abs(ri-r)<1e-9 and off<1e-9 and span>0,
             male_tolerance_mm=None,female_tolerance_mm=None,assembly_temperature_C=None,
             worst_case_fit_interval_mm=None,actual_fit_verified=False,
             required_evidence='Shaft/housing fit, shoulder fillet, bearing clearance, axial retention and inspected drawing'))
    out['check_count']=len(out['checks'])
    return out


def issues(package):
    p=package['narrow_phase']; geometry=package['geometry']; parts={c['id']:c for c in geometry['components']}
    out=[]
    for r in p['observed_pairs']:
        a,b=r['pair']; states={k:v for k,v in r['counts'].items() if k!=SEPARATED and v}
        if not states: continue
        mesh={a,b}=={'spur_pinion','spur_wheel_rim'}
        out.append(dict(pair=[a,b],counts=states,witnesses=r['witnesses'],
            classification='INTENDED_GEAR_MESH_STOCK_NOT_TOOTH_GEOMETRY' if mesh else
            'NOMINAL_INTERFACE_UNVERIFIED' if r['nominal_interface'] else 'UNCLASSIFIED_MODEL_PAIR',
            geometry_status=[parts[a]['geometry_status'],parts[b]['geometry_status']],
            required_resolution='Generate actual involute teeth and check backlash/phase' if mesh else
            'Obtain mating drawings and tolerances; revise stock/placement and rerun pose checks',
            actual_interference=None))
    return dict(candidate_id=package['candidate_id'],pairs=out,actual_collision_free=None)


def modeled_front(intake, comparison):
    """Finite common mechanical intervals only; excluded mass hypotheses retained."""
    metrics=intake['candidates'][0]['modeled_metrics']
    profile=dict(id='combined-finite-mechanical-v1',evidence_level='CALCULATED_FINITE_HYPOTHESES',
                 objectives={k:'min' for k in metrics})
    population={c['id']:[c['modeled_metrics']] for c in intake['candidates']}
    rejected=[]
    for cid,r in comparison['ledger'].items():
        if cid in population: continue
        cases=[]
        for s in r['model_scenarios']:
            condition=s['model'].get('rotor_partition_check')
            if condition and not condition['necessary_condition_met']:
                rejected.append(dict(candidate_id=cid,scenario_id=s['id'],reason='necessary rotor inertia bound violated'))
                continue
            m=s['common_modeled_metrics']
            if m is None or set(m)!=set(metrics):
                raise ValueError('missing common mechanical metrics')
            cases.append(m)
        if not cases: raise ValueError('no modeled scenario')
        population[cid]=cases
    rows=[dict(id=cid,profile=profile['id'],evidence_level=profile['evidence_level'],
               feasibility='feasible',intervals={k:[min(m[k] for m in values),max(m[k] for m in values)] for k in metrics},
               physical_issue_groups={i:'OPEN' for i in ISSUE_GROUPS}) for cid,values in sorted(population.items())]
    ranking=rank(profile,rows)
    # Store one sufficient witness per dominated design, plus the digest of
    # the complete deterministic ranking. Avoid duplicating quadratic evidence.
    compact={k:v for k,v in ranking.items() if k not in ('witnesses','dominated_by','unresolved_competitors')}
    compact['one_dominance_witness']={k:v[0] for k,v in ranking['witnesses'].items()}
    compact['unresolved_competitor_counts']={k:len(v) for k,v in ranking['unresolved_competitors'].items()}
    return dict(profile=profile,candidate_count=len(rows),scenario_count=sum(len(x) for x in population.values()),
                rejected_model_scenarios=rejected,ranking=compact,complete_ranking_sha256=digest(ranking),input_sha256=digest(rows),
                scope='Finite mechanical calculation only, feasible means evaluable under retained hypotheses, not installed or routing feasible. No cost or safety credit.',
                installed_front_ids=[],release_authority=False)
