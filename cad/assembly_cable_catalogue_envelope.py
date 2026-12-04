"""Catalogue endpoint envelope overlay; no installed termination qualification."""
import copy
import math
from collections import Counter
from pathlib import Path

from assembly_next_studies import shifted_cable
from assembly_geometry import pose_assembly
from assembly_cable_routing import centerlines, _points, EPS
from assembly_terminal_mechanism import _inside, combined_cad
from assembly_clearance import bounds
from assembly_narrow_phase import primitive_pair, SEPARATED, POSITIVE, UNKNOWN
from evidence_contract import digest

SOURCE = {
    'url': 'https://www.steelropes24.com/wire-rope-screw-terminal-stainless-steel-black-swaged-terminal',
    'corroborating_same_supplier_url': 'https://www.steelropes24.com/Wire-Rope-Screw-Terminal-Stainless-Steel-Swaged-Terminal/DS10324.16',
    'accessed_date': '2026-12-04',
    'variant': '5mm / M6', 'material': 'V4A AISI 316',
    'rope_diameter_mm': 5., 'thread': 'M6', 'nominal_mass_kg': .015,
    'total_length_mm': 65., 'thread_length_mm': 31., 'press_length_mm': 25.,
    'nut_length_mm': 4.8, 'press_outer_diameter_mm': 8.,
    'press_inner_diameter_mm': 5.4, 'nut_width_mm': 10.,
    'actual_6x19_WSC_compatible': None, 'actual_insertion_depth_mm': None,
    'actual_capacity_N': None, 'actual_fatigue_cycles': None,
    'source_scope': 'Supplier technical table, black terminal with nut; same supplier non-black table corroborates dimensions, not independent physical measurements.'
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def endpoints(v, q1, q2):
    """Pose-specific geometry: cable exit is the free-route anchor."""
    require(v['stock']['diameter_mm']==SOURCE['rope_diameter_mm'],'rope diameter mismatch')
    groups={}
    for lane in centerlines(v,q2,q1):
        s=lane['lane_sign']
        for i,end in enumerate(('base','output')):
            arc=lane['arcs'][i]
            a=math.radians((arc['start_deg'] if i==0 else arc['end_deg'])+q1)
            sign=s if i==0 else -s
            u=(-sign*math.sin(a),sign*math.cos(a))
            p=lane[end+'_anchor_mm']
            name=f'route_{end}_{s}'
            def component(label,begin,length,radius):
                c=[p[0]+(begin+length/2)*u[0],p[1]+(begin+length/2)*u[1],p[2]]
                return dict(id=name+'_'+label,role='terminal_layout',shape='ring',axis='x',
                    center_mm=c,reference_center_mm=c,dimensions_mm=[radius,length,0.],
                    rotation_z_deg=math.degrees(math.atan2(u[1],u[0])),
                    attachment_group='base' if i==0 else 'fore',
                    attachment_basis='pose-specific rotating drum; installed ownership and mount unknown',
                    source=SOURCE['url'],geometry_status='PROVISIONAL_ENVELOPE',
                    actual_geometry_verified=False,
                    missing_geometry='Envelope only; bore depth, crimp deformation, nut position, transition profile, anchor fit unknown')
            # The 9 mm remainder assumes the listed press/thread lengths
            # are disjoint, with press at rope exit. No through-bore or
            # insertion depth is inferred. Solid envelopes represent excluded
            # space, not metal volume. Use full listed nut width as the
            # assumed radial reserve for unknown transition and nut travel.
            press=SOURCE['press_length_mm']; thread=SOURCE['thread_length_mm']
            middle=SOURCE['total_length_mm']-press-thread
            reserve=SOURCE['nut_width_mm']
            groups[name]=[component('catalogue_press_envelope',0.,press,SOURCE['press_outer_diameter_mm']/2),
                          component('catalogue_transition_envelope',press,middle,reserve),
                          component('catalogue_thread_nut_envelope',press+middle,thread,reserve)]
    require(len(groups)==4,'endpoint coverage')
    return groups


def screen(points, components, radius, sag):
    """Same segment bounds and strict centerline predicate as parent.
    For catalogue geometry, a hit means envelope intrusion, not metal contact.
    """
    status='MODEL_BOUND_SEPARATED'; witness=None; part_id=None
    for c in components:
        bb=bounds(c)
        if any(all(max(a[k],b[k])+radius+sag>=bb[k][0]-EPS and
                   min(a[k],b[k])-radius-sag<=bb[k][1]+EPS for k in range(3))
                   for a,b in zip(points,points[1:])):
            if status=='MODEL_BOUND_SEPARATED':
                status='UNKNOWN_BOUND_OVERLAP'; part_id=c['id']
        for p in points:
            if _inside(p,c):
                return dict(status='MODEL_CENTERLINE_INSIDE_STOCK',centerline_witness_mm=p,
                            component_id=c['id'])
    return dict(status=status,centerline_witness_mm=witness,component_id=part_id)


def stock_screen(a,b):
    outcomes=[(primitive_pair(x,y),x['id'],y['id']) for x in a for y in b]
    priority={SEPARATED:0,UNKNOWN:1,POSITIVE:2}
    status,x,y=max(outcomes,key=lambda r:priority[r[0]])
    return dict(status=status,witness_component_ids=[x,y])


def prior_groups(s):
    groups={}
    for end in ('base','output'):
        for sign in (-1,1):
            prefix=f'route_{end}_{sign}'
            parts=[p for p in s['terminal_geometry'] if p['id'].startswith(prefix+'_')]
            require(len(parts)==6 and sum(p['id']==prefix+'_socket' for p in parts)==1,
                    'prior terminal inventory')
            groups[prefix]=parts
    require(sum(map(len,groups.values()))==len(s['terminal_geometry']),'prior inventory completeness')
    return groups


def generate(report,directory):
    mechanisms=report['mechanism_studies']
    require(mechanisms['comparison']['candidate_count']==865,'unexpected baseline population')
    parent,=mechanisms['cable']['layouts']
    require(parent['actual_feasibility']=='unknown' and parent['physical_gates']=='OPEN'
            and parent['hardware_motion_authorized'] is False,'parent scope')
    gates=copy.deepcopy(parent['physical_tests'])
    require(len(gates)==14 and all(g['status']=='OPEN' for g in gates),'physical gate coverage')
    drive=report['drive_improvements']
    seed,=[p for p in report['packages'] if p['architecture']=='cable']
    src,=[p for p in drive['cable_variants'] if p['id']==drive['cable_selected_id']]
    require(src['stock']['sku']=='SE000035' and src['stock']['diameter_mm']==5,'rope source')
    v,g=shifted_cable(seed,src,-30.)
    require(parent['parent_candidate_id']==v['id']+'|tangent-socket-v1:6:1:0.25'
            and parent['candidate_id']==parent['parent_candidate_id']+'|terminal-mechanism-v1',
            'parent identity')
    cid=parent['candidate_id']+'|catalogue-envelope-v1'
    v['id']=cid; g['candidate_id']=cid
    for gate in gates: gate['candidate_id']=cid
    folder=Path(directory)/'catalogue_envelope'
    cases=[]; all_free=[]; all_stock=[]
    radius=v['stock']['diameter_mm']/2
    sag=v['pitch_radius_mm']*(1-math.cos(math.radians(1.5)))
    expected={(q1,q2) for q1 in (-120.,0.,120.) for q2 in (-150.,0.,150.)}
    require({(s['q1_deg'],s['q2_deg']) for s in parent['scenarios']}==expected
            and len(parent['scenarios'])==9,'prior pose coverage')
    for s in parent['scenarios']:
        q1,q2=s['q1_deg'],s['q2_deg']
        old=prior_groups(s); new=endpoints(v,q1,q2)
        posed=pose_assembly(g,q1,q2)
        posed['components']=[p for p in posed['components'] if not p['id'].startswith('cable_span_')]
        body={p['id']:p for p in posed['components']}
        free=[]; stock=[]
        prior={(r['lane_sign'],r['component_id']):r for r in s['free_route_socket_pairs']}
        require(len(prior)==8,'prior free route pair coverage')
        for lane in centerlines(v,q2,q1):
            pts=_points(lane,q1)
            for key,parts in new.items():
                socket=next(p for p in old[key] if p['id']==key+'_socket')
                before=screen(pts,[socket],radius,sag)
                recorded=prior[(lane['lane_sign'],socket['id'])]
                require(before['status']==recorded['status'],'prior free route witness discrepancy')
                free.append(dict(lane_sign=lane['lane_sign'],endpoint_id=key,
                    intended_endpoint_interface=key.endswith('_'+str(lane['lane_sign'])),
                    before_socket=before,before_full_mechanism=screen(pts,old[key],radius,sag),
                    after_catalogue_envelope=screen(pts,parts,radius,sag),
                    actual_interference=None))
        # Common endpoint/body and endpoint/endpoint keys; unlike primitive
        # part counts, these are unchanged when each endpoint uses fewer pieces.
        for key in sorted(new):
            for name,b in sorted(body.items()):
                stock.append(dict(pair=[key,name],before=stock_screen(old[key],[b]),
                    after_catalogue_envelope=stock_screen(new[key],[b]),actual_interference=None))
        keys=sorted(new)
        for i,key in enumerate(keys):
            for other in keys[:i]:
                stock.append(dict(pair=[other,key],before=stock_screen(old[other],old[key]),
                    after_catalogue_envelope=stock_screen(new[other],new[key]),actual_interference=None))
        posed['components'].extend(p for parts in new.values() for p in parts)
        sub=f'q1_{int(q1)}_q2_{int(q2)}'
        cad=combined_cad(v,posed,folder/sub,q1,q2)
        cases.append(dict(scenario_id=cid+f'|pose:{q1:g}:{q2:g}',q1_deg=q1,q2_deg=q2,parent_scenario_digest=digest(s),
            terminal_geometry=[p for parts in new.values() for p in parts],
            matched_free_route_endpoint_pairs=free,matched_terminal_body_endpoint_pairs=stock,
            CAD=cad,CAD_relative_folder=sub))
        all_free.extend(free); all_stock.extend(stock)
    def counts(rows,key):
        return dict(Counter(r[key]['status'] for r in rows))
    before=counts(all_free,'before_socket')
    require(before==parent['matched_free_route_socket_counts'],'prior aggregate witness mismatch')
    row=dict(candidate_id=cid,parent_candidate_id=parent['candidate_id'],parent_digest=digest(parent),
        architecture='cable',relative_folder=folder.name,source=copy.deepcopy(SOURCE),source_digest=digest(SOURCE),
        source_rope=dict(src['stock'],construction='AISI 316, 6x19 WSC, uncoated'),
        envelope_assumptions=dict(press_starts_at_free_route_anchor=True,transition_remainder_mm=9.,
            unknown_transition_and_nut_radial_reserve_mm=10.,
            scope='Nominal press OD; solid outer exclusion envelopes, assumed disjoint axial segments; enlarged transition/thread/nut reserve is a hypothesis, not a guaranteed bound on undocumented geometry. Nut travel, bore depth and installed fitting orientation unknown.'),
        scenarios=cases,matched_free_route_pair_count=len(all_free),
        before_socket_counts=before,before_full_mechanism_counts=counts(all_free,'before_full_mechanism'),
        after_catalogue_envelope_counts=counts(all_free,'after_catalogue_envelope'),
        matched_terminal_body_endpoint_pair_count=len(all_stock),before_terminal_stock_counts=counts(all_stock,'before'),
        after_terminal_envelope_counts=counts(all_stock,'after_catalogue_envelope'),
        comparison_scope='Identical sampled poses, lane and endpoint keys and underlying body inventory. After status MODEL_CENTERLINE_INSIDE_STOCK or MODEL_POSITIVE_VOLUME refers only to intrusion into exclusion envelope, not actual metal. No installed fit or between-pose guarantee.',
        nominal_free_length_m=parent['nominal_free_length_m'],actual_insertion_depth_mm=None,
        nominal_full_length_each_rope_m=None,actual_full_length_each_rope_m=None,
        fixed_mean_pretension_N=parent['fixed_mean_pretension_N'],
        signed_load_references=copy.deepcopy(parent['signed_load_references']),
        inherited_route_collision=copy.deepcopy(parent['inherited_route_collision']),
        load_path=['rope','UNQUALIFIED_CATALOGUE_PRESS_TERMINAL','thread / nut envelope','UNRESOLVED_DRUM_ANCHOR'],
        assembly_order=['Obtain compatible terminal and crimp process drawing','Check nominal envelope at actual route endpoints','Resolve nut/anchor/support fit before any installation'],
        mass_ledger=dict(nominal_each_catalogue_terminal_kg=.015,nominal_four_terminals_kg=.060,
            nominal_fore_endpoint_terminals_kg=.030,nominal_base_endpoint_terminals_kg=.030,
            ownership_scope='Endpoint assignment only; rotating drum inertia, actual mounting, replacement of parent stock and rope insertion mass unresolved.',
            actual_installed_owner_mass_properties=None,actual_complete_mass_kg=None,
            parent_removed_stock_mass_kg=None,actual_added_rope_mass_kg=None,
            common_dynamics_recomputed=False,reason='Unknown installation and removal mass prevent qualified replacement ledger; do not add finite mechanical observations.'),
        physical_tests=gates,fixture_plan=copy.deepcopy(parent['fixture_plan']),
        fault_paths=copy.deepcopy(parent['fault_paths']),parent_procurement_leads=copy.deepcopy(parent['parent_procurement_leads']),
        procurement_delta=[dict(part='5mm M6 swaged terminal',source_url=SOURCE['url'],sent=False,
            required_specification='Confirm exact variant, handedness, 6x19 WSC compatibility, crimp die/process, insertion depth, fatigue and mounting drawing',
            lots={str(n):dict(nominal_quantity=4*n,actual_quote_JPY=None) for n in (1,10,100)})],
        actual_capacity_N=None,actual_fatigue_cycles=None,actual_complete_BOM=None,
        actual_complete_cost_JPY=None,actual_collision_free=None,actual_retention_capacity=None,
        actual_feasibility='unknown',physical_gates='OPEN',hardware_motion_authorized=False,
        procurement_authorized=False,finite_mechanical_observations=[],
        population_scope='Diagnostic overlay only; existing 865 candidates unchanged.')
    return dict(layouts=[row],baseline_candidate_count=865,candidate_count=865,release_authority=False)
