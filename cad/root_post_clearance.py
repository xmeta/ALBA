"""Move the shoulder post inner edge and bridge abutment together.

Conditional stock and clearance study, not actual fit, capacity or release.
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
from coupled_support_lanes import clearance_groups,unique_map,LENGTH,AZ
from shoulder_relocation import relocated
from shoulder_support_relief import boxes,dominates
from shoulder_root_lightweight import geometry
from shoulder_preform_trade import attachment_checks
from trim_root_interface import shift_trim,root_moments
from coaxial_shoulder_screen import proxy_checks
from domestic_axial_trade import bounds

CHORDS=(16.,16.5)
TRIMS=(52.,53.)
FORE=(32.5,33.)
STARTS=(43.,43.5,44.)
DEBITS=(0.,.5,1.,1.25)
METRICS=('shoulder_and_root_stock_mass_kg','negative_J1_reference_ratio','negative_J2_reference_ratio',
         'max_primary_deflection_mm','max_terminal_deflection_mm','max_J1_twist_rad','max_J2_twist_rad',
         'negative_all_represented_gap_mm','negative_ideal_spar_EI_Nm2','root_conditional_plug_force_N',
         'trim_mm','fore_z_mm','negative_slotted_post_area_mm2','negative_slotted_post_Iy_mm4',
         'negative_slotted_post_Ix_mm4')

def root_variants(parent):
    old=unique_map(parent['root_cases'],lambda x:(x['chord_mm'],x['trim_mm']),9)
    out={}
    for chord,trim,start in itertools.product(CHORDS,TRIMS,STARTS):
        p=old[chord,trim]
        rows,details=geometry('combined',chord,trim,start)
        mom=root_moments(rows);prev=p['root_moments']
        if start==43.:
            _compare(rows,p['root_rows'],'root control')
            _compare(details,p['root_geometry'],'section control')
            _compare(mom,prev,'mass moment control')
        new=[]
        for v in p['frozen_loads']:
            u=v['root_only_updated_upper_mass_com_I']
            mass=u[0]-prev['mass_kg']+mom['mass_kg']
            x=(u[0]*u[1]-prev['mass_kg']*prev['com_x_m']+mom['mass_kg']*mom['com_x_m'])/mass
            I=u[2]+u[0]*u[1]**2-prev['planar_I_origin_kgm2']+mom['planar_I_origin_kgm2']-mass*x*x
            if mass<=0 or I<=0:raise ValueError('invalid root replacement')
            if start==43.:_compare([mass,x,I],u,'root-only control')
            new.append(dict(v,root_only_updated_upper_mass_com_I=[mass,x,I]))
        if len(new)!=8 or len({(v['architecture'],v['case_id']) for v in new})!=8:raise ValueError('root load keys')
        out[chord,trim,start]=dict(chord_mm=chord,trim_mm=trim,post_start_mm=start,
            post_length_mm=trim-start,slot_inner_ligament_mm=2.,slot_outer_ligament_mm=trim-start-6.,
            root_rows=rows,root_geometry=details,root_moments=mom,root_mass_delta_from_same_trim_kg=mom['mass_kg']-prev['mass_kg'],
            frozen_loads=new,actual_joint_capacity=None)
    return out

def report(m,parent,coupled,axial):
    if parent['study_version']!='alba-trim-root-interface-v1' or parent['coupled_parent_sha256']!=digest(coupled) or parent['axial_sha256']!=digest(axial):raise ValueError('parent lineage')
    stocks=unique_map(coupled['stocks'],lambda x:tuple(x['stock_key']),72)
    prior=unique_map(parent['layouts'],lambda x:(tuple(x['stock_key']),x['spar_offset_mm'],x['trim_mm'],x['fore_z_mm']),432)
    selected={k:c for k,c in stocks.items() if k[0]==-125. and k[1] in (26.,32.) and k[2]=='61908-2RS1'}
    if len(selected)!=16:raise ValueError('focus stock population')
    gs=[g for g in axial['cases'] if g['candidate_id'] in ('G-J1-530','G-J1-545') and g['remote_end_full_width_mm']==44 and g['shoulder_proxy_center_z_mm']==g['elbow_proxy_center_z_mm']==-3 and g['adjusted']['fore_z_mm']==31]
    if set(unique_map(gs,lambda x:x['candidate_id'],2))!={'G-J1-530','G-J1-545'}:raise ValueError('J1 identity')
    roots=root_variants(parent);layouts=[]
    for k,c in sorted(selected.items()):
        lane,offset,sku,z,ri,bore=k;s=c['summary'];rows=c['rows']
        for (chord,trim,start),fore in itertools.product(roots,FORE):
            rc=roots[chord,trim,start];rr=rc['root_rows'];box=boxes(rows,rr);detail=rc['root_geometry']
            old=prior[k,chord,trim,fore]
            screens=[]
            for g in gs:
                prev=next(v for v in old['screens'] if v['candidate_id']==g['candidate_id'])
                parts,geom=relocated(m,g['j1_center_mm'],lane,LENGTH,AZ,fore)
                parts=shift_trim(m,parts,chord,trim)
                drive=bounds(m,parts);shaft=proxy_checks(m,rows,g['j1_center_mm'],parts)
                for x in shaft:
                    if x['pair']==['J1_nested_bearing','remote_shoulder_flange']:x['relation']='NESTED_PULLEY_BORE_OPEN'
                _compare(drive,prev['drive'],'unchanged drive')
                _compare(shaft,prev['shaft'],'unchanged shaft')
                _compare(geom,prev['geometry'],'unchanged mesh geometry')
                groups,gap,j1,j2=clearance_groups(drive,shaft,box,rows,parts)
                attach=attachment_checks(m,rr,g['j1_center_mm'],parts)
                ap=unique_map(attach,lambda x:tuple(x['pair']),54)
                if set(ap)!=set(itertools.product(('shoulder_bridge','shoulder_post_-1','shoulder_post_1'),[p.name for p in parts])):raise ValueError('attachment coverage')
                for (a,b),v in ap.items():
                    intended=a in ('shoulder_post_-1','shoulder_post_1') and b=='upper'+a.split('_')[-1]
                    if v['relation']!=('TUBE_JOIN_OPEN' if intended else 'SEPARATION_REQUIRED') or type(v['lower_mm']) not in (int,float) or not math.isfinite(v['lower_mm']):raise ValueError('attachment relation or bound')
                relevant=[v for v in attach if v['relation']=='SEPARATION_REQUIRED']
                rgap=min(v['lower_mm'] for v in relevant)
                root_lim=[v['pair'] for v in relevant if math.isclose(v['lower_mm'],rgap,abs_tol=1e-9,rel_tol=0)]
                pre=not any(v['positive_volume_overlap'] for v in c['internal_pairs']) and geom['small_teeth_in_mesh']>=m.belts.minimum_teeth_in_mesh and geom['pitch_circle_gap_mm']>=1000*m.geometry.primary_pitch_circle_clearance_min
                if start==43.:
                    _compare(box,prev['annulus_root_boxes'],'annulus root control')
                    _compare(attach,prev['root_attachment_checks'],'attachment control')
                    _compare(min(gap,rgap),prev['all_represented_gap_mm'],'gap control')
                screens.append(dict(candidate_id=g['candidate_id'],geometry=geom,drive=drive,shaft=shaft,
                    annulus_root_boxes=box,clearance_groups=groups,root_attachment_checks=attach,
                    root_limiting_pairs=root_lim,root_gap_mm=rgap,external_gap_mm=gap,all_represented_gap_mm=min(gap,rgap),
                    prerequisites_met=pre,J1_local_gap_mm=j1,J2_local_gap_mm=j2))
            gap=min(v['all_represented_gap_mm'] for v in screens)
            external=min(v['external_gap_mm'] for v in screens)
            ratio=min(s['min_J1_ratio'],s['min_J2_ratio'])>2.
            pre=all(v['prerequisites_met'] for v in screens)
            mass=s['represented_mass_kg']+rc['root_moments']['mass_kg']
            N=max(v['frozen_load_conditional_plug_force_N'] for v in rc['frozen_loads'])
            metrics=[mass,-s['min_J1_ratio'],-s['min_J2_ratio'],s['max_primary_deflection_mm'],s['max_terminal_deflection_mm'],
                s['max_J1_twist_rad'],s['max_J2_twist_rad'],-gap,-old['ideal_spar_EI_Nm2'],N,trim,fore,
                -detail['post_slot_section_area_mm2'],-detail['post_slot_section_I_y_mm4'],-detail['post_slot_section_I_x_mm4']]
            layouts.append(dict(stock_key=list(k),spar_offset_mm=chord,trim_mm=trim,post_start_mm=start,fore_z_mm=fore,
                screens=screens,combined_partial_mass_kg=mass,all_represented_gap_mm=gap,external_gap_mm=external,
                ratio_reference_met=ratio,metrics=metrics,
                debit_pass=[pre and ratio and gap-d>=4. for d in DEBITS],actual_qualified=False))
    for i,d in enumerate(DEBITS):
        e=[x for x in layouts if x['debit_pass'][i]]
        for x in layouts:
            x.setdefault('conditional_front',[]).append(x['debit_pass'][i] and not any(dominates(y['metrics'],x['metrics']) for y in e))
    return dict(study_version='alba-root-post-clearance-v1',trim_parent_sha256=digest(parent),
        coupled_parent_sha256=digest(coupled),axial_sha256=digest(axial),root_count=len(roots),root_cases=list(roots.values()),
        stock_count=len(selected),layout_count=len(layouts),screen_count=2*len(layouts),metric_order=METRICS,debits_mm=DEBITS,
        debit_pass_counts=[sum(x['debit_pass'][i] for x in layouts) for i in range(len(DEBITS))],
        front_counts=[sum(x['conditional_front'][i] for x in layouts) for i in range(len(DEBITS))],
        layouts=layouts,actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Shift post inner face and bridge end together; preserve 18mm width, 4mm slot width, 2mm minimum nominal end ligaments, 40mm plug insertion. Post sections are geometry only, not validated strength.',
            'Shoulder stock and drive geometry frozen for each parent layout; updated root-only mass moments but frozen parent moving loads and ideal spar stiffness. Distal joint, fore interface, tube/web mass and full dynamics remain OPEN.',
            'Only represented proxy gaps, no actual tolerance, fit, fatigue, material, housing, retention, complete cost or operating permission. Debit hypotheses are not manufacturing tolerances.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_trim_root_interface.json'),load('cad_coupled_support_lanes.json'),load('cad_domestic_axial_trade.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
