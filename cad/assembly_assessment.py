"""Candidate-linked research BOM and ideal static load assessment.

Geometry is an envelope, not a manufacturing BOM. Purchase observations remain
separate from component rows because a blank or bearing can span several rows.
"""
import copy
import math

from integrated_design_intake import TASK, DRIVES, gate_rows

VERSION = 'alba-assembly-assessment-v1'
G = 9.81
FUNCTIONS = {
    'fasteners': 'Joint fasteners, dowels, retainers, fits and locking hardware',
    'bonding': 'CFRP bonding materials, surface preparation and process consumables',
    'fore_webs': 'Forearm shear webs and laminate process',
    'encoders': 'Joint/motor encoders and independent sensing',
    'power_control': 'Power supply, motor drives, control electronics and regeneration',
    'harness_termination': 'Connectors, strain relief, flex protection and grounding',
    'balancer_routing': 'Finite radius guides, anchors, lock and adjustment hardware',
    'base_holding': 'Base holding brake and independent load-side retention interfaces',
    'guard_attachments': 'Guard attachments and interlocks',
    'tooling': 'Machining, tooling, fixtures and assembly operations',
    'inspection': 'Inspection, test, yield and rework',
    'shipping': 'Packaging, shipping and handling',
}
DRIVE_FUNCTIONS = {
    'belt': {'belt_tensioner': 'Installed belt tension adjustment, alignment and retention'},
    'cable': {'cable_terminations': 'Cable end fittings, anchors, adjustment and guides'},
    'direct': {'motor_thermal': 'Motor cooling, thermal interfaces, wiring and mount hardware'},
    'spur': {'gear_support': 'Pinion bearings, axial retention, housing and lubrication'},
}
TESTS = {
    'primary_capacity': 'Manufacturer sizing at actual rpm, torque, duty and service factor or reviewed equivalent',
    'remote_capacity': 'Drive capacity, installed loading, fatigue and proof test or reviewed equivalent',
    'bond': 'Production-process and conditioned bond coupons',
    'motor': 'Rotor/stator concentricity, radial proof load, bearing temperatures and thermal saturation',
    'stiffness': 'Assembled K_theta >= 5 kNm/rad and first torsional mode > 120 Hz',
    'harness': 'Full-stroke 1,000,000-cycle flex test without damage, data errors or insulation failure',
    'commutation': 'Safe startup and encoder mismatch fault injection',
    'carriage': 'Power-loss clamp engagement and bounded carriage travel',
    'collision': 'Candidate-specific swept CAD and tolerance verification including cables and guards',
    'zfl': 'Finite-radius routing, terminations and cable-contact CAD/bench verification',
    'joint_safety': 'Power-off braking and independent load retention after drive disconnection',
    'tcp': 'Loaded tracking error and settling-time measurements',
    'electrical': 'Torque-speed, peak bus power, regeneration, voltage/current derating measurements',
    'thermal': 'HD 20 cpm and Medium 10 cpm quasi-steady thermal duty without derating',
}
SHOULDER_IDS = ('J1_lower_bearing', 'J1_nested_bearing', 'J2_lower_bearing', 'J2_upper_bearing')


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _finite(x):
    return type(x) in (int, float) and math.isfinite(x)


def _static(candidate):
    u, f = candidate['modeled_link_mass_com_inertia']
    for row in (u, f):
        _require(len(row) == 3 and all(_finite(v) for v in row)
                 and row[0] > 0 and row[2] >= 0, 'invalid modeled mass properties')
    m1, c1, i1 = u
    m2, c2, i2 = f
    _require(math.isclose(m1+m2, candidate['modeled_metrics']['moving_allocation_kg'],
                          rel_tol=1e-10, abs_tol=1e-12), 'moving allocation mismatch')
    L1, L2 = TASK['vertical_planar_2R_link_lengths_m']
    tool = TASK['tool_mass_kg']
    rows = []
    for task in TASK['tasks']:
        p = task['payload_kg']
        mt = p + tool
        S = m1*c1 + (m2+mt)*L1
        D = m2*c2 + mt*L2
        A = i1 + m1*c1*c1 + (m2+mt)*L1*L1
        B = i2 + m2*c2*c2 + mt*L2*L2
        H = L1*D
        g1, g2 = G*S, G*D
        _require(all(_finite(v) for v in (A,B,H,g1,g2,g1+g2,G*(m1+m2+mt))),
                 'nonfinite static result')
        rows.append(dict(payload_kg=p, tool_mass_kg=tool,
                         absolute_axis_torque_Nm=[g1, g2],
                         relative_axis_torque_Nm=[g1+g2, g2],
                         relative_shoulder_torque_Nm=g1+g2,
                         base_vertical_reaction_N=G*(m1+m2+mt),
                         distal_vertical_reaction_N=G*(m2+mt),
                         absolute_axis_inertia_coefficients_kgm2=dict(A=A, B=B, H=H),
                         absolute_axis_inertia_matrix_at_extended_pose_kgm2=[[A,H],[H,B]],
                         full_gravity_compensation_credit_Nm=0.,
                         actual_load_capacity_Nm=None, safety_pass=None))
    return dict(pose_absolute_deg=[0.,0.], link_lengths_m=[L1,L2], gravity_m_s2=G,
                assumptions=['Both links horizontal, static planar rigid bodies.',
                             'Source modeled mass, local axial COM and COM inertia; no mass inferred from CAD.',
                             'Payload and tool are point masses at TCP; gravity acts downward.',
                             'Holding torque balances gravity; zero acceleration, friction and balancer credit.',
                             'Absolute generalized torques transform by virtual work to relative shoulder=sum and elbow=second.',
                             'Inertia coefficients are ideal rigid-body quantities; inertia contributes no static torque.',
                             'Reactions exclude base self weight, local drive preload, offset moments and unmodeled mass.',
                             'No installed motor torque, brake sizing, stress or safety conclusion.'],
                cases=rows)


def _bom(candidate, geometry):
    components = {}
    for c in geometry['components']:
        cid = c['id']
        _require(isinstance(cid,str) and cid and cid not in components, 'duplicate/invalid geometry component')
        _require(c['geometry_status'] and c['source'] and c['missing_geometry'], 'missing component provenance')
        components[cid] = dict(id=cid, role=c['role'], source=c['source'],
                               geometry_status=c['geometry_status'], missing_geometry=c['missing_geometry'],
                               geometry_component_count=1, procurement_quantity=None,
                               actual_installed_cost_JPY=None, purchase_line_refs=[])
    funcs = {**FUNCTIONS, **DRIVE_FUNCTIONS[candidate['architecture']]}
    functional = {f'functional:{key}': dict(id=f'functional:{key}', role=description,
                  geometry_status='NOT_MODELED_FUNCTION', procurement_quantity=None,
                  actual_installed_cost_JPY=None, purchase_line_refs=[])
                  for key, description in funcs.items()}
    # A shoulder bearing allocation can exist without a corresponding geometry primitive.
    for key in SHOULDER_IDS:
        if key not in components:
            functional[key] = dict(id=key, role='shoulder bearing', geometry_status='NOT_MODELED_FUNCTION',
                                   procurement_quantity=None, actual_installed_cost_JPY=None, purchase_line_refs=[])
    _require(not set(components) & set(functional), 'functional/geometry ID collision')
    rows = {**components, **functional}
    cost = candidate['cost']
    status = cost['status']
    _require(status in ('PARTIAL_LISTINGS_ONLY','UNMAPPED'), 'unknown cost status')
    lines = copy.deepcopy(cost['purchase_lines'])
    subtotal = cost['listed_partial_purchase_JPY']
    mapping = {}
    if status == 'UNMAPPED':
        _require(lines is None and subtotal is None, 'unmapped price has values')
    else:
        _require(isinstance(lines,list) and len(lines)==5, 'partial purchase lines missing')
        seen, represented = set(), set()
        for line in lines:
            sku = line['sku']
            _require(sku not in seen, 'duplicate purchase SKU')
            seen.add(sku)
            qty, pack, price = (line[k] for k in ('quantity_required','package_qty','package_price_JPY'))
            _require(all(type(x) is int and x>0 for x in (qty,pack,price)), 'invalid purchase arithmetic')
            packages = (qty+pack-1)//pack
            _require(line['packages']==packages and line['purchase_reference_JPY']==packages*price
                     and line['actual_installed_cost_JPY'] is None
                     and line['actual_procurement_verified'] is False, 'invalid partial purchase line')
            source_ids = {tuple(x) if isinstance(x,list) else x for x in line['represented_ids']}
            _require(len(source_ids)==len(line['represented_ids']) and not source_ids & represented,
                     'overlapping purchase source identities')
            represented |= source_ids
            # Trace observations to envelopes; this is not verified installed fit.
            role = line['role']
            if role == 'elbow bearing':
                _require(sku in ('RE2008UUC0','RE2508UUC0') and qty==1 and source_ids==
                         {('upper','ring_catalogue_upper'),('fore','ring_catalogue_fore')}, 'elbow source mismatch')
                targets = ['elbow_bearing']
            elif role == 'upper tube blank':
                _require(sku=='CPFT2018RC' and qty==1 and source_ids=={('upper','two trimmed tubes')},
                         'upper tube source mismatch')
                targets = ['upper_tube_left','upper_tube_right']
            elif role == 'fore tube blank':
                _require(sku=='CPFT1816RC' and qty==1 and source_ids=={('fore','two trimmed tubes')},
                         'fore tube source mismatch')
                targets = ['fore_tube_left','fore_tube_right']
            elif role == 'shoulder bearings':
                expected = {'61903-2RS1':set(SHOULDER_IDS[:2]),'61908-2RS1':set(SHOULDER_IDS[2:])}
                _require(qty==2 and sku in expected and source_ids==expected[sku], 'shoulder source mismatch')
                targets = sorted(source_ids)
                _require(set(targets) <= set(SHOULDER_IDS), 'unknown shoulder bearing allocation')
            else:
                raise ValueError('unknown purchase role')
            _require(all(t in rows for t in targets), 'purchase reference geometry missing')
            _require(all(not rows[t]['purchase_line_refs'] for t in targets), 'overlapping purchase geometry references')
            for t in targets:
                rows[t]['purchase_line_refs'].append(sku)
            mapping[sku] = targets
        _require(sum(x['purchase_reference_JPY'] for x in lines)==subtotal, 'partial subtotal mismatch')
    lots = {str(n): dict(lot_robots=n, complete_cost_JPY=None, complete_unit_cost_JPY=None,
                        purchase_quote_JPY=None, partial_listing_reference_JPY=subtotal if n==1 else None,
                        material_machining_JPY=None, assembly_JPY=None, inspection_JPY=None,
                        tooling_JPY=None, shipping_JPY=None, maintenance_JPY=None)
            for n in (1,10,100)}
    return dict(component_rows=list(components.values()), functional_rows=list(functional.values()),
                partial_purchase_lines=lines, purchase_line_component_refs=mapping,
                listed_partial_purchase_JPY=subtotal, listing_basis=copy.deepcopy(cost['listing_basis']),
                observed_date=cost['observed_date'], cost_status=status,
                source_unpriced_moving_rows=copy.deepcopy(cost['remaining_unpriced_moving_rows']),
                source_other_unpriced_functions=copy.deepcopy(cost['other_unpriced_functions']),
                lot_costs=lots, actual_complete_BOM=None,
                limitations=['Geometry rows enumerate envelopes, not verified part counts or purchase quantities.',
                             'Purchase lines are counted once, separately; component refs are non-monetary.',
                             'No extrapolation of listing reference to larger lots or installed cost.'])


def assess(candidate, geometry):
    """Return serializable research assessment for exactly one intake/geometry pair."""
    a = candidate['architecture']
    _require(a in DRIVES and candidate['id']==geometry['candidate_id']
             and a==geometry['architecture'] and list(candidate['source_identity'])==geometry['source_identity']
             and candidate['modeled_link_mass_com_inertia']==geometry['modeled_link_mass_com_inertia'],
             'candidate/geometry identity mismatch')
    _require(geometry['physical_gates']=='OPEN' and geometry['hardware_motion_authorized'] is False
             and candidate['hardware_motion_authorized'] is False, 'research-only assessment')
    _require(geometry['pose']['q1_deg']==geometry['pose']['q2_deg']==0., 'extended pose required')
    gates = gate_rows(a)
    _require(candidate['release_gates']==gates, 'unexpected release gate state')
    actual = copy.deepcopy(candidate['actual_metrics'])
    _require(all(v is None for v in actual.values()), 'unexpected installed metric')
    actual.update(actual_electrical_torque_speed_map=None, actual_bus_power_W=None,
                  actual_cycle_time_s=None, actual_maintenance_hours=None)
    tests = [dict(g, required_test=TESTS[g['id']], candidate_id=candidate['id']) for g in gates]
    return dict(version=VERSION, candidate_id=candidate['id'], architecture=a,
                source_identity=copy.deepcopy(candidate['source_identity']),
                source_sha256=candidate['source_sha256'],
                source_report=candidate['source_report'],
                modeled_link_mass_com_inertia=copy.deepcopy(candidate['modeled_link_mass_com_inertia']),
                modeled_metrics=copy.deepcopy(candidate['modeled_metrics']),
                bom=_bom(candidate,geometry), static_loads=_static(candidate),
                load_path=dict(gravity=['payload/tool interface','forearm structure and bonded joints',
                                       'elbow output adapter and bearing/race interfaces',
                                       'upper arm structure and bonded joints','shoulder bearings and shaft',
                                       'support/frame/base attachment'],
                               actuation=DRIVES[a]['interface'],
                               unresolved=list(DRIVES[a]['required'])+
                               ['bearing preload and fits','fastener and bond load distribution',
                                'base anchorage and out-of-plane eccentricity']),
                failure_modes=list(DRIVES[a]['faults'])+
                ['bond failure or structural fracture','bearing/fastener failure',
                 'balancer clamp or spring failure','encoder/harness failure',
                 'power loss, brake failure or unintended motion'],
                physical_tests=tests, actual_metrics=actual, physical_gates='OPEN',
                hardware_motion_authorized=False, actual_complete_CAD=None,
                actual_complete_cost_JPY=None, actual_collision_free=None,
                release_authority=False)
