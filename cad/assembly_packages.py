"""Generate candidate-linked provisional assembly CAD and evidence packages.

All 792 intake candidates remain in the comparison universe. Exactly one
research seed per architecture is chosen by its minimum moving-allocation
mass on the architecture-specific front, with deterministic ID tie breaking.
Unknown installed objectives or safety constraints never become intervals.
"""
import argparse
import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path
import sys

from assembly_geometry import build, write_cad, validate_mesh, _source_case, pose_assembly
from assembly_clearance import sweep, nominal_interfaces
from assembly_readiness import readiness
from assembly_narrow_phase import diagnose
from assembly_retention import assess_retention
from assembly_drive_improvements import assess_drives
from assembly_improved_geometry import generate as improved_geometry
from assembly_improved_comparison import compare as improved_comparison
from assembly_cable_routing import generate as cable_routing
from assembly_detail_evidence import detail_evidence
from assembly_refinement import issues, modeled_front
from assembly_next_studies import generate as next_studies
from assembly_followup_studies import generate as followup_studies
from assembly_mechanism_studies import generate as mechanism_studies
from assembly_clearance_studies import generate as clearance_studies
from assembly_joint_studies import generate as joint_studies
from assembly_assessment import assess
from integrated_design_intake import COUNTS, OBJECTIVES, VERSION
from transmission_evidence_ledger import read_json, ROOT
from tcp_compliance_reference import geometry as compliance_geometry, evaluate as compliance_evaluate, LOAD
from assembly_comparison import scenarios as compare_assumptions
sys.path.insert(0, str(ROOT / 'optimization'))
from evidence_contract import digest
from robust_pareto import rank as robust_rank


def select(intake):
    if intake['study_version'] != VERSION or intake['physical_gates'] != 'OPEN' or intake['hardware_motion_authorized'] is not False:
        raise ValueError('research intake required')
    by = {c['id']: c for c in intake['candidates']}
    if len(by) != len(intake['candidates']) or len(by) != sum(COUNTS.values()):
        raise ValueError('candidate population')
    seeds = []
    for a, n in COUNTS.items():
        group = [c for c in by.values() if c['architecture'] == a]
        if len(group) != n:
            raise ValueError('architecture population')
        profile = intake['profiles'][a]
        ids = profile['axis_extreme_ids']['moving_allocation_kg']
        if not ids or len(set(ids)) != len(ids) or not set(ids) <= set(profile['front_ids']):
            raise ValueError('missing mass-axis front')
        if not set(ids) <= set(by):
            raise ValueError('unknown representative')
        candidates = [by[cid] for cid in ids]
        if any(c['architecture'] != a or not c['architecture_front'] or not c['representative_for_integration'] for c in candidates):
            raise ValueError('invalid representative')
        mass = min(c['modeled_metrics']['moving_allocation_kg'] for c in group)
        if any(c['modeled_metrics']['moving_allocation_kg'] != mass for c in candidates):
            raise ValueError('mass extreme mismatch')
        seed = min(candidates, key=lambda c: c['id'])
        seeds.append((seed, sorted(ids)))
    return seeds


def compare_robust(intake, improvements=None):
    objectives = dict(OBJECTIVES, complete_cost_JPY='min',
                      complete_installed_mass_kg='min', assembled_stiffness_Nm_rad='max',
                      assembled_TCP_rms_m='min', actual_cycle_energy_J='min',
                      actual_thermal_margin_C='max')
    profile = dict(id='integrated-installed-uncertainty-v1', objectives=objectives,
                   evidence_level='unverified-research-intake')
    original = {c['id']: c['architecture'] for c in intake['candidates']}
    population = dict(original)
    if improvements is not None:
        for cid, row in improvements['ledger'].items():
            if row['feasibility'] != 'unknown' or any(v is not None for v in row['installed_intervals'].values()):
                raise ValueError('unverified improvement scope')
            if cid in original and original[cid] != row['architecture']:
                raise ValueError('improvement architecture mismatch')
            population[cid] = row['architecture']
    rows = [dict(id=cid, profile=profile['id'], evidence_level=profile['evidence_level'],
                 feasibility='unknown', intervals={k: None for k in objectives},
                 physical_issue_groups={str(i): 'OPEN' for i in range(1, 10)})
            for cid in sorted(population)]
    # Model point values are not uncertainty bounds. Actual installed
    # objectives and constraints have no guaranteed bounds in this contract.
    r = robust_rank(profile, rows)
    return dict(profile=profile, ranking=r, interval_evidence='NONE',
                original_candidate_count=len(original), candidate_count=len(population),
                added_candidate_ids=sorted(set(population)-set(original)),
                nominal_points_are_not_intervals=True,
                full_cost_front_ids=[], hardware_verified_front_ids=[])


def bind_sources(intake, front, harmonized, sources, motors):
    if intake['front_sha256'] != digest(front) or front['front_sha256'] != digest(harmonized):
        raise ValueError('front lineage')
    for key, field in (('integrated','integrated_sha256'),('belt','parent_sha256'),
                       ('direct','direct_sha256'),('catalogue','ro_sha256'),('spur','web_sha256')):
        if digest(sources[key]) != front[field]:
            raise ValueError('source lineage: '+key)
    if digest(sources['cable']) != harmonized['cable_sha256'] or digest(motors) != front['observation_sha256']:
        raise ValueError('cable or motor lineage')
    if 'shoulder' in sources:
        if digest(sources['shoulder']) != sources['integrated']['coupled_sha256']:
            raise ValueError('shoulder stock lineage')
    if 'procurement' in sources:
        procurement = sources['procurement']
        if digest(procurement) != intake['procurement_sha256'] or procurement['front_sha256'] != digest(harmonized):
            raise ValueError('procurement lineage')
        if 'shoulder' not in sources or procurement['coupled_sha256'] != digest(sources['shoulder']):
            raise ValueError('procurement stock lineage')
    return sources


def load_sources(intake, evidence_dir):
    load = lambda n: read_json(Path(evidence_dir)/n)
    shoulder = load('cad_coupled_support_lanes.json')
    harmonized = load('cad_harmonized_mechanical_front.json')
    return bind_sources(intake, load('cad_four_architecture_front.json'),
                        harmonized,
                        dict(integrated=load('cad_integrated_link_allocations.json'),
                             belt=load('cad_evidence_mass_tip.json'),
                             cable=load('cad_tendon_drive_concept.json'),
                             direct=load('cad_direct_drive_reference.json'),
                             catalogue=load('cad_motor_catalogue_reference.json'),
                             spur=load('cad_webbed_spur_reference.json'),
                             shoulder=shoulder, coupled=shoulder, harmonized=harmonized,
                             procurement=load('cad_integrated_procurement.json')),
                        read_json(ROOT/'bom/motor_catalogue_observations.json'))


def references(c, sources):
    if sources is None:
        return None
    a, k = c['architecture'], c['source_identity']
    kind = c['kind']
    name = 'catalogue' if kind=='catalogue-ro' else a
    src = _source_case(sources, name, k)
    parent = _source_case(sources, 'integrated', k[:2])
    # Same reviewed ideal compliance model as tcp_compliance_reference,
    # now applied as an explicit scenario to these candidate geometries.
    # It does not assert that any drive achieves the assumed stiffness.
    compliance = []
    for E in (70e9, 140e9):
        for mode in ('independent_tubes','ideal_axial_coupling'):
            for K in (1000.,5000.,10000.):
                val = compliance_evaluate(compliance_geometry(parent,mode),E,(K,K),'relative')
                compliance.append(dict(assumed_E_Pa=E,assumed_joint_K_Nm_rad=[K,K],
                    coupling=mode,force_N=LOAD,
                    max_sampled_displacement_mm=val['max_sampled_point_force_displacement_reference_mm'],
                    worst_sampled_relative_angle_deg=val['worst_sampled_relative_angle_deg']))
    if a=='belt':
        cycles = src['cycles']
        matched = [x for x in cycles if x['payload_kg']==x['setting_kg']]
        drive = dict(scope='existing sampled belt model; assumed losses and current',
            max_modeled_bus_source_W=max(x['bus_peak_source_W'] for x in cycles),
            max_modeled_bus_regen_W=max(x['bus_peak_regeneration_W'] for x in cycles),
            max_modeled_phase_current_A=[max(x['motor_peak_abs_phase_current_A'][i] for x in cycles) for i in (0,1)],
            max_modeled_mean_copper_loss_W=[max(x['mean_copper_loss_W'][i] for x in matched) for i in (0,1)],
            max_modeled_matched_bus_energy_J=max(x['bus_positive_energy_J'] for x in matched))
    elif a=='cable':
        g = src['geometry']
        drive = dict(scope='assumed cable EA and metal stress; not actual capacity',
            full_length_torsional_stiffness_Nm_rad=g['reference_torsional_stiffness_full_length_Nm_rad'],
            straight_span_torsional_stiffness_Nm_rad=g['reference_torsional_stiffness_straight_span_Nm_rad'],
            conditional_load=src['conditional_load'])
    elif a=='direct':
        drive = dict(scope='rigid output demand; no real torque-speed or thermal capability',
                     modeled_output_metrics=src['metrics'],
                     catalogue_scalar_reference=src.get('reference'),
                     required_elbow_peak_torque_density_Nm_kg=src.get('required_elbow_peak_torque_density_Nm_kg'),
                     required_elbow_stop_torque_density_Nm_kg=src.get('required_elbow_stop_torque_density_Nm_kg'))
    else:
        drive = dict(scope='nominal spur mesh, motor scalar and wheel-only stiffness references',
                     modeled_metrics=src['metrics'],mesh_reference=src['mesh_reference'],
                     wheel_only_stiffness_Nm_rad=src['wheel_stock']['ideal_axisymmetric_wheel_stiffness_Nm_rad'])
    return dict(source_case_digest=digest(src),source_integrated_case_digest=digest(parent),
                drive_reference=drive,common_assumed_compliance_scenarios=compliance,
                actual_electrical_and_thermal_capacity=None,actual_dynamic_TCP_error=None,
                actual_assembled_stiffness=None,
                limitations=['These are source-conditioned calculations and assumption scenarios, not guaranteed uncertainty bounds.',
                             'No cross-architecture ranking on unlike drive-specific references.',
                             'Common compliance scenarios use identical assumed relative joint stiffness and material modulus; not measured deflection or dynamic tracking.'])


def generate(intake, market, directory, source_data=None, procurement_observations=None):
    if market['schema'] != 'alba-market-context-v1' or any(p['task_comparable'] is not False for p in market['products']):
        raise ValueError('market reference scope')
    directory = Path(directory)
    packages = []
    if (source_data is None) != (procurement_observations is None):
        raise ValueError('source geometry and procurement evidence must be supplied together')
    if source_data is not None:
        if digest(source_data['coupled'])!=digest(source_data['shoulder']) or digest(procurement_observations)!=source_data['procurement']['price_sha256']:
            raise ValueError('procurement evidence lineage')
    for c, ties in select(intake):
        a = c['architecture']
        geometry = build(c, source_data)
        paths = write_cad(geometry, directory / a)
        mesh = validate_mesh(paths['obj'].read_text(encoding='utf-8'))
        assessment = assess(c, geometry)
        package=dict(candidate_id=c['id'], architecture=a, source_identity=c['source_identity'],
                             source_sha256=c['source_sha256'], selection='minimum moving-allocation mass on architecture front; lexical ID tie break',
                             tied_ids=ties, modeled_metrics=c['modeled_metrics'],
                             modeled_link_mass_com_inertia=c['modeled_link_mass_com_inertia'],
                             geometry=geometry, mesh_validation=mesh, assessment=assessment,
                             engineering_references=references(c,source_data),
                             cad_files={k: dict(path=f'{a}/{v.name}', sha256=hashlib.sha256(v.read_bytes()).hexdigest())
                                        for k, v in paths.items()})
        if source_data is not None:
            src=_source_case(source_data,a,c['source_identity'])
            package['mass_ledger']=src.get('updated_mass_ledger',src.get('mass_ledger'))
            package['manufacturing_readiness']=readiness(package,procurement_observations,source_data)
            package['sampled_clearance']=sweep(geometry)
            package['nominal_interfaces']=nominal_interfaces(geometry)
            package['narrow_phase']=diagnose(package)
            package['interference_resolution']=issues(package)
            package['independent_retention']=assess_retention(package)
            folded=pose_assembly(geometry,30.,-150.)
            folded_paths=write_cad(folded,directory/a/'folded')
            package['folded_mesh_validation']=validate_mesh(folded_paths['obj'].read_text(encoding='utf-8'))
            package['folded_cad_files']={k:dict(path=f'{a}/folded/{v.name}',sha256=hashlib.sha256(v.read_bytes()).hexdigest())
                                         for k,v in folded_paths.items()}
        packages.append(package)
    improvements=None if source_data is None else assess_drives(packages,source_data,
                    read_json(ROOT/'bom/motor_catalogue_observations.json'),
                    read_json(ROOT/'bom/cable_catalogue_leads.json'),directory,
                    read_json(ROOT/'bom/spur_support_catalogue.json'),
                    read_json(ROOT/'bom/drive_price_leads.json'))
    improved_cad=None if improvements is None else improved_geometry(packages,improvements,directory/'improved')
    improved_ledger=None if improvements is None else improved_comparison(packages,improvements)
    if improved_cad is not None:
        for v in improved_cad['variants']:
            row=improved_ledger['ledger'].get(v['candidate_id'])
            if row is None or row['source_digest']!=v['geometry']['variant_source_sha256']:
                raise ValueError('improved CAD candidate absent from comparison ledger')
    report=dict(study_version='alba-assembly-packages-v1', intake_sha256=digest(intake),
                market_sha256=digest(market),
                source_geometry_sha256=None if source_data is None else {k:digest(source_data[k]) for k in ('integrated','belt','cable','direct','catalogue','spur','shoulder')},
                procurement_observations_sha256=None if procurement_observations is None else digest(procurement_observations),
                task=intake['task'], candidate_count=intake['candidate_count'],
                packages=packages, robust_comparison=compare_robust(intake), market=market,
                drive_improvements=improvements,
                improved_cad=improved_cad, improved_comparison=improved_ledger,
                combined_installed_comparison=None if improved_ledger is None else compare_robust(intake, improved_ledger),
                assumption_comparison=None if source_data is None else compare_assumptions(intake,source_data['integrated'],packages),
                physical_gates='OPEN', hardware_motion_authorized=False,
                completed_manufacturing_CAD_count=0, complete_BOM_count=0, full_cost_front_ids=[],
                limitations=['Four research seeds, not design or manufacture approval.',
                             'CAD files are provisional 3D stock/envelopes at extended and folded poses; sampled envelope diagnostics are not continuous collision proof or assembled mass evidence.',
                             'No candidate is removed from future full-cost comparison.'])
    if improvements is not None:
        report['cable_routing']=cable_routing(packages,improvements,directory/'routing')
        report['detail_evidence']=detail_evidence(report,directory)
        report['combined_finite_mechanical_comparison']=modeled_front(intake,improved_ledger)
        report['next_design_studies']=next_studies(report,source_data,directory/'next_studies',intake)
        report['followup_studies']=followup_studies(report,source_data,directory/'followup_studies',intake)
        report['mechanism_studies']=mechanism_studies(report,source_data,directory/'mechanism_studies',intake)
        report['clearance_studies']=clearance_studies(report,source_data,directory/'clearance_studies',intake)
        report['joint_studies']=joint_studies(report,source_data,directory/'joint_studies',intake)
    report['cad_file_manifest']=[dict(path=p.relative_to(directory).as_posix(),
        bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
        for p in sorted(directory.rglob('*')) if p.is_file()]
    return report


def publish(intake, market, directory, report_path, sources, observations):
    """Stage a complete generation before replacing existing outputs.

    Two-path publication is not crash-atomic. The report manifest must match
    the CAD tree; a crash or mismatch requires full regeneration, not reuse.
    """
    directory=Path(directory); report_path=Path(report_path)
    if directory.is_symlink() or report_path.is_symlink():
        raise ValueError('symlink output destination')
    directory=directory.resolve(); report_path=report_path.resolve()
    if (report_path==directory or directory in report_path.parents
            or report_path in directory.parents or not directory.name
            or directory==ROOT or directory in ROOT.parents
            or report_path==ROOT or report_path in ROOT.parents):
        raise ValueError('separate CAD and report destinations required')
    # The standard result tree is generated output; other existing trees may
    # only be replaced if their inventory is bound to the previous report.
    prior=None
    if report_path.exists():
        if not report_path.is_file():
            raise ValueError('invalid report destination')
        prior=read_json(report_path)
        if (not isinstance(prior,dict) or prior.get('study_version')!='alba-assembly-packages-v1'
                or 'packages' not in prior or 'cad_file_manifest' not in prior):
            raise ValueError('unrecognized or legacy report; choose fresh destinations')
    if directory.exists():
        if not directory.is_dir() or directory.is_symlink():
            raise ValueError('invalid CAD destination')
        if any(directory.iterdir()):
            if prior is None:
                raise ValueError('existing CAD tree has no bound report')
            manifest=prior.get('cad_file_manifest')
            if manifest is not None:
                if any(p.is_symlink() for p in directory.rglob('*')):
                    raise ValueError('symlink in existing CAD tree')
                existing={p.relative_to(directory).as_posix():p for p in directory.rglob('*') if p.is_file()}
                if (len(manifest)!=len(existing) or {r['path'] for r in manifest}!=set(existing)
                        or any(existing[r['path']].stat().st_size!=r['bytes']
                               or hashlib.sha256(existing[r['path']].read_bytes()).hexdigest()!=r['sha256']
                               for r in manifest)):
                    raise ValueError('CAD inventory mismatch; choose a fresh output directory')
            else:
                # Legacy reports have no complete manifest. Do not silently
                # delete an arbitrary tree, including a stale/partial tree.
                raise ValueError('legacy CAD tree has no manifest; choose a fresh output directory')
        elif prior is not None:
            raise ValueError('prior report has no matching CAD inventory')
    elif prior is not None:
        raise ValueError('prior report has no matching CAD directory')
    directory.parent.mkdir(parents=True,exist_ok=True)
    report_path.parent.mkdir(parents=True,exist_ok=True)
    tmp=Path(tempfile.mkdtemp(prefix='.alba-cad-stage-',dir=directory.parent))
    stage=tmp/'cad'; backup=tmp/'previous'; committed=False
    try:
        result=generate(intake,market,stage,sources,observations)
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',newline='\n',
                prefix='.alba-report-',dir=report_path.parent,delete=False) as f:
            staged_report=Path(f.name)
            try: f.write(json.dumps(result,separators=(',', ':'),allow_nan=False)+'\n')
            except BaseException:
                f.close(); staged_report.unlink(missing_ok=True); raise
        try:
            if directory.exists(): os.replace(directory,backup)
            try:
                os.replace(stage,directory)
                try: os.replace(staged_report,report_path)
                except BaseException:
                    os.replace(directory,stage); raise
                committed=True
            except BaseException:
                if backup.exists(): os.replace(backup,directory)
                raise
        finally:
            staged_report.unlink(missing_ok=True)
    finally:
        # If rollback itself fails, preserve the backup rather than deleting
        # the only previous complete CAD tree.
        if committed or not backup.exists():
            shutil.rmtree(tmp)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence-dir', type=Path, default=ROOT/'results')
    p.add_argument('--report', type=Path, required=True)
    p.add_argument('--cad-dir', type=Path, required=True)
    a = p.parse_args()
    load = lambda n: read_json(a.evidence_dir/n)
    intake = load('cad_integrated_design_intake.json')
    sources = load_sources(intake,a.evidence_dir)
    publish(intake,read_json(ROOT/'cad/assembly_market_observations.json'),
            a.cad_dir,a.report,sources,read_json(ROOT/'bom/integrated_procurement_observations.json'))
