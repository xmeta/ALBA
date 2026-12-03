"""ILM mount stock replacement, modeled dynamics and retention sensitivity."""
import copy
import math
import tomllib

from assembly_geometry import _source_case
from direct_drive_reference import INTERFACE, summarize
from envelope import ROOT, load_model
from evidence_contract import digest
from four_architecture_front import evaluate
from assembly_refinement import ilm_electrical, ilm_partition
from harmonized_mechanical_front import tracks, canonical_boxes
from integrated_elbow import model_from_rows
from motor_catalogue_reference import reference

STOCK = {
    'ilm_housing_stock_proposal': ('upper', [61.5, 52.4, 57.5]),
    'ilm_shaft_sleeve_stock_proposal': ('fore', [37., 54.2, 32.]),
}
ALLOWANCES = {'ilm_upper_interface': 'upper', 'ilm_fore_interface': 'fore'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def finite(v):
    return type(v) in (float, int) and math.isfinite(v)


def close(a, b):
    return finite(a) and finite(b) and math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-12)


def unique(rows, key):
    result = {r[key]: r for r in rows}
    require(len(result) == len(rows), 'duplicate ' + key)
    return result


def mount_rows(case, mount, model):
    """Validate identity, old allocation, stock geometry and conserved mass."""
    ledger = copy.deepcopy(case['mass_ledger'])
    by = {(r['owner'],r['name']):r for r in ledger}
    require(len(by)==len(ledger), 'duplicate owner/name')
    for r in ledger:
        require(r['owner'] in ('upper', 'fore') and all(finite(v) for v in
                (r['mass_kg'], r['x_m'], r.get('y_m', 0.), r['I_com_kgm2']))
                and r['mass_kg'] > 0 and r['I_com_kgm2'] >= 0, 'invalid ledger row')
    old = []
    for name, owner in ALLOWANCES.items():
        matches = [r for r in ledger if r['name']==name]
        require(len(matches)==1, 'interface allocation identity')
        r = matches[0]
        require(r['owner'] == owner and close(r['mass_kg'], INTERFACE/2),
                'interface allocation mismatch')
        old.append(r)
    _, u, f = model_from_rows(model, ledger)
    require(len(case['modeled_link_mass_com_inertia'])==2,'old link count')
    for actual, declared in zip((u, f), case['modeled_link_mass_com_inertia']):
        require(len(declared) == 3 and all(close(a, b) for a,b in zip(actual, declared)),
                'old link mass properties mismatch')
    require(close(u[0]+f[0], case['modeled_moving_mass_kg']), 'old mass mismatch')
    require(mount['included_in_common_dynamics'] is False and
            mount['actual_mass_match_verified'] is False, 'stock already included or qualified')
    parts = unique(mount['geometry']['components'], 'id')
    refs = unique(mount['stock_mass_references'], 'component_id')
    require(set(refs) == set(STOCK) and not (set(STOCK) & {r['name'] for r in ledger}), 'stock identity')
    new = []
    for name, (owner, dims) in STOCK.items():
        c, r = parts[name], refs[name]
        require(c['attachment_group'] == owner and c['shape'] == 'ring' and
                c['axis'] == 'z' and c['dimensions_mm'] == dims and
                c['reference_center_mm'] == [1000*model.arm.L1, 0., 0.],
                'stock geometry mismatch')
        ro, h, ri = dims
        volume = math.pi*(ro**2-ri**2)*h
        require(close(r['assumed_density_kg_m3'], 2700.) and
                close(r['volume_mm3'], volume) and r['actual_mass_kg'] is None,
                'stock volume or density mismatch')
        m = volume*2700e-9
        require(close(m, r['assumed_stock_mass_kg']), 'stock mass mismatch')
        new.append(dict(name=name, owner=owner, mass_kg=m,
                        x_m=model.arm.L1 if owner=='upper' else 0., y_m=0.,
                        I_com_kgm2=m*(ro**2+ri**2)/2e6))
    added = sum(r['mass_kg'] for r in new)
    require(close(added, mount['stock_mass_total_kg']), 'total stock mass mismatch')
    require(len(mount['existing_interface_allowances_kg'])==3 and
            all(close(v, INTERFACE) for v in mount['existing_interface_allowances_kg']),
            'mount allowance reference mismatch')
    updated = [r for r in ledger if r['name'] not in ALLOWANCES]+new
    alt, nu, nf = model_from_rows(model, updated)
    require(close(nu[0]+nf[0], u[0]+f[0]-INTERFACE+added), 'mass conservation')
    return updated, old, new, alt, nu, nf


def retention(u, f, metrics, config):
    """Conditional rigid-body envelope; no brake rating or proof load implied."""
    require(all(len(r)==3 and all(finite(v) for v in r) and r[0]>0 and r[2]>=0
                for r in (u,f)), 'retention mass properties')
    L1,L2,tool = (config['arm'][k] for k in ('L1','L2','tool_mass'))
    speed = config['limits']['link_absolute_speed_rad_s']
    require(all(finite(v) and v>0 for v in (L1,L2,speed)) and
            finite(tool) and tool>=0, 'retention configuration')
    stop = metrics['stop_output_torque_triangle_Nm']
    require(len(stop)==2 and all(finite(v) and v>=0 for v in stop), 'stop demand')
    m1,c1,i1=u
    m2,c2,i2=f
    rows=[]
    for p in (3.,5.):
        mt=p+tool
        g1=9.81*(m1*c1+(m2+mt)*L1)
        g2=9.81*(m2*c2+mt*L2)
        A=i1+m1*c1*c1+(m2+mt)*L1*L1
        B=i2+m2*c2*c2+mt*L2*L2
        H=L1*(m2*c2+mt*L2)
        require(all(finite(v) for v in (g1,g2,A,B,H)) and A>0 and B>0
                and A*B>=H*H, 'retention inertia')
        E=.5*(A+B+2*abs(H))*speed**2
        elbow=.5*B*speed**2
        G=2*(abs(g1)+abs(g2))
        Ge=2*abs(g2)
        rows.append(dict(payload_kg=p, static_relative_shoulder_hold_Nm=abs(g1)+abs(g2),
                         static_relative_elbow_hold_Nm=abs(g2),
                         absolute_axis_inertia_coefficients_kgm2=dict(A=A,B=B,H=H),
                         whole_moving_body_kinetic_energy_upper_J=E,
                         fixed_shoulder_elbow_kinetic_energy_upper_J=elbow,
                         whole_gravity_potential_drop_upper_J=G,
                         fixed_shoulder_elbow_gravity_drop_upper_J=Ge,
                         whole_kinetic_plus_gravity_reference_J=E+G,
                         fixed_shoulder_elbow_kinetic_plus_gravity_reference_J=elbow+Ge))
    return dict(payload_cases=rows, relative_stop_output_torque_triangle_Nm=stop,
                absolute_speed_box_rad_s=[speed,speed],
                scope='No balancer/friction credit; conditional nominal absolute speed box, full mathematical gravity drop, no unmodeled elastic or drive energy.',
                required_load_path='Independent elbow-local restraint bridging upper and fore; base load-side shoulder restraint; containment for common structural failure.',
                actual_retention_capacity=None, actual_engagement_time_s=None,
                actual_stop_energy_J=None, actual_mount_capacity=None,
                acceptance_issue=4, physical_gates='OPEN', hardware_motion_authorized=False)


def support_force_reference(model, motion):
    """Planar distal moving-body force triangle, not installed bearing load."""
    a=model.arm; rows=[]
    for b in motion:
        if b['kind']!='stop': continue
        mt=b['payload_kg']+a.tool_mass
        h1,h2=[math.hypot(acc,speed**2) for acc,speed in zip(b['a'],b['V'])]
        force=(a.m2+mt)*(9.81+a.L1*h1)+(a.m2*a.c2+mt*a.L2)*h2
        require(finite(force) and force>=0,'distal force reference')
        rows.append(dict(payload_kg=b['payload_kg'],setting_kg=b['setting_kg'],pose=b['pose'],
                         ray=b['ray'],planar_distal_force_triangle_N=force))
    require(len(rows)==192,'distal stop coverage')
    return dict(stop_count=len(rows),max_witness=max(rows,key=lambda r:r['planar_distal_force_triangle_N']),
                actual_axial_force_N=None,actual_bearing_capacity=None,
                scope='Rigid fore moving-body force only; motor magnetic forces, preload, axial/off-plane loads and actual support geometry unknown')


def ilm_study(report, sources):
    drive=report['drive_improvements']['direct_large_motor_sensitivity']
    variant,= [v for v in report['improved_cad']['variants'] if 'mount_study' in v]
    seed,= [p for p in report['packages'] if p['architecture']=='direct']
    parent=_source_case(sources,'belt',seed['source_identity'][:2]+['G_tip_compact'])
    model=load_model(ROOT/'config/nominal.toml')
    with (ROOT/'config/nominal.toml').open('rb') as f:
        cfg=tomllib.load(f)
    prepared,motion=tracks(),canonical_boxes(parent)
    cases=unique(drive['cases'],'rotor_fraction_assumption')
    require(variant['candidate_id']==seed['candidate_id']+'|ilm115x50-v1:[]' and
            variant['geometry']['variant_source_sha256']==digest(drive) and
            variant['mount_study']['candidate_id']==variant['candidate_id'],
            'mount source candidate lineage')
    require(set(cases)=={.15,.20,.25}, 'rotor coverage')
    rows=[]
    for fraction,case in sorted(cases.items()):
        partition=ilm_partition(drive['motor'],fraction)
        require(partition==case['rotor_partition_check'] and
                case['id']==seed['candidate_id']+'|ilm115x50:rotor_fraction='+str(fraction),
                'rotor lineage')
        if not partition['necessary_condition_met']:
            require(fraction==.15, 'unexpected invalid rotor case')
            continue
        ledger,old,new,alt,u,f=mount_rows(case,variant['mount_study'],model)
        before_u,before_f=case['modeled_link_mass_com_inertia']
        m=summarize(alt,'relative',parent)['metrics']
        common,detail=evaluate(model,ledger,dict(upper_mass_com_I=list(u),
                               fore_mass_com_I=list(f)),prepared,motion)
        require(detail['matched_cycle_count']==24 and detail['stop_count']==192,
                'common evaluation coverage')
        rows.append(dict(scenario_id=case['id'],source_case_digest=digest(case),
                         removed_allowances=old,added_stock=new,mass_ledger=ledger,
                         modeled_link_mass_com_inertia=[u,f],
                         before_common=case['common_modeled_metrics'],after_common=common,
                         common_comparison_detail=detail,modeled_metrics=m,
                         scalar_reference=reference(m,drive['motor']),
                         electrical_sensitivity=ilm_electrical(m,partition),
                         distal_support_force_reference=support_force_reference(alt,motion),
                         retention_before=retention(before_u,before_f,case['modeled_metrics'],cfg),
                         retention_after=retention(u,f,m,cfg),
                         actual_feasibility='unknown',actual_retention_capacity=None))
    require(len(rows)==2,'valid rotor coverage')
    return dict(parent_candidate_id=variant['candidate_id'],
                study_id=variant['candidate_id']+'|mount-stock-retention-v1',
                mount_geometry_digest=digest(variant['mount_study']['geometry']),
                cases=rows,excluded_rotor_fraction=.15,
                included_in_common_comparison=False, actual_mount_capacity=None,
                actual_complete_cost_JPY=None,physical_gates='OPEN',
                hardware_motion_authorized=False,release_authority=False)
