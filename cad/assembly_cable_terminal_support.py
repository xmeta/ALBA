"""Provisional support relocation overlay; no installed fit or load rating."""
import copy
import math
from collections import Counter
from itertools import combinations
from pathlib import Path

from assembly_next_studies import shifted_cable
from assembly_cable_routing import centerlines, _points
from assembly_terminal_mechanism import mechanism, inspect, combined_cad
from assembly_cable_catalogue_envelope import require, screen, stock_screen, prior_groups
from assembly_narrow_phase import primitive_pair, POSITIVE
from evidence_contract import digest


def relocate(parts, radial_offset):
    """Move guide/bridge stock outward from rope, retain coaxial grip/tail.

    Add a transverse reaction plate joining the rear screw to the offset
    bridge. Drum fastening, contact and strength remain unresolved.
    """
    out = copy.deepcopy(parts)
    for c in out[:]:
        name = c['id']
        if not name.endswith(('_guide_saddle', '_anchor_bridge')):
            continue
        prefix = name.rsplit('_', 2)[0]
        socket = next(p for p in out if p['id'] == prefix + '_socket')
        t = math.radians(socket['rotation_z_deg'])
        u = (math.cos(t), math.sin(t))
        n = (-u[1], u[0])
        p = socket['center_mm']
        along = 2. if name.endswith('_guide_saddle') else 10.
        # Offset along the local in-plane normal; these are stock hypotheses.
        side = radial_offset
        xyz = [p[0]+along*u[0]+side*n[0], p[1]+along*u[1]+side*n[1], p[2]]
        c.update(center_mm=xyz, reference_center_mm=xyz,
                 source='provisional relocated support stock',
                 actual_geometry_verified=False)
        if name.endswith('_anchor_bridge'):
            xyz = [p[0]+10*u[0]+side/2*n[0], p[1]+10*u[1]+side/2*n[1], p[2]]
            out.append(dict(c,id=prefix+'_reaction_plate',center_mm=xyz,
                            reference_center_mm=xyz,dimensions_mm=[2.,abs(side)+3.,7.],
                            missing_geometry='screw seat, fastener holes, drum joint, strength and fatigue unknown'))
    return out


def changed_pair_audit(body, old, new, q1, q2):
    """Exact primitive pairs, including intra-terminal contacts hidden by group maxima.

    Absent stock is not separation. No nominal contact is waived and no
    positive result proves physical interference or capacity.
    """
    def inventory(parts):
        by={p['id']:p for p in parts}
        require(len(by)==len(parts),'duplicate primitive ID')
        return by
    b=inventory(body+old); a=inventory(body+new)
    changed={k for k in set(a)|set(b) if a.get(k)!=b.get(k)}
    require(changed and not changed.intersection(p['id'] for p in body),'terminal-only change')
    def keys(parts):
        return {tuple(sorted(p)) for p in combinations(parts,2) if changed.intersection(p)}
    bk,ak=keys(b),keys(a); rows=[]
    for i,j in sorted(bk|ak):
        k=(i,j)
        before=primitive_pair(b[i],b[j]) if k in bk else None
        after=primitive_pair(a[i],a[j]) if k in ak else None
        rows.append(dict(pair=[i,j],before=before,after=after,
            before_owners=[b[i]['attachment_group'],b[j]['attachment_group']] if k in bk else None,
            after_owners=[a[i]['attachment_group'],a[j]['attachment_group']] if k in ak else None,
            classification='matched' if k in bk and k in ak else 'added' if k in ak else 'removed',
            contact_classification='UNRESOLVED_INTERFACE',actual_interference=None))
    matched=[r for r in rows if r['classification']=='matched']
    added=[r for r in rows if r['classification']=='added']
    removed=[r for r in rows if r['classification']=='removed']
    return dict(pose_deg=[q1,q2],body_digest=digest(body),changed_component_ids=sorted(changed),
        pair_count=len(rows),matched_pair_count=len(matched),added_pair_count=len(added),removed_pair_count=len(removed),
        matched_before_counts=dict(Counter(r['before'] for r in matched)),
        matched_after_counts=dict(Counter(r['after'] for r in matched)),
        added_counts=dict(Counter(r['after'] for r in added)),removed_counts=dict(Counter(r['before'] for r in removed)),
        new_matched_positive_count=sum(r['after']==POSITIVE and r['before']!=POSITIVE for r in matched),
        pairs=rows,actual_collision_free=None,
        scope='All primitive pairs involving changed terminal stock at this sampled pose, including same-endpoint pairs; no inferred intent or physical clearance.')


def generate(report, directory):
    m = report['mechanism_studies']
    require(m['comparison']['candidate_count']==865, 'baseline population mismatch')
    parent, = m['cable']['layouts']
    gates = copy.deepcopy(parent['physical_tests'])
    require(len(gates)==14 and all(g['status']=='OPEN' for g in gates), 'gate mismatch')
    require(parent['actual_feasibility']=='unknown' and parent['hardware_motion_authorized'] is False, 'parent scope')
    drive = report['drive_improvements']
    seed, = [p for p in report['packages'] if p['architecture']=='cable']
    src, = [p for p in drive['cable_variants'] if p['id']==drive['cable_selected_id']]
    v,g = shifted_cable(seed,src,-30.)
    require(parent['candidate_id']==v['id']+'|tangent-socket-v1:6:1:0.25|terminal-mechanism-v1', 'parent identity')
    require(len(parent['scenarios'])==9 and {(s['q1_deg'],s['q2_deg']) for s in parent['scenarios']}=={(a,b) for a in (-120.,0.,120.) for b in (-150.,0.,150.)}, 'pose coverage')
    radius = v['stock']['diameter_mm']/2
    sag = v['pitch_radius_mm']*(1-math.cos(math.radians(1.5)))
    layouts=[]
    for offset in (-8.,8.):
        cid=parent['candidate_id']+f'|support-offset:{offset:g}'
        folder=Path(directory)/f'terminal_support_{offset:g}'
        cases=[]; free=[]; stock=[]; tails=[]
        for s in parent['scenarios']:
            q1,q2=s['q1_deg'],s['q2_deg']
            posed, old=mechanism(v,g,q1,q2)
            require(digest(old)==digest(s['terminal_geometry']), 'parent geometry mismatch')
            body=[p for p in posed['components'] if p not in old]
            new=relocate(old,offset)
            posed['components']=body+new
            # Identity belongs to the diagnostic overlay, not the source route.
            posed['candidate_id']=cid
            exact=changed_pair_audit(body,old,new,q1,q2)
            oldgroups=prior_groups(s)
            groups={k:[p for p in new if p['id'].startswith(k+'_')] for k in oldgroups}
            rows=[]; pairs=[]
            recorded={(r['lane_sign'],r['component_id']):r for r in s['free_route_socket_pairs']}
            for lane in centerlines(v,q2,q1):
                points=_points(lane,q1)
                for key,parts in groups.items():
                    socket=next(p for p in oldgroups[key] if p['id']==key+'_socket')
                    before=screen(points,[socket],radius,sag)
                    require(before['status']==recorded[(lane['lane_sign'],socket['id'])]['status'],'parent free route mismatch')
                    rows.append(dict(lane_sign=lane['lane_sign'],endpoint_id=key,before_socket=before,
                        before=screen(points,oldgroups[key],radius,sag),after=screen(points,parts,radius,sag),actual_interference=None))
            for key in sorted(groups):
                for b in body:
                    pairs.append(dict(pair=[key,b['id']],before=stock_screen(oldgroups[key],[b]),after=stock_screen(groups[key],[b]),actual_interference=None))
            keys=sorted(groups)
            for i,key in enumerate(keys):
                for other in keys[:i]:
                    pairs.append(dict(pair=[other,key],before=stock_screen(oldgroups[other],oldgroups[key]),after=stock_screen(groups[other],groups[key]),actual_interference=None))
            rope,_,_,tail=inspect(v,posed,new,q1,q2)
            for c in new:
                if c['id'].endswith('_socket'):
                    posed['components'].append(dict(c,id=c['id']+'_rope_tail',dimensions_mm=[radius,6.,0.],source='parent nominal insertion hypothesis'))
            sub=f'q1_{int(q1)}_q2_{int(q2)}'
            cad=combined_cad(v,posed,folder/sub,q1,q2)
            cases.append(dict(scenario_id=cid+f'|pose:{q1:g}:{q2:g}',q1_deg=q1,q2_deg=q2,parent_scenario_digest=digest(s),terminal_geometry=new,
                matched_free_route_endpoint_pairs=rows,matched_terminal_body_endpoint_pairs=pairs,
                changed_primitive_pairs=exact,rope_terminal_pairs=rope,tail_body_pairs=tail,CAD=cad,CAD_relative_folder=sub))
            free.extend(rows); stock.extend(pairs); tails.extend(tail)
        counts=lambda rows,key: dict(Counter(r[key]['status'] for r in rows))
        require(len(free)==72 and counts(free,'before_socket')==parent['matched_free_route_socket_counts'],'matched key coverage')
        tests=copy.deepcopy(gates)
        for gate in tests: gate['candidate_id']=cid
        layouts.append(dict(candidate_id=cid,parent_candidate_id=parent['candidate_id'],parent_digest=digest(parent),
            relative_folder=folder.name,architecture='cable',scenarios=cases,support_offset_mm=offset,
            matched_free_route_pair_count=len(free),before_socket_counts=counts(free,'before_socket'),
            before_full_mechanism_counts=counts(free,'before'),after_full_mechanism_counts=counts(free,'after'),
            matched_terminal_body_endpoint_pair_count=len(stock),before_terminal_stock_counts=counts(stock,'before'),
            after_terminal_stock_counts=counts(stock,'after'),tail_body_counts=dict(Counter(r['status'] for r in tails)),
            nominal_free_length_m=parent['nominal_free_length_m'],nominal_full_length_each_rope_m=parent['nominal_full_length_each_rope_m'],
            fixed_mean_pretension_N=parent['fixed_mean_pretension_N'],signed_load_references=copy.deepcopy(parent['signed_load_references']),
            adjustment=copy.deepcopy(parent['adjustment']),inherited_route_collision=copy.deepcopy(parent['inherited_route_collision']),
            route_source_digest=digest(parent['route']),route_support_reference=copy.deepcopy(parent['route']['evidence']),
            load_path=['rope','wedge stock','socket','adjusting screw','lock nut','reaction plate','relocated anchor bridge','UNRESOLVED_ROTATING_DRUM_ATTACHMENT'],
            assembly_order=['Lay nominal tangent and wrap route','Fit four terminal socket/tail assemblies',
                'Fit guide, relocated bridge and reaction plate; verify actual seat, fastening and support reaction',
                'Set actual tension and adjustment only after qualified installation'],
            stock_mass_ledger=[dict(component_id=p['id'],owner=p['attachment_group'],
                stock_dimensions_mm=p['dimensions_mm'],actual_mass_kg=None,actual_COM=None,actual_inertia=None)
                for p in cases[0]['terminal_geometry']],
            actual_required_adjustment_stroke_mm=None,actual_drum_support_capacity_N=None,
            physical_tests=tests,fixture_plan=copy.deepcopy(parent['fixture_plan']),fault_paths=copy.deepcopy(parent['fault_paths']),
            parent_procurement_leads=copy.deepcopy(parent['parent_procurement_leads']),
            procurement_delta=[dict(part=p,sent=False,required_specification='installed drawing, fit, load transfer, proof and fatigue',lots={str(n):dict(nominal_quantity=4*n,actual_quote_JPY=None) for n in (1,10,100)}) for p in ('guide saddle','anchor bridge','reaction plate')],
            actual_capacity_N=None,actual_fatigue_cycles=None,actual_EA_N=None,actual_6x19_WSC_compatible=None,
            actual_fit=None,actual_collision_free=None,actual_complete_mass_kg=None,actual_complete_cost_JPY=None,
            actual_feasibility='unknown',physical_gates='OPEN',hardware_motion_authorized=False,procurement_authorized=False,
            finite_mechanical_observations=[],population_scope='Diagnostic overlay only; no candidate count increase.',
            limitations=['Offset plate and saddle stock only; fastener seat and rotating drum connection unresolved.', 'Sampled centerline and stock diagnostics do not establish swept clearance or rope retention.']))
    return dict(layouts=layouts,baseline_candidate_count=865,candidate_count=865,release_authority=False)
