"""Conditional axial-stack trade; not actual component or load-path qualification."""
import argparse
from dataclasses import replace
import itertools
import json
import math
from pathlib import Path
from envelope import ROOT,load_model,clearance,PAIRS,point_seg,length,sub
from refine_layout import CANDIDATES,represented_pair_lower_bounds,candidate_parts
from domestic_packaging import parts_for,LAYOUT,DEBIT_MM,HALF_WIDTH_HYPOTHESES
from domestic_belt_screen import report as catalogue_report,digest
from elbow_bearing_reactions import manifest as bearing_manifest,report as regenerate_bearing
from evidence_contract import _compare
from transmission_evidence_ledger import read_json

VERSION='alba-domestic-axial-trade-v1'
SHIFTS=(-3.,0.,3.)
BASE_Z=30.
GRID_MM=.5
REFERENCE_FORCES=(800.,2000.)

def stack_parts(m,q1,q2,center,h,shoulder_z,elbow_z,fore_z):
    if not all(type(v) in (int,float) and math.isfinite(v) for v in (shoulder_z,elbow_z,fore_z)):
        raise ValueError('invalid axial stack')
    if fore_z<BASE_Z or max(abs(shoulder_z),abs(elbow_z))>3:
        raise ValueError('unsupported axial stack hypothesis')
    layout=replace(CANDIDATES[LAYOUT],forearm_z_mm=fore_z)
    parts=parts_for(m,q1,q2,layout,center,h)
    return [replace(p,z=shoulder_z) if p.name=='remote_shoulder_flange'
            else replace(p,z=elbow_z) if p.name=='remote_elbow_flange' else p for p in parts]

def fore_planar_bound(a,b,L):
    """All-real-angle lower bound for the named disk/capsule pair at zero pose."""
    if a.group!='fore':a,b=b,a
    if a.group!='fore' or b.group!='remote_end':return None
    if b.a!=b.b:raise ValueError('remote end proxy must be disk')
    E=(L,0.)
    if b.name=='remote_elbow_flange':
        if b.a!=E:raise ValueError('elbow disk origin changed')
        return point_seg(E,a.a,a.b)-a.r-b.r,'elbow shared-center invariant'
    if b.name=='remote_shoulder_flange':
        if b.a!=(0.,0.):raise ValueError('shoulder disk origin changed')
        far=max(length(sub(a.a,E)),length(sub(a.b,E)))
        return max(0.,L-far)-a.r-b.r,'shoulder reverse triangle'
    raise ValueError('unknown remote end')

def combine(x,z):
    return math.hypot(max(0.,x),max(0.,z)) if max(x,z)>0 else max(x,z)

def bounds(m,parts):
    legacy={r['pair']:r for r in represented_pair_lower_bounds(parts)}
    rows=[]
    for a,b in itertools.combinations(parts,2):
        if frozenset((a.group,b.group)) not in PAIRS:continue
        key=' / '.join(sorted((a.name,b.name)));row=dict(legacy[key])
        plane=fore_planar_bound(a,b,m.arm.L1*1000)
        if plane is not None:
            x,method=plane;z=abs(a.z-b.z)-a.half-b.half
            row.update(lower_bound_mm=combine(x,z),method=method+' + axial',
                       planar_lower_bound_mm=x,axial_gap_mm=z,previous_axial_lower_bound_mm=z)
        rows.append(row)
    return sorted(rows,key=lambda r:(r['lower_bound_mm'],r['pair']))

def required_fore_z(m,parts,target):
    """Sufficient z in monotone lane z>=BASE_Z; no claim of global optimum."""
    needed=BASE_Z;constraints=[]
    for a,b in itertools.combinations(parts,2):
        if frozenset((a.group,b.group)) not in PAIRS or 'fore' not in (a.group,b.group):continue
        if a.group!='fore':a,b=b,a
        if b.z>=BASE_Z:raise ValueError('unsupported monotone lane')
        plane=fore_planar_bound(a,b,m.arm.L1*1000)
        x=max(0.,plane[0]) if plane else 0.
        z=None if x>=target else b.z+a.half+b.half+math.sqrt(target**2-x**2)
        if z is not None:needed=max(needed,z)
        constraints.append(dict(pair=' / '.join(sorted((a.name,b.name))),sufficient_fore_z_mm=z))
    return needed,constraints

def evaluate(m,center,h,sz,ez,z,target):
    parts=stack_parts(m,0.,0.,center,h,sz,ez,z)
    rows=bounds(m,parts);minimum=rows[0]['lower_bound_mm']
    witness=min((clearance(a,b),' / '.join(sorted((a.name,b.name)))) for a,b in itertools.combinations(parts,2)
                if frozenset((a.group,b.group)) in PAIRS)
    if minimum>witness[0]+1e-9:raise ValueError('bound exceeds concrete pose')
    return dict(fore_z_mm=z,continuous_lower_bound_mm=minimum,after_hypothetical_debit_mm=minimum-DEBIT_MM,
                meets_proxy_target=minimum>=target,represented_pair_count=len(rows),
                limiting_pairs=[r for r in rows if math.isclose(r['lower_bound_mm'],minimum,rel_tol=0,abs_tol=1e-9)],
                concrete_zero_pose_witness=dict(gap_mm=witness[0],pair=witness[1],q1_deg=0.,q2_deg=0.,
                    violates_proxy_target=witness[0]<target),
                pair_bounds=rows,actual_clearance=None,physical_gates='OPEN')

def geometry_report():
    m=load_model(ROOT/'config/nominal.toml');p=catalogue_report()
    target=m.geometry.link_belt_separation_min*1000+DEBIT_MM
    rows=[]
    for c in p['candidates']:
        center=c['stages']['j1']['center_mm']
        for h,sz,ez in itertools.product(HALF_WIDTH_HYPOTHESES,SHIFTS,SHIFTS):
            parts=stack_parts(m,0.,0.,center,h,sz,ez,BASE_Z)
            needed,constraints=required_fore_z(m,parts,target)
            chosen=math.ceil(needed/GRID_MM)*GRID_MM
            initial=evaluate(m,center,h,sz,ez,BASE_Z,target)
            adjusted=evaluate(m,center,h,sz,ez,chosen,target)
            rows.append(dict(candidate_id=c['candidate_id'],request_id=c['quote_request']['request_id'],
                j1_center_mm=center,remote_end_full_width_mm=2*h,shoulder_proxy_center_z_mm=sz,elbow_proxy_center_z_mm=ez,
                belt_force_lane_mm=0.,sufficient_fore_z_mm=needed,offset_constraints=constraints,
                initial=initial,adjusted=adjusted,actual_stack_compatible=None))
    legacy_j2=length(next(x for x in candidate_parts(m,0.,0.,CANDIDATES[LAYOUT]) if x.name=='motor2').a)
    summary=[]
    for width in (33.,44.,50.):
        group=[x for x in rows if x['remote_end_full_width_mm']==width]
        margin=min(x['adjusted']['continuous_lower_bound_mm']-target for x in group)
        summary.append(dict(width_mm=width,case_count=len(group),minimum_adjusted_target_margin_mm=margin,
            limiting_cases=[dict(candidate_id=x['candidate_id'],shoulder_z_mm=x['shoulder_proxy_center_z_mm'],elbow_z_mm=x['elbow_proxy_center_z_mm'],pairs=x['adjusted']['limiting_pairs']) for x in group if math.isclose(x['adjusted']['continuous_lower_bound_mm']-target,margin,abs_tol=1e-9,rel_tol=0)],
            initial_zero_pose_violation_count=sum(x['initial']['concrete_zero_pose_witness']['violates_proxy_target'] for x in group),
            adjusted_zero_pose_violation_count=sum(x['adjusted']['concrete_zero_pose_witness']['violates_proxy_target'] for x in group)))
    return dict(study_version=VERSION,parent_catalogue_sha256=digest(p),nominal_file_sha256=p['nominal_file_sha256'],
                target_before_debit_mm=target,offset_grid_mm=GRID_MM,base_fore_z_mm=BASE_Z,
                j2_primary_legacy_proxy_center_mm=legacy_j2,
                j2_primary_exact_pitch_center_mm=p['nominal_geometry']['j2_primary']['center_mm'],
                width_summary=summary,cases=rows,physical_gates='OPEN',hardware_motion_authorized=False)

def project(c,F,R,z):
    a,b=c['support_z_mm'];root=c['root_z_mm'];ro,ri=c['shaft_radii_mm']
    if not (a==-b and b>0 and root<a and ro>ri>=0 and z>b and F>=0 and R>=0
            and all(math.isfinite(x) for x in (a,b,root,ro,ri,z,F,R))):
        raise ValueError('unsupported paired-support projection')
    section=math.pi*(ro**4-ri**4)/(4*ro)
    moment=(abs(root)*R+abs(z-root)*F)/1000
    return dict(left_radial_triangle_bound_N=R/2+abs((b-z)/(2*b))*F,
                right_radial_triangle_bound_N=R/2+abs((b+z)/(2*b))*F,
                root_bending_triangle_bound_Nm=moment,
                unnotched_root_bending_triangle_bound_MPa=moment*1000/section)

def load_trade(geometry,bearing,manifest,canonical):
    # Production caller regenerates from the reviewed parent chain. A self-consistent
    # submitted report/manifest pair is not its own authority.
    _compare(canonical,bearing,'bearing parent')
    if manifest!=bearing_manifest(canonical) or bearing_manifest(bearing)!=manifest:raise ValueError('canonical bearing manifest mismatch')
    if bearing['study_version']!='alba-paired-support-reaction-v2' or bearing_manifest(bearing)!=manifest:
        raise ValueError('bearing report provenance mismatch')
    if bearing['load_lanes_mm']!={'belt':0.,'fore':30.}:raise ValueError('bearing parent lane mismatch')
    offsets=sorted({BASE_Z}|{x['adjusted']['fore_z_mm'] for x in geometry['cases']})
    keys=set();out=[]
    for c in bearing['cases']:
        key=(c['parent_case_id'],c['payload_kg'],c['T_s'])
        if key in keys:raise ValueError('duplicate support benchmark')
        keys.add(key)
        forces={s['loads']['ideal_distal_force_box_bound_N'] for s in c['scenarios'] if s['loads'] is not None}
        if len(forces)!=1:raise ValueError('missing or inconsistent force bound')
        F=forces.pop()
        for R,z in itertools.product(REFERENCE_FORCES,offsets):
            base=project(c,F,R,BASE_Z);alt=project(c,F,R,z)
            out.append(dict(parent_case_id=key[0],parent_relief_id=c['parent_relief_id'],parent_concept_id=c['parent_concept_id'],
                bearing=c['bearing'],payload_kg=key[1],T_s=key[2],parent_local_pass=c['parent_local_pass'],
                support_z_mm=c['support_z_mm'],root_z_mm=c['root_z_mm'],shaft_radii_mm=c['shaft_radii_mm'],
                ideal_distal_force_box_bound_N=F,independent_belt_reaction_hypothesis_N=R,fore_z_mm=z,
                conditional_loads=alt,change_from_30mm={k:alt[k]-base[k] for k in base},
                actual_relocated_geometry_compatible=None,actual_bearing_life=None,actual_proof_sufficient=None,physical_gates='OPEN'))
    if len(keys)!=48:raise ValueError('support benchmark population changed')
    return dict(parent_bearing_manifest=manifest,offsets_mm=offsets,rows=out,
                scope='SAME_PARENT_MASS_AND_SUPPORT_GEOMETRY_FORCE_LANE_SENSITIVITY_ONLY',
                actual_updated_mass_inertia=None,actual_manufacturing_cost_jpy=None,
                independently_regenerated_parent_checked=True,hardware_qualified_ids=[],physical_gates='OPEN')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--bearing-report',type=Path,required=True)
    p.add_argument('--bearing-manifest',type=Path,required=True);p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    g=geometry_report();canonical=regenerate_bearing(ROOT/'results')
    g['support_load_trade']=load_trade(g,read_json(a.bearing_report),read_json(a.bearing_manifest),canonical)
    a.report.write_text(json.dumps(g,indent=2,allow_nan=False)+'\n')
