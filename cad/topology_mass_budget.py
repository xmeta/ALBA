"""Necessary moving-link mass budgets for alternative mechanism scopes.

No deleted-row design, candidate actuator, or feasible physical topology
is asserted. Replacement mass allowances are requirements only.
"""
import argparse
import itertools
import json
import math
import sys
from pathlib import Path
from envelope import ROOT,load_model
sys.path.insert(0,str(ROOT/'optimization'))
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from coupled_support_lanes import unique_map
from evidence_mass_tip import SCENARIOS,tip_stock

TARGET=.55
RESERVES=(0.,.025,.05)
# Mutually exclusive allocation families, not verified physical BOM groups.
GROUPS=('link_laminates','shoulder_attachment','elbow_upper_attachment','elbow_support',
        'elbow_remote_output','elbow_fore_attachment','tool_attachment','remote_belt',
        'legacy_carrier','upper_services','fore_services')
SCOPES={
    'remote_transmission_only':('remote_belt','elbow_remote_output'),
    'integrated_elbow_drive_support':('remote_belt','elbow_remote_output','elbow_support'),
    'integrated_elbow_module':('remote_belt','elbow_remote_output','elbow_support','elbow_upper_attachment','elbow_fore_attachment'),
    'shoulder_attachment_carrier':('shoulder_attachment','legacy_carrier'),
    'service_integration':('upper_services','fore_services'),
    'elbow_module_and_services':('remote_belt','elbow_remote_output','elbow_support','elbow_upper_attachment','elbow_fore_attachment','upper_services','fore_services'),
    'elbow_module_shoulder_and_services':('remote_belt','elbow_remote_output','elbow_support','elbow_upper_attachment','elbow_fore_attachment','shoulder_attachment','legacy_carrier','upper_services','fore_services'),
}
def classify(row):
    owner,name=row['owner'],row['name']
    if owner not in ('upper','fore'):raise ValueError('moving owner')
    if name in ('two trimmed tubes','two shear webs'):return 'link_laminates'
    if owner=='upper':
        if name.startswith(('shoulder_bridge','shoulder_post_','shoulder_plug_','shoulder_adhesive')):return 'shoulder_attachment'
        if name in ('upper_bridge','upper_bridge_added_strip') or name.startswith(('upper_post_','insert_')):return 'elbow_upper_attachment'
        if name=='ring_catalogue_upper' or name=='steel_stub' or name.startswith('inner_clamp_'):return 'elbow_support'
        if name=='remote belt incl. wrap translation':return 'remote_belt'
        if name=='upper shoulder carrier and bearings':return 'legacy_carrier'
        if name=='upper harness/guards':return 'upper_services'
    else:
        if name=='ring_catalogue_fore' or name=='outer_seat' or name.startswith('outer_clamp_'):return 'elbow_support'
        if name in ('rim','web','flange_negative','flange_positive','rotor_extension','additional_fore_adapter_extension'):return 'elbow_remote_output'
        if name=='fore_bridge' or name.startswith(('pad_','plug','adhesive')):return 'elbow_fore_attachment'
        if name=='tip block/insert' or name.startswith(('tip_bridge','tip_pad_','tip_plug_','tip_adhesive')):return 'tool_attachment'
        if name=='elbow encoder/harness/guards':return 'fore_services'
    raise ValueError('unclassified moving allocation: '+owner+'/'+name)

def mass_moments(rows):
    for r in rows:
        if any(type(v) not in (int,float) or not math.isfinite(v) for v in (r['mass_kg'],r['x_m'],r.get('y_m',0.),r['I_com_kgm2'])) or r['mass_kg']<=0 or r['I_com_kgm2']<0:
            raise ValueError('invalid mass moments')
    return dict(mass_kg=sum(r['mass_kg'] for r in rows),
        first_moment_kgm=sum(r['mass_kg']*r['x_m'] for r in rows),
        lateral_first_moment_kgm=sum(r['mass_kg']*r.get('y_m',0.) for r in rows),
        origin_inertia_kgm2=sum(r['I_com_kgm2']+r['mass_kg']*(r['x_m']**2+r.get('y_m',0.)**2) for r in rows))

def partition(rows):
    unique_map(rows,lambda x:(x['owner'],x['name']),len(rows))
    groups={g:[] for g in GROUPS}
    for r in rows:groups[classify(r)].append(r)
    if any(not v for v in groups.values()):raise ValueError('missing functional group')
    out=[]
    for g,rr in groups.items():
        owners={o:mass_moments([x for x in rr if x['owner']==o]) for o in ('upper','fore')}
        out.append(dict(group=g,mass_kg=sum(x['mass_kg'] for x in rr),owner_moments=owners,
            row_ids=[[x['owner'],x['name']] for x in rr],actual_function_complete=False,actual_mass_kg=None))
    _compare(sum(x['mass_kg'] for x in rows),sum(x['mass_kg'] for x in out),'partition mass')
    return out

def budget(groups,scope,target,reserve):
    if scope not in SCOPES or reserve not in RESERVES or target!=TARGET:raise ValueError('budget scope')
    removed=SCOPES[scope]
    old=sum(x['mass_kg'] for x in groups)
    # Outside-scope mass is held fixed; inside-scope functions are required
    # in a future design. Zero mass is just a mathematical lower limit.
    editable=sum(x['mass_kg'] for x in groups if x['group'] in removed)
    fixed=sum(x['mass_kg'] for x in groups if x['group'] not in removed)
    limit=target-reserve-fixed
    gap=old-target+reserve
    _compare(old,fixed+editable,'scope conservation')
    return dict(scope=scope,replacement_group_ids=list(removed),
        current_scope_allocation_kg=editable,unchanged_allocation_kg=fixed,
        target_kg=target,unallocated_mass_reserve_kg=reserve,
        maximum_total_replacement_mass_kg=limit if limit>=0 else None,
        residual_budget_signed_kg=limit,required_net_reduction_kg=max(0.,gap),
        required_scope_reduction_fraction=max(0.,gap)/editable,
        zero_replacement_still_exceeds_target=limit<0,
        all_scope_functions_must_be_replaced=True,actual_replacement_mass_kg=None,
        actual_topology_feasible=None,actual_qualified=False)

def report(m,parent,tip):
    if m.arm.moving_arm_mass_target!=TARGET or parent['study_version']!='alba-evidence-mass-tip-v1' or tip['study_version']!='alba-tip-local-load-v1' or tip['parent_sha256']!=digest(parent):raise ValueError('lineage/target')
    cases=unique_map(parent['cases'],lambda x:(x['case_id'],x['design_id'],x['scenario']),72)
    keys={(a,b) for a,b,c in cases}
    if len(keys)!=12 or set(cases)!={(a,b,s[0]) for (a,b),s in itertools.product(keys,SCENARIOS)}:raise ValueError('parent population')
    tips=unique_map(tip['cases'],lambda x:(x['case_id'],x['design_id'],x['scenario']),24)
    out=[]
    for key,p in sorted(cases.items()):
        rows=p['mass_ledger'];groups=partition(rows)
        mass=sum(x['mass_kg'] for x in groups)
        _compare(mass,p['reconciliation']['moving_link_allocation_kg'],'parent mass')
        _compare(mass-TARGET,p['target_gap_kg'],'parent target gap')
        for owner,field in (('upper','upper_mass_com_I'),('fore','fore_mass_com_I')):
            v=mass_moments([r for r in rows if r['owner']==owner])
            M=v['mass_kg'];C=v['first_moment_kgm']/M;I=v['origin_inertia_kgm2']-M*C*C
            _compare([M,C,I],p['reconciliation'][field],'parent moments')
        if p['tip_geometry'] is not None:
            _compare(p['tip_geometry'],tips[key]['tip_geometry'],'tip parent')
        out.append(dict(case_id=key[0],design_id=key[1],scenario=key[2],moving_link_allocation_kg=mass,
            target_gap_kg=mass-TARGET,groups=groups,
            scope_budgets=[budget(groups,s,TARGET,r) for s,r in itertools.product(SCOPES,RESERVES)],
            actual_complete_BOM=None,actual_qualified=False))
    summary=[]
    for s,r in itertools.product(SCOPES,RESERVES):
        rr=[(x,b) for x in out for b in x['scope_budgets'] if b['scope']==s and b['unallocated_mass_reserve_kg']==r]
        lo=min(b['residual_budget_signed_kg'] for x,b in rr);hi=max(b['residual_budget_signed_kg'] for x,b in rr)
        summary.append(dict(scope=s,unallocated_mass_reserve_kg=r,case_count=len(rr),
            impossible_even_zero_replacement_count=sum(b['zero_replacement_still_exceeds_target'] for x,b in rr),
            min_signed_budget_kg=lo,max_signed_budget_kg=hi,
            best_budget_case_ids=[[x[k] for k in ('case_id','design_id','scenario')] for x,b in rr if b['residual_budget_signed_kg']==hi]))
    return dict(study_version='alba-topology-mass-budget-v1',parent_sha256=digest(parent),tip_load_sha256=digest(tip),
        target_kg=TARGET,reserves_kg=list(RESERVES),scope_definitions={k:list(v) for k,v in SCOPES.items()},
        case_count=len(out),budget_count=sum(len(x['scope_budgets']) for x in out),
        cases=out,scope_summary=summary,actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Necessary arithmetic budgets on incomplete conditional moving-link allocations only. No function is deleted in an actual candidate; all in-scope functions must be implemented. A nonnegative allowance does not establish feasible replacement.',
            'Scope labels describe possible redesign boundaries, not verified topology or ownership. Base motors/brakes/drive inertia, missing hardware and actual installed mass remain unresolved. Reserves are illustrative additional moving mass, not physical margins.',
            'No alternative dynamics, torque path, clearance, stiffness, fatigue, cost, supplier qualification or motion approval.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    r=report(load_model(ROOT/'config/nominal.toml'),read_json(a.evidence_dir/'cad_evidence_mass_tip.json'),read_json(a.evidence_dir/'cad_tip_local_load.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
