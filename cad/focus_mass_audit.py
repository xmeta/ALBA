"""Reconcile actual model allocations and isolate potential pocket volumes.
No strength, manufacturability, changed dynamics or release for pocket concepts.
"""
import argparse
import json
import math
from pathlib import Path
from envelope import ROOT,load_model
from integrated_elbow import model_from_rows,ring_allocation
from linear_stop_region import unique
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from elbow_distal_loads import manifest as distal_manifest
from focus_equal_task import report as regenerate_equal

VERSION='alba-focus-mass-audit-v1'
RHO=2810.

def ledger_for(m,seed,distal,handoff,insert):
    removed={x['name'] for x in distal['removed_parent_rows']}
    old=[x for x in seed['mass_ledger'] if x['name'] in removed]
    _compare(distal['removed_parent_rows'],old,'removed allocation')
    rows=[dict(x,allocation_stage='retained_seed') for x in seed['mass_ledger'] if x['name'] not in removed]
    rows.extend(dict(x,allocation_stage='replacement_annuli') for x in distal['replacement_solid_rows'])
    x=handoff['adapter_extension'];dm=x['added_annular_stock_kg'];J=x['added_polar_inertia_about_elbow_kgm2']
    rows.append(dict(name='terminal_adapter_extension',owner='fore',mass_kg=dm,x_m=0.,y_m=0.,I_com_kgm2=J,allocation_stage='extension'))
    rows.extend(dict(x,allocation_stage='pad_and_insert') for x in insert['additional_material_rows'])
    if len({(x['owner'],x['name']) for x in rows})!=len(rows):raise ValueError('duplicate allocation row')
    _,u,f=model_from_rows(m,rows)
    _compare(insert['fore_mass_com_I'],list(f),'fore ledger reconciliation')
    _compare(distal['upper_mass_com_I'],list(u),'upper ledger reconciliation')
    return rows,list(u),list(f)

def rounded_rect_area(dx,dy,r):
    if not 0<2*r<=min(dx,dy):raise ValueError('invalid pocket')
    return dx*dy-(4-math.pi)*r*r

def pocket_hypotheses(seed):
    # Only geometric material deletion, no structural proof. Preserve nominal
    # end posts, spindle face zone, fore hub zone and pad footprint.
    boxes=unique(seed['attachment_boxes'],'name')
    specs=[('upper_bridge',[200.,224.,5.,17.]),('upper_bridge',[200.,224.,-17.,-5.]),('fore_bridge',[24.,38.,-10.,10.])]
    out=[]
    for name,xy in specs:
        x0,x1,y0,y1,z0,z1=boxes[name]['box_mm'];a,b,c,d=xy
        if not (x0<a<b<x1 and y0<c<d<y1):raise ValueError('pocket outside parent stock')
        volume=rounded_rect_area(b-a,d-c,2.)*(z1-z0)
        out.append(dict(parent=name,local_xy_mm=xy,corner_radius_mm=2.,through_thickness_mm=z1-z0,
            hypothetical_removed_volume_mm3=volume,hypothetical_removed_mass_kg=volume*RHO*1e-9,
            actual_strength=None,actual_machining_cost_JPY=None,actual_qualified=False))
    return out

def report(m,equal,motor,remote,insert,smooth,prices,procurement,handoff,distal,integrated):
    _compare(regenerate_equal(m,motor,remote,insert,smooth,prices,procurement),equal,'equal task')
    if handoff['distal_manifest']!=distal_manifest(distal) or distal['integrated_parent_sha256']!=digest(integrated):raise ValueError('parent chain mismatch')
    ins=unique(insert['cases'],'case_id');ds=unique(distal['cases'],'parent_case_id');hs=unique(handoff['cases'],'case_id');seeds=unique(integrated['candidates'],'concept_id')
    motors=unique(motor['cases'],'case_id');rows=[]
    for c in equal['cases']:
        old=ins[c['case_id']];h=hs[old['design_key']['parent_case_id']];d=ds[h['design_key']['parent_case_id']];seed=seeds[h['parent_concept_id']]
        if h['bearing']!=c['bearing'] or d['bearing']!=c['bearing'] or h['design_key']!=old['upstream_design_key']:raise ValueError('ledger parent identity mismatch')
        stock,u,f=ledger_for(m,seed,d,h,old)
        _compare(c['allocated_arm_mass_kg'],u[0]+f[0],'total allocation')
        _compare(motors[c['case_id']]['upper_mass_com_I'],u,'motor upper ledger')
        _compare(motors[c['case_id']]['fore_mass_com_I'],f,'motor fore ledger')
        by={}
        for x in stock:
            k=x['allocation_stage'];by[k]=by.get(k,0.)+x['mass_kg']
        tube=next(x for x in stock if x['owner']=='fore' and x['name']=='two trimmed tubes')
        observed=procurement['tube']['approx_mass_g']/1000/procurement['tube']['stock_length_mm']*280
        density=procurement['tube']['approx_mass_g']/1000/(math.pi*(.009**2-.008**2)*1.)
        pockets=pocket_hypotheses(seed);potential=sum(x['hypothetical_removed_mass_kg'] for x in pockets)
        rows.append(dict(case_id=c['case_id'],bearing=c['bearing'],partial_front=c['case_id'] in equal['partial_model_front_ids'],
            upper_mass_com_I=u,fore_mass_com_I=f,total_allocated_mass_kg=u[0]+f[0],mass_ledger=sorted(stock,key=lambda x:-x['mass_kg']),
            stage_totals_kg=by,largest_five_allocations=sorted(stock,key=lambda x:-x['mass_kg'])[:5],
            target_gap_kg=u[0]+f[0]-m.arm.moving_arm_mass_target,
            tube_mass_sensitivity=dict(model_pair_kg=tube['mass_kg'],listing_implied_pair_kg=observed,listing_implied_density_kg_m3=density,
                difference_kg=observed-tube['mass_kg'],actual_mass_kg=None,nominal_unchanged=True),
            pocket_hypotheses=pockets,hypothetical_pocket_saving_kg=potential,
            arithmetic_gap_after_pockets_kg=u[0]+f[0]-potential-m.arm.moving_arm_mass_target,
            actual_revised_mass_kg=None,actual_qualified=False))
    return dict(study_version=VERSION,equal_task_sha256=digest(equal),case_count=len(rows),cases=rows,
        actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Reconciles allocation ledger, not CAD union or measured mass. Intended overlaps and unknown components remain.',
            'Pocket volumes only, not approved geometry. No load path, stress concentration, stiffness, fatigue, clearance or tool access analysis. No updated dynamics or actual cost.',
            'Listing mass approximate, not measured laminate or allowables. No nominal change.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    result=report(load_model(ROOT/'config/nominal.toml'),load('cad_focus_equal_task.json'),load('cad_fore_motor_cycle.json'),load('cad_fore_remote_envelope.json'),load('cad_fore_insert_trade.json'),load('cad_uncertain_smooth_stop.json'),read_json(ROOT/'bom/price_observations.json'),read_json(ROOT/'bom/focus_procurement_observations.json'),load('cad_domestic_stock_handoff.json'),load('cad_elbow_distal_loads.json'),load('cad_integrated_elbow.json'))
    a.report.write_text(json.dumps(result,separators=(',',':'),allow_nan=False)+'\n')
