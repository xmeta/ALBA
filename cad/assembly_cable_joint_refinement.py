"""Union-preserving one-piece bracket stock partition; research only."""
import copy
import math
from collections import Counter
from pathlib import Path

from assembly_next_studies import shifted_cable
from assembly_terminal_mechanism import mechanism, inspect, combined_cad
from assembly_cable_terminal_support import relocate, changed_pair_audit
from assembly_cable_catalogue_envelope import require, screen
from assembly_cable_routing import centerlines, _points
from assembly_narrow_phase import POSITIVE, primitive_pair
from evidence_contract import digest


def box_overlap(a,b):
    """Exact common-axis box volume, otherwise no numeric claim."""
    if a['shape']!='box' or b['shape']!='box':
        return None
    if abs((a['rotation_z_deg']-b['rotation_z_deg']+180)%360-180)>1e-9:
        return None
    t=math.radians(a['rotation_z_deg'])
    x,y,z=[v-u for u,v in zip(a['center_mm'],b['center_mm'])]
    delta=(x*math.cos(t)+y*math.sin(t),-x*math.sin(t)+y*math.cos(t),z)
    return math.prod(max(0.,min(d/2,e/2+h)-max(-d/2,h-e/2))
                     for d,e,h in zip(a['dimensions_mm'],b['dimensions_mm'],delta))


def partition(old,offset):
    """Trim embedded portion of plate; preserve the exact stock union.
    The two boxes describe one hypothetical machined blank, not two fastened parts.
    """
    new=copy.deepcopy(old); records=[]
    sign=math.copysign(1,offset)
    for plate in new:
        if not plate['id'].endswith('_reaction_plate'):
            continue
        prefix=plate['id'].removesuffix('_reaction_plate')
        bridge=next(p for p in new if p['id']==prefix+'_anchor_bridge')
        overlap=box_overlap(plate,bridge)
        require(math.isclose(overlap,91.,abs_tol=1e-7),'unexpected parent overlap')
        require(primitive_pair(plate,bridge)==POSITIVE,'missing parent positive')
        old_plate=copy.deepcopy(plate)
        t=math.radians(plate['rotation_z_deg'])
        # Original signed transverse span [-1.5,9.5]; bridge [3,13].
        # Trim plate to [-1.5,3], with coincident face at 3.
        delta=sign*(.75-4.)
        xyz=[plate['center_mm'][0]-delta*math.sin(t),plate['center_mm'][1]+delta*math.cos(t),plate['center_mm'][2]]
        plate.update(center_mm=xyz,reference_center_mm=xyz,dimensions_mm=[2.,4.5,7.],
                     source='one-piece bracket union partition; web is screw reaction seat stock',
                     missing_geometry='screw seat bore, nut bearing face, drum fastener holes, material, fatigue and tolerances unresolved')
        bridge.update(source='one-piece bracket union partition; mounting foot stock',
                      missing_geometry='drum attachment bolt pattern, seat machining, material and proof load unresolved')
        after=box_overlap(plate,bridge)
        require(after<1e-7 and primitive_pair(plate,bridge)!=POSITIVE,'partition failed')
        union=math.prod(old_plate['dimensions_mm'])+math.prod(bridge['dimensions_mm'])-overlap
        total=math.prod(plate['dimensions_mm'])+math.prod(bridge['dimensions_mm'])
        require(math.isclose(union,total,abs_tol=1e-7),'union volume mismatch')
        records.append(dict(pair=[plate['id'],bridge['id']],before=POSITIVE,after=primitive_pair(plate,bridge),
                            before_intersection_mm3=overlap,after_intersection_mm3=after,
                            old_summed_volume_mm3=union+overlap,old_union_volume_mm3=union,new_volume_mm3=total,
                            nominal_mass_kg=None,actual_mass_kg=None,material_density_kg_m3=None,
                            machining_assumption='continuous one-piece blank; shared face is partition only; no seam or fastener between these primitives',
                            screw_seat_assumption='web at rear of screw, nominal stock only; bore/washer clearance and bearing area not qualified',
                            drum_fastening_assumption='mounting foot requires actual drum geometry and bolt pattern; no bolt capacity claim'))
    require(len(records)==4,'four bracket partitions required')
    return new,records


def aperture(old):
    """Explicit 4.6 mm square screw passage in a one-piece seat hypothesis."""
    new=copy.deepcopy(old); records=[]
    for plate in new[:]:
        if not plate['id'].endswith('_reaction_plate'):
            continue
        prefix=plate['id'].removesuffix('_reaction_plate')
        socket=next(p for p in new if p['id']==prefix+'_socket')
        bridge=next(p for p in new if p['id']==prefix+'_anchor_bridge')
        t=math.radians(socket['rotation_z_deg']); u=(math.cos(t),math.sin(t)); n=(-u[1],u[0])
        origin=socket['center_mm']
        new.remove(plate)
        pieces=[]
        # +8 mm only. Four mutually interior-disjoint boxes, foot starts at y=3.
        for name,y0,y1,z0,z1 in [('outer',2.3,3.,-3.5,3.5),('inner',-4.5,-2.3,-3.5,3.5),
                               ('upper',-2.3,2.3,2.3,3.5),('lower',-2.3,2.3,-3.5,-2.3)]:
            y=(y0+y1)/2; z=(z0+z1)/2
            xyz=[origin[0]+10*u[0]+y*n[0],origin[1]+10*u[1]+y*n[1],origin[2]+z]
            pieces.append(dict(plate,id=prefix+'_seat_'+name,center_mm=xyz,reference_center_mm=xyz,
                               dimensions_mm=[2.,y1-y0,z1-z0],source='provisional machined square-aperture seat',
                               missing_geometry='actual screw thread, nut bearing, fit, drum fastening, strength unresolved'))
        new.extend(pieces)
        stock=[bridge]+pieces
        for i,a in enumerate(stock):
            for b in stock[:i]:
                require(box_overlap(a,b)<1e-7,'seat stock overlap')
        volume=sum(math.prod(p['dimensions_mm']) for p in stock)
        center=[sum(math.prod(p['dimensions_mm'])*p['center_mm'][k] for p in stock)/volume for k in range(3)]
        # Density-normalized polar moment about the world z axis through the centroid.
        polar=sum(math.prod(p['dimensions_mm'])*((p['dimensions_mm'][0]**2+p['dimensions_mm'][1]**2)/12+
                  sum((p['center_mm'][k]-center[k])**2 for k in (0,1))) for p in stock)
        records.append(dict(pair=[plate['id'],bridge['id']],before=POSITIVE,after=None,
                            old_plate_removed=True,new_seat_ids=[p['id'] for p in pieces],
                            before_intersection_mm3=box_overlap(plate,bridge),after_intersection_mm3=None,
                            old_union_volume_mm3=343.,new_volume_mm3=volume,centroid_mm=center,
                            density_normalized_polar_moment_mm5=polar,nominal_mass_kg=None,actual_mass_kg=None,
                            aperture_mm=[4.6,4.6],axial_span_mm=[9.,11.],
                            nominal_screw_diameter_mm=4.,nominal_radial_margin_mm=.3,
                            screw_seat_assumption='Flat x=9 face around square opening; nut axial position/contact and washer unknown',
                            drum_fastening_assumption='foot and four seat regions contiguous stock; actual fasteners and reaction unknown'))
    require(len(records)==4,'four seat apertures required')
    return new,records


def generate(report,directory):
    parents=report['clearance_studies']['cable_support_diagnostic']['layouts']
    require(len(parents)==2 and {p['support_offset_mm'] for p in parents}=={-8.,8.},'parent offsets')
    drive=report['drive_improvements']
    seed,=[p for p in report['packages'] if p['architecture']=='cable']
    src,=[p for p in drive['cable_variants'] if p['id']==drive['cable_selected_id']]
    v,g=shifted_cable(seed,src,-30.)
    radius=v['stock']['diameter_mm']/2
    sag=v['pitch_radius_mm']*(1-math.cos(math.radians(1.5)))
    layouts=[]
    baseline=report['clearance_studies']['comparison']['candidate_count']
    require(type(baseline) is int and baseline>=877,'unexpected clearance population')
    for parent,seat in [(p,False) for p in parents]+[(p,True) for p in parents if p['support_offset_mm']==8.]:
        offset=parent['support_offset_mm']
        cid=parent['candidate_id']+('|joint-square-seat-v1' if seat else '|joint-union-partition-v1')
        folder=Path(directory)/(f'joint_seat_{offset:g}' if seat else f'joint_partition_{offset:g}')
        require(not folder.exists(),'refuse overwrite of diagnostic CAD')
        require(parent['actual_feasibility']=='unknown' and len(parent['physical_tests'])==14 and all(p['status']=='OPEN' for p in parent['physical_tests']),'parent scope')
        require(len(parent['scenarios'])==9 and {(s['q1_deg'],s['q2_deg']) for s in parent['scenarios']}=={(a,b) for a in (-120.,0.,120.) for b in (-150.,0.,150.)},'pose coverage')
        cases=[]; free=[]; joint=[]
        for s in parent['scenarios']:
            q1,q2=s['q1_deg'],s['q2_deg']
            posed,base=mechanism(v,g,q1,q2)
            old=relocate(base,offset)
            require(digest(old)==digest(s['terminal_geometry']),'parent geometry mismatch')
            new,records=aperture(old) if seat else partition(old,offset)
            body=[p for p in posed['components'] if p not in base]
            tails=[dict(c,id=c['id']+'_rope_tail',dimensions_mm=[radius,6.,0.],source='parent nominal insertion hypothesis') for c in old if c['id'].endswith('_socket')]
            exact=changed_pair_audit(body+tails,old,new,q1,q2)
            before={p['id']:p for p in body+tails+old}; after={p['id']:p for p in body+tails+new}
            for r in exact['pairs']:
                a,b=r['pair']
                r['before_box_intersection_mm3']=box_overlap(before[a],before[b]) if a in before and b in before else None
                r['after_box_intersection_mm3']=box_overlap(after[a],after[b]) if a in after and b in after else None
                r['witness_pose_deg']=[q1,q2]
            rows=[]
            prior={(r['lane_sign'],r['endpoint_id']):r for r in s['matched_free_route_endpoint_pairs']}
            for lane in centerlines(v,q2,q1):
                points=_points(lane,q1)
                for key in sorted({p['id'].removesuffix('_socket') for p in old if p['id'].endswith('_socket')}):
                    a=screen(points,[p for p in old if p['id'].startswith(key+'_')],radius,sag)
                    b=screen(points,[p for p in new if p['id'].startswith(key+'_')],radius,sag)
                    require(a==prior[(lane['lane_sign'],key)]['after'],'parent route witness mismatch')
                    rows.append(dict(lane_sign=lane['lane_sign'],endpoint_id=key,before=a,after=b,actual_interference=None))
            posed['components']=body+new
            posed['candidate_id']=cid
            rope,_,_,tail=inspect(v,posed,new,q1,q2)
            posed['components'].extend(tails)
            sub=f'q1_{int(q1)}_q2_{int(q2)}'
            cad=combined_cad(v,posed,folder/sub,q1,q2)
            cases.append(dict(q1_deg=q1,q2_deg=q2,scenario_id=cid+f'|pose:{q1:g}:{q2:g}',parent_scenario_digest=digest(s),
                              terminal_geometry=new,joint_partitions=records,changed_primitive_pairs=exact,
                              matched_free_route_endpoint_pairs=rows,rope_terminal_pairs=rope,tail_body_pairs=tail,
                              CAD=cad,CAD_relative_folder=sub))
            free.extend(rows); joint.extend(records)
        counts=lambda key:dict(Counter(r[key]['status'] for r in free))
        require(len(free)==72 and len(joint)==36 and not counts('after').get('MODEL_CENTERLINE_INSIDE_STOCK',0),'route or partition coverage')
        gates=copy.deepcopy(parent['physical_tests'])
        for gate in gates: gate['candidate_id']=cid
        # Do not inherit stale geometry/aggregate records as new results.
        layouts.append(dict(candidate_id=cid,parent_candidate_id=parent['candidate_id'],parent_digest=digest(parent),
            architecture='cable',relative_folder=folder.name,support_offset_mm=offset,scenarios=cases,
            matched_free_route_pair_count=72,before_free_route_counts=counts('before'),after_free_route_counts=counts('after'),
            diagnostic_kind='square_aperture_seat' if seat else 'union_partition',
            comparison_reference='actual clearance support parent; removed pairs are absent, not separated',
            targeted_positive_before=36,targeted_positive_after=None if seat else sum(r['after']==POSITIVE for r in joint),
            matched_exact_counts={k:dict(Counter(r[k] for s in cases for r in s['changed_primitive_pairs']['pairs'] if r['classification']=='matched')) for k in ('before','after')},
            added_pair_count=sum(s['changed_primitive_pairs']['added_pair_count'] for s in cases),
            removed_pair_count=sum(s['changed_primitive_pairs']['removed_pair_count'] for s in cases),
            added_counts=dict(Counter(r['after'] for s in cases for r in s['changed_primitive_pairs']['pairs'] if r['classification']=='added')),
            removed_counts=dict(Counter(r['before'] for s in cases for r in s['changed_primitive_pairs']['pairs'] if r['classification']=='removed')),
            diagnostic_disposition='REJECTED_UNQUALIFIED_SEAT' if seat else 'DIAGNOSTIC_ONLY',
            stock_volume_ledger=cases[0]['joint_partitions'],nominal_bracket_union_total_mm3=sum(r['new_volume_mm3'] for r in cases[0]['joint_partitions']),
            nominal_mass_kg=None,actual_complete_mass_kg=None,actual_complete_cost_JPY=None,
            nominal_free_length_m=parent['nominal_free_length_m'],nominal_full_length_each_rope_m=parent['nominal_full_length_each_rope_m'],
            fixed_mean_pretension_N=parent['fixed_mean_pretension_N'],signed_load_references=copy.deepcopy(parent['signed_load_references']),
            route_support_reference=copy.deepcopy(parent['route_support_reference']),adjustment=copy.deepcopy(parent['adjustment']),
            actual_required_adjustment_stroke_mm=None,actual_drum_support_capacity_N=None,
            load_path=['rope','wedge','socket','adjusting screw','lock nut','one-piece seat web and mounting foot','unresolved drum fasteners'],
            assembly_order=['Place nominal wrap and four tails','Fit socket and screw','Install one-piece bracket stock; verify nut reaction face and drum attachment','Qualify tension and adjustment before operation'],
            physical_tests=gates,fixture_plan=copy.deepcopy(parent['fixture_plan']),fault_paths=copy.deepcopy(parent['fault_paths']),
            parent_procurement_leads=copy.deepcopy(parent['parent_procurement_leads']),
            procurement_delta=[dict(part='one-piece bracket machining',sent=False,required_specification='material, screw bore/seat, drum mounting holes, tolerances, proof and fatigue; actual reaction and adjustment qualification',lots={str(n):dict(nominal_quantity=4*n,actual_quote_JPY=None) for n in (1,10,100)})],
            actual_capacity_N=None,actual_fatigue_cycles=None,actual_EA_N=None,actual_6x19_WSC_compatible=None,
            actual_fit=None,actual_collision_free=None,actual_feasibility='unknown',physical_gates='OPEN',
            hardware_motion_authorized=False,procurement_authorized=False,finite_mechanical_observations=[],
            population_scope='Diagnostic only; no candidate increase. Shared faces remain boundary unknown, not waived.'))
    return dict(layouts=layouts[:2],additional_seat_diagnostic=layouts[2],baseline_candidate_count=baseline,candidate_count=baseline,release_authority=False)
