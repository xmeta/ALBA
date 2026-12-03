"""Join reviewed research candidates to price evidence and design obligations.

Only a research intake report. No complete-system comparison or release authority.
Run after four_architecture_front and integrated_procurement have been regenerated.
"""
import argparse
import hashlib
import json
import math
import re
import sys
import tomllib
from pathlib import Path

from envelope import ROOT
sys.path.insert(0, str(ROOT / 'optimization'))
from evidence_contract import digest
from pareto import ISSUE_GROUPS, rank
from integrated_pareto import id_for, UNKNOWN
from harmonized_mechanical_front import OBJECTIVES
from transmission_evidence_ledger import read_json

VERSION = 'alba-integrated-design-intake-v1'
COUNTS = {'belt': 72, 'cable': 96, 'direct': 192, 'spur': 432}
KINDS = {'belt': 'belt', 'cable': 'cable', 'direct': 'direct',
         'catalogue-ro': 'direct', 'webbed-spur': 'spur'}
SOURCE_REPORTS = {
    'belt': 'cad_harmonized_mechanical_front.json',
    'cable': 'cad_harmonized_mechanical_front.json',
    'direct': 'cad_harmonized_mechanical_front.json',
    'catalogue-ro': 'cad_motor_catalogue_reference.json',
    'webbed-spur': 'cad_webbed_spur_reference.json',
}
# Keep the original register intact. Alternative drives need an independently
# reviewed equivalent requirement; an unused belt is not an automatic PASS.
GATES = (
    ('primary_capacity', 2, 'Primary 5MGT tooth/root capacity'),
    ('remote_capacity', 2, 'J2 remote 5MGT capacity and installed tension'),
    ('bond', 6, 'CFRP-7075 bonded joint'),
    ('motor', 5, 'Motor cartridge'),
    ('stiffness', 7, 'Flexible transmission'),
    ('harness', 8, 'Cable harness'),
    ('commutation', 5, 'Commutation startup'),
    ('carriage', 3, 'Balancer carriage'),
    ('collision', 1, '3D collision analysis'),
    ('zfl', 3, 'ZFL mechanical routing'),
    ('joint_safety', 4, 'Joint safety'),
    ('tcp', 7, 'Dynamic TCP precision'),
    ('electrical', 5, 'Electrical torque-speed map and regeneration'),
    ('thermal', 9, 'Cyclic thermal duty'),
)
COMMON_OBLIGATIONS = (
    'whole-system CAD, tolerance and swept clearance',
    'complete mass ownership, COM and inertia including base and drives',
    'material, joints, fasteners and complete structural load path',
    'balancer routing, carriage lock and mismatch/fault load envelope',
    'encoders, harness, power supply, regeneration and guards',
    'assembly, manufacturing drawings, inspection and maintenance',
    'loaded TCP accuracy, torsional modes, continuous duty and thermal limits',
    'independent load retention, safe stop and validated command guard',
)
DRIVES = {
    'belt': {
        'interface': 'base motor, primary and remote belt/pulley, elbow output',
        'required': ['actual belt/pulley sizing, installed tension and bearing reactions',
                     'finite flange geometry, alignment, fatigue and replaceability'],
        'faults': ['remote belt break or tooth jump', 'loss of tension or anchor',
                   'load-side retention after disconnection'],
        'remote_gate_evidence': 'manufacturer capacity, sonic tension, fatigue and proof',
    },
    'cable': {
        'interface': 'opposed winding cables, drum, guides, anchors, elbow output',
        'required': ['actual cable SKU, terminations and drum geometry',
                     'pretension, bend radius, fatigue, hysteresis and adjustment'],
        'faults': ['strand or termination rupture', 'slack or drum disengagement',
                   'load-side retention after disconnection'],
        'remote_gate_evidence': 'reviewed cable equivalent: tensile/fatigue/anchor and tension evidence',
    },
    'direct': {
        'interface': 'elbow rotor/stator, reaction mount, output bearing and brake',
        'required': ['actual motor kit drawing, air gap, mounting and thermal path',
                     'torque-speed/current map, encoder and output holding brake'],
        'faults': ['uncontrolled torque or sensor mismatch', 'power loss',
                   'rotor/stator or output mount failure'],
        'remote_gate_evidence': 'reviewed direct-drive equivalent: motor/output joint integrity and capacity',
    },
    'spur': {
        'interface': 'moving motor/pinion, gear wheel, support and elbow output',
        'required': ['gear tooth, material, support bearings, fits and axial retention',
                     'mesh strength, lubrication, backlash, housing and fatigue'],
        'faults': ['tooth or pinion failure', 'support or output connection failure',
                   'load-side retention after disconnection'],
        'remote_gate_evidence': 'reviewed gear equivalent: mesh/support/output capacity and fatigue',
    },
}
# These are work packages rather than fabricated BOM line items. Actual
# quantities/costs are not inferred from a shared nominal architecture.
COST_GROUPS = ('unpriced purchased components', 'raw material and machining',
               'tooling and fixtures', 'assembly', 'inspection and yield',
               'shipping and handling', 'maintenance')
TASK = dict(profile='four_architecture_modeled_mechanics',
            vertical_planar_2R_link_lengths_m=[.24, .20], tool_mass_kg=.15,
            tasks=[dict(payload_kg=3., move_s=.5, dwell_s=1., cycles_per_min=20),
                   dict(payload_kg=5., move_s=.65, dwell_s=2.35, cycles_per_min=10)],
            move_deg=60, motion_patterns=['corotation', 'counterrotation',
                                          'shoulder_only', 'forearm_only'],
            matched_drag_Nm=[0., .25, 1.], matched_cycle_count=24,
            stop_box_count=192, transmission_loss_included=False,
            evidence_scope='ideal moving-body reference, not installed performance')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def indexed(rows, n):
    require(isinstance(rows, list) and len(rows) == n, 'population size')
    out = {}
    for row in rows:
        cid = row['id']
        require(isinstance(cid, str) and cid and cid not in out, 'duplicate or missing ID')
        out[cid] = row
    return out


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def open_report(r):
    require(r['physical_gates'] == 'OPEN' and r['hardware_motion_authorized'] is False
            and r['actual_qualified_ids'] == [], 'research-only source required')


def gate_rows(architecture):
    return [dict(id=gid, issue=issue, original_requirement=name, status='OPEN',
                 evidence=None,
                 additional_requirement=DRIVES[architecture]['remote_gate_evidence']
                 if gid == 'remote_capacity' else
                 ('retain original or independently review equivalent capacity requirement'
                  if gid == 'primary_capacity' and architecture != 'belt' else None))
            for gid, issue, name in GATES]


def price_record(row, price):
    if row is None:
        return dict(status='UNMAPPED', listing_basis=None, observed_date=None,
                    purchase_lines=None, listed_partial_purchase_JPY=None,
                    remaining_unpriced_moving_rows=None, other_unpriced_functions=None)
    require(row['actual_qualified'] is False and row['actual_complete_cost_JPY'] is None
            and row['actual_complete_BOM'] is None
            and row['all_listed_items_available_verified'] is False, 'unqualified partial prices only')
    lines = row['purchase_lines']
    require(len(lines) == row['priced_purchase_line_count'] == 5
            and len({x['sku'] for x in lines}) == 5, 'partial price coverage')
    specs = {
        '61903-2RS1': ('shoulder bearings', 2, ['J1_lower_bearing', 'J1_nested_bearing'], None),
        '61908-2RS1': ('shoulder bearings', 2, ['J2_lower_bearing', 'J2_upper_bearing'], None),
        'CPFT2018RC': ('upper tube blank', 1, [['upper', 'two trimmed tubes']],
                       134. if row['source_identity'][1] == 'section' else 136.),
        'CPFT1816RC': ('fore tube blank', 1, [['fore', 'two trimmed tubes']], 140.),
    }
    rings = {x['sku'] for x in lines} & {'RE2008UUC0', 'RE2508UUC0'}
    require(len(rings) == 1, 'elbow ring SKU')
    specs[next(iter(rings))] = ('elbow bearing', 1,
        [['upper', 'ring_catalogue_upper'], ['fore', 'ring_catalogue_fore']], None)
    require(set(specs) == {x['sku'] for x in lines}, 'purchase SKU set')
    obs = {x['id']: x for x in price['observations']}
    for line in lines:
        role, expected_qty, ids, cut = specs[line['sku']]
        require(line['role'] == role and line['quantity_required'] == expected_qty
                and sorted(line['represented_ids']) == sorted(ids)
                and line['cut_length_mm'] == cut, 'purchase role or geometry mismatch')
        o = obs[line['observation_id']]
        qty, pack = line['quantity_required'], line['package_qty']
        require(type(qty) is int and qty > 0 and type(pack) is int and pack > 0
                and type(o['price_JPY']) is int and o['price_JPY'] > 0
                and line['sku'] == o['sku'] and pack == o['package_qty']
                and line['package_price_JPY'] == o['price_JPY']
                and line['packages'] == (qty + pack - 1) // pack
                and line['purchase_reference_JPY'] == line['packages'] * o['price_JPY']
                and line['availability'] == o['status']
                and line['actual_procurement_verified'] is False
                and line['actual_installed_cost_JPY'] is None, 'purchase observation mismatch')
    require(sum(x['purchase_reference_JPY'] for x in lines)
            == row['listed_partial_purchase_JPY'], 'partial subtotal mismatch')
    unknown = row['unpriced_moving_rows']
    require(len({(x['owner'], x['name']) for x in unknown}) == len(unknown)
            and all(x['actual_price_JPY'] is None and number(x['allocated_mass_kg'])
                    and x['allocated_mass_kg'] >= 0 for x in unknown), 'unpriced rows')
    return dict(status='PARTIAL_LISTINGS_ONLY', listing_basis=price['basis'],
                observed_date=price['observed_date'], purchase_lines=lines,
                listed_partial_purchase_JPY=row['listed_partial_purchase_JPY'],
                remaining_unpriced_moving_rows=row['unpriced_moving_rows'],
                other_unpriced_functions=row['other_unpriced_functions'])


def report(front, price, nominal_bytes):
    nominal = tomllib.loads(nominal_bytes.decode('utf-8'))
    arm, duty = nominal['arm'], nominal['duty']
    require([arm['L1'], arm['L2']] == TASK['vertical_planar_2R_link_lengths_m']
            and arm['tool_mass'] == TASK['tool_mass_kg'], 'nominal arm task mismatch')
    for prefix, task in zip(('hd', 'medium'), TASK['tasks']):
        require([duty[prefix+'_'+k] for k in ('payload', 'move_time', 'dwell_time', 'cycles_per_min', 'move_deg')]
                == [task[k] for k in ('payload_kg', 'move_s', 'dwell_s', 'cycles_per_min')]
                + [TASK['move_deg']], 'nominal duty mismatch')
    require(front['study_version'] == 'alba-four-architecture-front-v1'
            and price['study_version'] == 'alba-integrated-procurement-v1'
            and front['front_sha256'] == price['front_sha256'], 'source lineage')
    open_report(front)
    open_report(price)
    require(front['complete_system_front_ids'] == front['hardware_verified_front_ids']
            == price['full_cost_front_ids'] == [], 'unexpected complete front')
    require(price['basis'] == dict(region='JP', currency='JPY', tax='included',
                                  shipping='excluded_unknown', lot_robots=1,
                                  price_kind='public_listing_reference_not_quote'),
            'incompatible price basis')
    require(len(price['observations']) == len({x['id'] for x in price['observations']}) == 6,
            'price observation IDs')
    by = indexed(front['candidates'], 792)
    pp = indexed(price['cases'], 312)
    require(front['candidate_count'] == 792 and price['candidate_count'] == 312,
            'declared population')
    legacy = {cid for cid, c in by.items() if c['kind'] in ('belt', 'cable', 'direct')}
    require(set(pp) == legacy, 'partial price population mismatch')
    require({a: sum(c['architecture'] == a for c in by.values()) for a in COUNTS}
            == COUNTS, 'architecture population')
    require({k: sum(c['kind'] == k for c in by.values()) for k in KINDS}
            == {'belt': 72, 'cable': 96, 'direct': 144, 'catalogue-ro': 48,
                'webbed-spur': 432}, 'source kind population')

    # Recompute exact research fronts, retain all ties at every axis extreme.
    profiles = {}
    for a in ['all', *COUNTS]:
        pid = TASK['profile'] if a == 'all' else a + '_modeled_mechanics'
        group = [c for c in by.values() if a == 'all' or c['architecture'] == a]
        profile = dict(id=pid, objectives=OBJECTIVES, screens=[])
        rows = [dict(c, profile=pid, screens={}) for c in group]
        result = rank(profile, rows)
        src = [p for p in front['profiles'] if p['profile']['id'] == pid]
        require(len(src) == 1 and src[0]['profile']['objectives'] == OBJECTIVES
                and src[0]['candidate_ids'] == sorted(c['id'] for c in rows)
                and src[0]['ranking'] == result, 'research front mismatch')
        ids = result['conditional_front_ids']
        require(ids and not result['excluded'], 'incomplete research metrics')
        minima = {k: min(by[i]['metrics'][k] for i in ids) for k in OBJECTIVES}
        extrema = {k: [cid for cid in ids if by[cid]['metrics'][k] == minima[k]]
                   for k in OBJECTIVES}
        profiles[a] = dict(candidate_count=len(group), front_ids=ids,
                           axis_extreme_ids=extrema,
                           representative_ids=sorted({i for v in extrema.values() for i in v}))

    packages = []
    for cid, c in sorted(by.items()):
        a, kind = c['architecture'], c['kind']
        require(KINDS.get(kind) == a and c['upstream_candidate_id'] == cid
                and cid == id_for(kind, *c['source_identity']), 'candidate identity mismatch')
        source_key = {'catalogue-ro': 'ro_sha256', 'webbed-spur': 'web_sha256'}.get(kind, 'front_sha256')
        require(isinstance(c['source_sha256'], str) and re.fullmatch('[0-9a-f]{64}', c['source_sha256'])
                and c['source_sha256'] == front[source_key], 'candidate source digest mismatch')
        require(c['actual_qualified'] is False and c['physical_issue_groups'] ==
                {i: 'OPEN' for i in ISSUE_GROUPS}, 'unexpected physical status')
        require(all(c['metrics'][k] is None for k in UNKNOWN), 'unexpected installed values')
        metrics = {k: c['metrics'][k] for k in OBJECTIVES}
        require(all(number(v) and v >= 0 for v in metrics.values()), 'invalid reference metric')
        u, f = c['upper_mass_com_I'], c['fore_mass_com_I']
        require(all(len(x) == 3 and all(number(v) for v in x) and x[0] > 0
                    and x[2] >= 0 for x in (u, f))
                and math.isclose(u[0] + f[0], metrics['moving_allocation_kg'],
                                 rel_tol=1e-10, abs_tol=1e-12), 'mass property mismatch')
        detail = c['comparison_detail']
        require(detail['matched_cycle_count'] == 24 and detail['stop_count'] == 192,
                'comparison coverage')
        p = pp.get(cid)
        if p is not None:
            require(p['kind'] == kind and p['source_identity'] == c['source_identity']
                    and math.isclose(p['moving_allocation_kg'], metrics['moving_allocation_kg'],
                                     rel_tol=1e-10, abs_tol=1e-12), 'price candidate mismatch')
        packages.append(dict(id=cid, architecture=a, kind=kind,
                             source_identity=c['source_identity'],
                             source_report=SOURCE_REPORTS[kind],
                             source_sha256=c['source_sha256'],
                             modeled_link_mass_com_inertia=[u, f],
                             modeled_metrics=metrics, actual_metrics={k: None for k in UNKNOWN},
                             actual_cycle_time_s=None, actual_maintenance_hours=None,
                             full_CAD=None, full_BOM=None, cost=price_record(p, price),
                             complete_cost_JPY=None, complete_cost_interval_JPY=None,
                             unquoted_cost_groups={k: None for k in COST_GROUPS},
                             common_front=cid in profiles['all']['front_ids'],
                             architecture_front=cid in profiles[a]['front_ids'],
                             representative_for_integration=cid in profiles[a]['representative_ids'],
                             release_gates=gate_rows(a), hardware_motion_authorized=False))
    return dict(study_version=VERSION, front_sha256=digest(front),
                procurement_sha256=digest(price), price_observations=price['observations'],
                nominal_config_sha256=hashlib.sha256(nominal_bytes).hexdigest(),
                task=TASK, architecture_design_requirements=DRIVES,
                common_design_requirements=list(COMMON_OBLIGATIONS),
                candidate_count=len(packages), partial_price_count=len(pp),
                unmapped_price_count=len(by)-len(pp), profiles=profiles, candidates=packages,
                complete_system_front_ids=[], full_cost_front_ids=[], hardware_verified_front_ids=[],
                physical_gates='OPEN', hardware_motion_authorized=False,
                mass_reference_is_exclusion=False,
                limitations=['Representative IDs are research integration seeds, not selected products.',
                             'Per-architecture extremes do not establish cross-architecture superiority.',
                             'All 792 candidates retained; no ranking on partial or missing prices.',
                             'All 14 original gates remain OPEN; architecture alternatives need approved equivalence.',
                             'Actual integrated CAD, installed mass, performance, cost and safety remain unproven.'])


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence-dir', type=Path, default=ROOT / 'results')
    p.add_argument('--report', type=Path, required=True)
    a = p.parse_args()
    load = lambda n: read_json(a.evidence_dir / n)
    r = report(load('cad_four_architecture_front.json'), load('cad_integrated_procurement.json'),
               (ROOT/'config/nominal.toml').read_bytes())
    a.report.write_text(json.dumps(r, separators=(',', ':'), allow_nan=False) + '\n')
