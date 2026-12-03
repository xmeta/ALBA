"""Issue #4 load-retention engineering reference; not hardware qualification."""
import math
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = 'alba-assembly-retention-v1'
FAULTS = {
    'belt': ('remote belt rupture/tooth jump', 'base transfer brake loses elbow load path'),
    'cable': ('cable/termination rupture or slack', 'base transfer brake loses elbow load path'),
    'direct': ('motor torque loss, rotor/output attachment failure', 'motor holding torque is not independent retention'),
    'spur': ('pinion/tooth/shaft or motor mount failure', 'motor-side brake cannot bridge broken mesh'),
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def finite(x):
    return type(x) in (int,float) and math.isfinite(x)


def close(a,b):
    return finite(a) and finite(b) and math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-12)


def assess_retention(package):
    """Return a candidate-specific modeled demand and staged acceptance plan."""
    with (ROOT/'config/nominal.toml').open('rb') as f:
        cfg = tomllib.load(f)
    cid,a = package['candidate_id'],package['architecture']
    ass = package['assessment']
    require(a in FAULTS and cid==ass['candidate_id'] and a==ass['architecture']
            and package['source_identity']==ass['source_identity']
            and package['modeled_link_mass_com_inertia']==ass['modeled_link_mass_com_inertia'],
            'candidate identity mismatch')
    require(ass['physical_gates']=='OPEN' and ass['hardware_motion_authorized'] is False,
            'research-only input required')
    gates = [g for g in ass['physical_tests'] if g['id']=='joint_safety']
    require(len(gates)==1 and gates[0]['issue']==4 and gates[0]['status']=='OPEN'
            and gates[0]['evidence'] is None, 'issue 4 gate mismatch')
    u,f = package['modeled_link_mass_com_inertia']
    require(all(len(r)==3 and all(finite(v) for v in r) and r[0]>0 and r[2]>=0 for r in (u,f)),
            'invalid mass properties')
    m1,c1,i1 = u
    m2,c2,i2 = f
    require(close(m1+m2,package['modeled_metrics']['moving_allocation_kg']), 'mass mismatch')
    L1,L2 = cfg['arm']['L1'],cfg['arm']['L2']
    tool = cfg['arm']['tool_mass']
    speed = cfg['limits']['link_absolute_speed_rad_s']
    require(finite(speed) and speed>0,'invalid speed reference')
    static = ass['static_loads']
    require(static['pose_absolute_deg']==[0.,0.] and static['link_lengths_m']==[L1,L2]
            and static['gravity_m_s2']==9.81,'static source scope')
    require(len(static['cases'])==2 and {x['payload_kg'] for x in static['cases']}=={3.,5.},
            'payload coverage')
    rows=[]
    for case in sorted(static['cases'],key=lambda x:x['payload_kg']):
        p=case['payload_kg']
        mt=p+tool
        g1=9.81*(m1*c1+(m2+mt)*L1)
        g2=9.81*(m2*c2+mt*L2)
        A=i1+m1*c1*c1+(m2+mt)*L1*L1
        B=i2+m2*c2*c2+mt*L2*L2
        H=L1*(m2*c2+mt*L2)
        coeff=case['absolute_axis_inertia_coefficients_kgm2']
        require(all(close(coeff[k],v) for k,v in [('A',A),('B',B),('H',H)])
                and close(case['tool_mass_kg'],tool)
                and case['full_gravity_compensation_credit_Nm']==0
                and len(case['absolute_axis_torque_Nm'])==len(case['relative_axis_torque_Nm'])==2
                and all(close(x,y) for x,y in zip(case['absolute_axis_torque_Nm'],[g1,g2]))
                and all(close(x,y) for x,y in zip(case['relative_axis_torque_Nm'],[g1+g2,g2])),
                'static torque/inertia evidence mismatch')
        require(all(finite(v) for v in (A,B,H,g1,g2)) and A>0 and B>0 and A*B>=H*H,
                'invalid inertia')
        # Absolute coordinate speed box |phi_dot_i|<=speed, all relative poses.
        # T=1/2(A*w1²+B*w2²+2H*cos(phi1-phi2)*w1*w2).
        energy=.5*(A+B+2*abs(H))*speed**2
        # Fixed shoulder is a separate conditional elbow-only case, not
        # a bound on a coupled or failed shoulder.
        elbow_energy=.5*B*speed**2
        gravity_range=2*(abs(g1)+abs(g2))
        elbow_gravity_range=2*abs(g2)
        rows.append(dict(payload_kg=p,tool_mass_kg=tool,
            static_absolute_axis_hold_Nm=[abs(g1),abs(g2)],
            static_relative_shoulder_hold_Nm=abs(g1)+abs(g2),
            static_relative_elbow_hold_Nm=abs(g2),
            horizontal_signed_relative_torque_Nm=[g1+g2,g2],
            nominal_absolute_brake_target_Nm=[cfg['holding_brakes']['phi1_static_rated_Nm'],
                                              cfg['holding_brakes']['phi2_static_rated_Nm']],
            absolute_axis_inertia_coefficients_kgm2=dict(A=A,B=B,H=H),
            speed_box_absolute_rad_s=[speed,speed],relative_speed_box_rad_s=[speed,2*speed],
            whole_moving_body_kinetic_energy_upper_J=energy,
            fixed_shoulder_elbow_kinetic_energy_upper_J=elbow_energy,
            whole_gravity_potential_drop_upper_J=gravity_range,
            fixed_shoulder_elbow_gravity_drop_upper_J=elbow_gravity_range,
            whole_kinetic_plus_gravity_reference_J=energy+gravity_range,
            fixed_shoulder_elbow_kinetic_plus_gravity_reference_J=elbow_energy+elbow_gravity_range,
            actual_stop_energy_J=None,actual_stop_time_s=None,actual_stop_distance_rad=None,
            actual_brake_engagement_s=None,actual_required_rated_torque_Nm=None))
    metrics = package['modeled_metrics']
    stop={k:v for k,v in metrics.items() if k.startswith('max_stop_')}
    require(stop and all(finite(v) and v>=0 for v in stop.values()),'missing stop source metrics')
    paths=[
        dict(fault='whole system power loss with intact transmission',
             load_path='base load-side shoulder output and elbow output retention; architecture-specific linkage',
             required='normally applied holding and measured engagement; no motor torque credit'),
        dict(fault=FAULTS[a][0],load_path=FAULTS[a][1],
             required='independent elbow-local retention bridging upper and fore structure, or engineered containment'),
        dict(fault='primary transmission break',
             load_path='motor-side brake is upstream of failure',
             required='base load-side shoulder restraint downstream of broken transmission'),
        dict(fault='retention mount or structural joint failure',
             load_path='local brake alone may share failed structure',
             required='independent structural containment or alternate rated load path; common-cause analysis'),
        dict(fault='balancer clamp/power loss or encoder fault',
             load_path='no balancer or active control credit in static calculation',
             required='passive retention and fault-latched restart interlock')]
    components=[
        ('base_shoulder_load_side_hold',1,'normally applied load-side restraint; candidate coordinate and mounting'),
        ('elbow_independent_local_hold',1,'independent local latch/brake or engineered retention concept'),
        ('base_transfer_hold',1 if a in ('belt','cable') else None,'base transfer brake only where actual transfer axis exists'),
        ('mounts_and_fasteners',None,'rated structural interfaces, independent anchors and fasteners'),
        ('containment',None,'guard/catch with independently verified energy and load capacity'),
        ('sensing_and_interlocks',None,'engagement sensing, safe restart and fault detection')]
    procurement=[dict(id=k,concept_quantity_per_robot=q,required_specification=spec,
                      actual_SKU=None,actual_quantity_verified=False,
                      lots={str(n):dict(concept_quantity=q*n if q is not None else None,
                                        actual_required_quantity=None,quote_JPY=None) for n in (1,10,100)},
                      actual_mass_kg=None,quote_request_sent=False,actual_strength=None,
                      actual_mounting=None,actual_response_s=None) for k,q,spec in components]
    stages=[
        ('design_review','Review load path, coordinates, common-cause failure, rated mount and containment drawings',
         ['dimensioned drawings','manufacturer holding/dynamic ratings','reviewed hazard analysis']),
        ('unenergized_fixture','Define isolated restrained component fixture and metrology; verify independent support',
         ['fixture strength and calibration evidence','approved load/energy limits','secondary containment']),
        ('static_hold','Plan isolated intact-path and independent-path static holding verification',
         ['calibrated torque and displacement','pre/post zero shift, drag and witness marks','approved acceptance thresholds']),
        ('engagement_transient','Plan guarded instrumented engagement/deceleration characterization',
         ['engagement delay, travel, energy and temperature traces','wear state and restart interlock evidence']),
        ('broken_path','Plan separately contained transmission-disconnection fault verification',
         ['independent restraint load path evidence','measured displacement and retained load','no reliance on broken path']),
        ('system_acceptance','Review accumulated evidence at candidate-specific task loads and duty',
         ['independent reviewer approval','all applicable gates closed','signed safety acceptance'])]
    return dict(version=VERSION,candidate_id=cid,architecture=a,source_identity=package['source_identity'],
        modeled_requirements=rows,source_stop_metrics=stop,
        source_stop_metrics_scope='upstream ideal moving-body stop triangle references; not brake torque or energy ratings',
        assumptions=['Planar modeled links and TCP point loads, no balancer or friction credit.',
                     'Absolute axes phi1,phi2; relative q1=phi1, q2=phi2-phi1; virtual work maps torque to sum,second.',
                     'Speed limit is a nominal modeled absolute-axis box, not verified fault speed.',
                     'Kinetic envelope excludes unmodeled rotor/drive inertia, spring and elastic stored energy, out-of-plane loads.',
                     'Gravity drop spans the full mathematical range; no actual stop travel is assumed.',
                     'Energy sums are conditional rigid moving-body references, not installed brake capacity or proof loads.',
                     '25 Nm per absolute axis is existing nominal static target only, not relative-axis or dynamic qualification.'],
        fault_paths=paths,proposed_components=procurement,
        staged_fixture_plan=[dict(id=k,scope=s,required_evidence=e,status='OPEN',authorized=False,
                                  actual_result=None,approved_test_load=None,approved_acceptance_thresholds=None,
                                  equipment_available=None,calibration_record=None,actual_cost_JPY=None)
                             for k,s,e in stages],
        acceptance_sources=['docs/11-validation-safety.adoc','docs/16-power-loss-and-load-path.adoc',
                            'config/nominal.toml','results/release_gate_status.txt','Issue #4'],
        issue4_status='OPEN',physical_gates='OPEN',hardware_motion_authorized=False,
        proof_test_authorized=False,procurement_authorized=False,actual_complete_cost_JPY=None,
        release_authority=False)
