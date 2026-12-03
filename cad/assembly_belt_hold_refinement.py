"""Belt load-side holding reaction stock, outboard post alternatives."""
import copy
import math
from pathlib import Path
from assembly_attachment_study import part, mass_rows, rfqs, snapshot
from assembly_improved_comparison import modified_retention
from assembly_geometry import ROOT, _source_case
from envelope import load_model
from integrated_elbow import model_from_rows
from assembly_narrow_phase import POSITIVE
from evidence_contract import digest
from harmonized_mechanical_front import tracks, canonical_boxes
from four_architecture_front import evaluate


def positive_counts(rows):
    return sum(r['counts'].get(POSITIVE,0) for r in rows if not r['intended_mount_interface'])


def generate(report,sources,directory):
    old,=[r for r in report['next_design_studies']['attachment']['retention'] if r['architecture']=='belt']
    seed,=[p for p in report['packages'] if p['architecture']=='belt']
    if old['parent_candidate_id']!=seed['candidate_id']: raise ValueError('belt lineage')
    by={p['id']:p for p in old['geometry']['components']}
    ids={'hold_elbow_stator',*[f'hold_elbow_{name}_{s}' for name in ('post','root') for s in (-1,1)]}
    if not ids<=set(by): raise ValueError('hold stock identity')
    model=load_model(ROOT/'config/nominal.toml')
    parent=_source_case(sources,'belt',seed['source_identity'][:2]+['G_tip_compact'])
    prepared,motion=tracks(),canonical_boxes(parent)
    results=[]
    for y in (35.,42.):
        g=copy.deepcopy(old['geometry'])
        g['components']=[c for c in g['components'] if c['id'] not in ids]
        stator=by['hold_elbow_stator']; z=stator['reference_center_mm'][2]
        bridge=by['link_upper_bridge']; top=bridge['reference_center_mm'][2]+bridge['dimensions_mm'][2]/2
        lower=z-stator['dimensions_mm'][1]/2
        if lower<=top or y<=22: raise ValueError('invalid outboard geometry')
        # Place posts beyond x extent of guard/harness; root ears meet upper
        # bridge side and stator outside rim. Actual joint/fastener geometry TBD.
        parts=[part('hold_elbow_stator','upper','ring',[240.,0.,z],[y+8.,6.,22.],
                    'Outboard stator stock; actual normally-applied lock and mounting holes unresolved')]
        contacts=[]
        for s in (-1,1):
            post='hold_elbow_post_'+str(s); root='hold_elbow_root_'+str(s)
            parts.extend([part(post,'upper','box',[240.,s*y,(top+lower)/2],
                [12.,8.,lower-top],'Outboard reaction post; actual attachment and fatigue unresolved'),
                part(root,'upper','box',[240.,s*(y+18.)/2,top-2.],
                [16.,y-18.+8.,4.],'Extended root ear; actual holes, shear transfer and machining unresolved')])
            contacts.extend([[post,root],[post,'hold_elbow_stator'],[root,'link_upper_bridge']])
        cid=old['candidate_id']+'|outboard-post-v1:'+str(y)
        snap=snapshot(g,cid,parts,contacts,Path(directory)/str(int(y)))
        old_rows=old['stock_mass_ledger']; stock=[r for r in old_rows if r['name'] not in ids]+mass_rows(parts)
        ledger=copy.deepcopy(seed['mass_ledger'])+[r for r in stock if r['owner']!='base']
        _,u,f=model_from_rows(model,ledger)
        common,detail=evaluate(model,ledger,dict(upper_mass_com_I=list(u),fore_mass_com_I=list(f)),prepared,motion)
        ret=modified_retention('belt',[u,f],u[0]+f[0])
        demands=[]
        for c in ret['modeled_requirements']:
            F=c['static_relative_elbow_hold_Nm']/.025
            length=lower-top
            # Single post takes entire static tangent force (sensitivity,
            # not dynamic stop proof); bending about weaker rectangular axis.
            demands.append(dict(payload_kg=c['payload_kg'],assumed_effective_radius_mm=25.,
                single_post_tangent_force_N=F,single_post_root_moment_Nm=F*length/1000,
                nominal_single_post_bending_MPa=F*length/(12*8**2/6),
                actual_fastener_capacity=None,actual_dynamic_capacity=None))
        results.append(dict(candidate_id=cid,parent_candidate_id=old['candidate_id'],
            parent_study_digest=digest(old),original_geometry_digest=digest(old['geometry']),
            replaced_component_ids=sorted(ids),outboard_post_center_mm=y,
            before_unclassified_positive=positive_counts([r for r in old['new_pair_diagnostics'] if ids.intersection(r['pair'])]),
            after_unclassified_positive=positive_counts(snap['new_pair_diagnostics']),
            stock_mass_ledger=stock,mass_ledger=ledger,
            modeled_link_mass_com_inertia=[u,f],before_moving_stock_sensitivity_kg=sum(r[0] for r in old['modeled_link_mass_com_inertia']),
            after_moving_stock_sensitivity_kg=u[0]+f[0],retention=ret,post_demands=demands,
            stock_only_common_metrics=common,common_comparison_detail=detail,
            actual_lock_mass_and_dynamics_unknown=True,
            RFQs=rfqs(parts),assembly_order=old['assembly_order'],fault_paths=old['fault_paths'],
            elbow_load_path=old['elbow_load_path'],shoulder_load_path=old['shoulder_load_path'],
            actual_complete_BOM=None,actual_complete_cost_JPY=None,actual_feasibility='unknown',
            physical_gates='OPEN',hardware_motion_authorized=False,procurement_authorized=False,**snap))
    return dict(layouts=results,release_authority=False)
