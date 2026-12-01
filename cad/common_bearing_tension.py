"""Common operating mean tension comparison, not installed tension or qualification."""
import argparse
import itertools
import json
import math
from pathlib import Path
from cross_roller_handoff import support_at,finite_nonnegative,SPAN_RESERVES,AXIAL_HYPOTHESES,RATIO_REFERENCES
from envelope import ROOT,load_model
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from domestic_axial_trade import project
from focus_equal_task import price_inputs
from uncertain_smooth_stop import POSES,DIRECTIONS
from linear_stop_region import unique

VERSION='alba-common-bearing-tension-v1'
FIXED_P=(300.,350.,400.,500.,600.)
SKF_FORMULA='https://www.skf.com/hr/products/rolling-bearings/ball-bearings/deep-groove-ball-bearings/loads'
REACTION_RESERVE=50.

def paired_at(P,F,cat,geometry,axial):
    finite_nonnegative(P,F,axial,cat['C0_N'])
    if cat['C0_N']<=0:raise ValueError('invalid C0')
    r=project(geometry,F,2*P,31.)
    # Both independently receive the entire assumed axial load for a
    # conservative per-bearing sensitivity, not a simultaneous load split.
    radial=[r['left_radial_triangle_bound_N'],r['right_radial_triangle_bound_N']]
    equivalent=[max(x,.6*x+.5*axial) for x in radial]
    E=max(equivalent)
    return dict(radial_bounds_N=radial,per_bearing_static_equivalent_screen_N=equivalent,
        equivalent_radial_screen_N=E,reference_C0_over_screen=cat['C0_N']/E if E>0 else None,
        unnotched_root_bending_MPa=r['unnotched_root_bending_triangle_bound_MPa'],
        actual_bearing_capacity=None)

def compare_case(m,c,arch,cat,geometry):
    conditions=c['conditions']
    keys={(x['payload_kg'],x['setting_kg'],tuple(x['pose']),tuple(x['ray'])) for x in conditions}
    if len(conditions)!=192 or keys!=set(itertools.product((3.,5.),(0.,3.,5.),POSES,DIRECTIONS)):raise ValueError('condition identity')
    for x in conditions:finite_nonnegative(x['bounds']['combined_remote_bound_Nm'],x['bounds']['combined_force_bound_N'])
    Q=max(x['bounds']['combined_remote_bound_Nm'] for x in conditions)
    F=max(x['bounds']['combined_force_bound_N'] for x in conditions)
    radius=m.belts.remote_teeth*m.belts.pitch/(2*math.pi)
    upper=(m.belts.remote_proof_reaction-REACTION_RESERVE)/2
    if not all(math.isfinite(x) and x>0 for x in (radius,upper)):raise ValueError('invalid tension reference')
    B=Q/(2*radius)
    if arch=='cross':
        z,root=geometry['ring_z_mm'],geometry['root_z_mm']
        evaluate=lambda P,axial:support_at(P,F,cat,z,root,axial)
        def upper_ratio(k,axial):
            return (cat['C0_N']/k-F*(1+2*abs(31-z)/cat['dp'])-.44*axial)/(2+4*abs(z)/cat['dp'])
    elif arch=='paired':
        s=geometry['support_z_mm'][1]
        # Max radial demand is right support P+c; both static-equivalent
        # branches must be strictly below C0/k, using single bearing C0.
        cF=F*(31+s)/(2*s)
        evaluate=lambda P,axial:paired_at(P,F,cat,geometry,axial)
        def upper_ratio(k,axial):
            E=cat['C0_N']/k
            return min(E-cF,(E-.5*axial)/.6-cF)
    else:raise ValueError('architecture')
    rows=[]
    for slack,axial,k in itertools.product(SPAN_RESERVES,AXIAL_HYPOTHESES,(None,*RATIO_REFERENCES)):
        lo=B+slack;hi=min(upper,upper_ratio(k,axial)) if k is not None else upper
        mid=(lo+hi)/2 if lo<hi else None
        fixed=[]
        for P in FIXED_P:
            demand=evaluate(P,axial)
            fixed.append(dict(mean_N=P,strict_interval_met=lo<P<hi,low_span_N=P-B,high_span_N=P+B,
                reaction_reference_margin_N=m.belts.remote_proof_reaction-2*P,conditional_demand=demand))
        rows.append(dict(span_reserve_N=slack,assumed_axial_N=axial,strict_ratio_reference=k,
            open_lower_N=lo,open_upper_N=hi,nonempty=lo<hi,midpoint_N=mid,
            feasible_lower_boundary_reference=evaluate(lo,axial) if mid is not None else None,
            midpoint_demand=evaluate(mid,axial) if mid is not None else None,fixed_points=fixed))
    return dict(architecture=arch,case_id=c.get('case_id',c.get('parent_case_id')),variant=c.get('variant','cross'),
        bearing=c['bearing'] if arch=='paired' else c['design_key']['bearing'],
        total_allocated_mass_kg=c['total_allocated_mass_kg'],worst_remote_torque_Nm=Q,worst_distal_force_N=F,
        geometry=geometry,catalogue=cat,required_mean_boundary_N=B,rows=rows,actual_qualified=False)

def report(m,cross,light,prices,proc):
    if cross['lightweight_parent_sha256']!=digest(light):raise ValueError('lightweight parent mismatch')
    unique(cross['cases'],'case_id')
    if len({(x['parent_case_id'],x['variant']) for x in light['cases']})!=len(light['cases']):raise ValueError('duplicate lightweight identity')
    _,cat,_=price_inputs(prices,proc)
    rows=[]
    for c in cross['cases']:
        g=dict(ring_z_mm=c['design_key']['ring_z_mm'],root_z_mm=c['geometry']['root_z_mm'])
        x=compare_case(m,c,'cross',c['catalogue'],g)
        # Compare every continuous interval with the preceding report.
        by={(a['strict_span_reserve_N'],a['assumed_axial_N'],a['strict_ratio_reference']):a for a in c['tension_trade']['rows']}
        if len(by)!=48 or len(c['tension_trade']['rows'])!=48:raise ValueError('cross interval identity')
        for a in x['rows']:
            b=by[a['span_reserve_N'],a['assumed_axial_N'],a['strict_ratio_reference']]
            _compare([a['open_lower_N'],a['open_upper_N'],a['nonempty'],a['midpoint_N']],[b['open_lower_N'],b['open_upper_N'],b['nonempty'],b['illustrative_midpoint_N']],'cross interval')
        rows.append(x)
    controls=[c for c in light['cases'] if c['variant'] in ('control','pockets_shaft')]
    for c in controls:
        s,root,ro=(10.,-22.,8.5) if c['bearing']=='61903-2RS1' else (12.,-24.,10.)
        geometry=dict(support_z_mm=[-s,s],root_z_mm=root,shaft_radii_mm=[ro,c['geometry']['shaft_bore_radius_mm']])
        rows.append(compare_case(m,c,'paired',dict(C0_N=cat[c['bearing']]['static_rating_reference_N']),geometry))
    if len(rows)!=28 or len({(x['architecture'],x['case_id'],x['variant']) for x in rows})!=28:raise ValueError('population')
    # Equal-P comparisons retain failing points; no qualified ranking.
    summary=[]
    for slack,axial,k,P in itertools.product(SPAN_RESERVES,AXIAL_HYPOTHESES,(None,*RATIO_REFERENCES),FIXED_P):
        points=[]
        for c in rows:
            a=next(x for x in c['rows'] if (x['span_reserve_N'],x['assumed_axial_N'],x['strict_ratio_reference'])==(slack,axial,k))
            b=next(x for x in a['fixed_points'] if x['mean_N']==P)
            points.append(dict(case_id=c['case_id'],architecture=c['architecture'],variant=c['variant'],met=b['strict_interval_met']))
        summary.append(dict(span_reserve_N=slack,assumed_axial_N=axial,strict_ratio_reference=k,mean_N=P,passing_count=sum(x['met'] for x in points),points=points))
    return dict(study_version=VERSION,cross_parent_sha256=digest(cross),lightweight_parent_sha256=digest(light),
        paired_formula_source=SKF_FORMULA,case_count=len(rows),interval_count=48*len(rows),fixed_point_count=240*len(rows),
        summary=summary,cases=rows,actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Same running mean P and reference reserves across architectures, not installed tension. No static-to-running relation.',
            'Paired single-row SKF static-equivalent screen max(Fr,0.6Fr+0.5Fa) uses individual C0; each bearing independently assigned full assumed Fa. No actual axial path or load share. Cross roller uses THK formula with tilting moment.',
            'Reference ratios are not validated static safety factors. Root bending omits axial normal and combined stress. No friction/life, belt rating, fit/fasteners, full clearance, cost or hardware qualification.',
            'Lower boundary reference is evaluated at excluded P; load demands have infimum and C0 ratio has supremum, not a componentwise infimum.',
            'Same-run reports, not independent trust anchors. No change to dynamics or nominal model.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    result=report(load_model(ROOT/'config/nominal.toml'),load('cad_cross_roller_handoff.json'),load('cad_lightweight_subset.json'),read_json(ROOT/'bom/price_observations.json'),read_json(ROOT/'bom/focus_procurement_observations.json'))
    a.report.write_text(json.dumps(result,separators=(',',':'),allow_nan=False)+'\n')
