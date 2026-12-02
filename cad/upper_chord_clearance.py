"""Upper spar offset versus remote belt clearance: conditional proxy study.

Frozen shoulder stocks and parent loads. No actual modified assembly qualification.
"""
import argparse
import itertools
import json
import math
import sys
from dataclasses import replace
from pathlib import Path
from envelope import ROOT,load_model
sys.path.insert(0,str(ROOT/'optimization'))
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from coupled_support_lanes import clearance_groups,unique_map,LANES,OFFSETS,SUPPORTS,BORES,SLEEVE_BORES,LENGTH,AZ
from shoulder_relocation import relocated
from shoulder_support_relief import dominates
from coaxial_shoulder_screen import proxy_checks
from domestic_axial_trade import bounds
from refine_layout import Layout,spar_bending

CHORDS=(17.,16.5,16.,15.5)
FORE=(31.5,32.,32.5)
DEBITS=(0.,.1,.5,1.)
METRICS=('represented_shoulder_mass_kg','negative_J1_reference_ratio','negative_J2_reference_ratio',
         'max_primary_deflection_mm','max_terminal_deflection_mm','max_J1_twist_rad','max_J2_twist_rad',
         'negative_external_proxy_gap_mm','negative_J2_local_gap_mm','negative_ideal_spar_EI_Nm2','fore_z_mm')

def shift_chords(parts,offset):
    if type(offset) not in (int,float) or offset not in CHORDS:raise ValueError('unsupported spar offset')
    out=[];seen=set()
    for p in parts:
        if p.group=='upper':
            if p.name not in ('upper-1','upper1') or p.name in seen:raise ValueError('upper proxy identity')
            sign=-1 if p.name=='upper-1' else 1
            if p.a[1]!=sign*17. or p.b[1]!=sign*17.:raise ValueError('unexpected zero-pose chord')
            seen.add(p.name)
            p=replace(p,a=(p.a[0],sign*offset),b=(p.b[0],sign*offset))
        out.append(p)
    if seen!={'upper-1','upper1'}:raise ValueError('upper proxy coverage')
    return out

def report(m,parent,axial):
    if parent['study_version']!='alba-coupled-support-lanes-v1' or parent['axial_sha256']!=digest(axial):raise ValueError('parent lineage')
    stocks=unique_map(parent['stocks'],lambda x:tuple(x['stock_key']),72)
    expected={(l,o,s,z,a,b) for l,o,(s,z),a,b in itertools.product(LANES,OFFSETS,SUPPORTS,BORES,SLEEVE_BORES)}
    if set(stocks)!=expected:raise ValueError('stock keys')
    old=unique_map(parent['layouts'],lambda x:(tuple(x['stock_key']),x['fore_z_mm']),216)
    if set(old)!={(k,f) for k in expected for f in (31.,31.5,32.)}:raise ValueError('parent layouts')
    gs=[g for g in axial['cases'] if g['candidate_id'] in ('G-J1-530','G-J1-545') and g['remote_end_full_width_mm']==44 and g['shoulder_proxy_center_z_mm']==g['elbow_proxy_center_z_mm']==-3 and g['adjusted']['fore_z_mm']==31]
    if set(unique_map(gs,lambda x:x['candidate_id'],2))!={'G-J1-530','G-J1-545'}:raise ValueError('J1 identity')
    # Focus on shifted J1 supports and larger J2 bearings, which passed
    # both C0-reference ratios >2 in some parent configurations.
    selected={k:c for k,c in stocks.items() if k[1] in (26.,32.) and k[2]=='61908-2RS1'}
    base_EI=spar_bending(m,Layout(17.,51.,32.))['ideal_EI_Nm2']
    layouts=[]
    for k,c in sorted(selected.items()):
        lane,offset,sku,z,ri,bore=k
        s=c['summary'];rows=c['rows'];box=c['attachment_boxes']
        for chord,fore in itertools.product(CHORDS,FORE):
            ei=spar_bending(m,Layout(chord,51.,fore))['ideal_EI_Nm2']
            screens=[]
            for g in gs:
                parts,geom=relocated(m,g['j1_center_mm'],lane,LENGTH,AZ,fore)
                parts=shift_chords(parts,chord)
                drive=bounds(m,parts);shaft=proxy_checks(m,rows,g['j1_center_mm'],parts)
                for x in shaft:
                    if x['pair']==['J1_nested_bearing','remote_shoulder_flange']:x['relation']='NESTED_PULLEY_BORE_OPEN'
                groups,gap,j1,j2=clearance_groups(drive,shaft,box,rows,parts)
                met=gap>=4. and not any(x['positive_volume_overlap'] for x in c['internal_pairs']) and geom['small_teeth_in_mesh']>=m.belts.minimum_teeth_in_mesh and geom['pitch_circle_gap_mm']>=1000*m.geometry.primary_pitch_circle_clearance_min
                if chord==17. and fore in (31.5,32.):
                    p=next(x for x in old[k,fore]['screens'] if x['candidate_id']==g['candidate_id'])
                    _compare(drive,p['drive'],'drive control');_compare(shaft,p['shaft'],'shaft control')
                    _compare(groups,p['clearance_groups'],'limiting group control');_compare(met,p['represented_screen_met'],'screen control')
                screens.append(dict(candidate_id=g['candidate_id'],geometry=geom,drive=drive,shaft=shaft,clearance_groups=groups,
                    minimum_external_gap_mm=gap,J1_local_gap_mm=j1,J2_local_gap_mm=j2,represented_screen_met=met))
            gap=min(x['minimum_external_gap_mm'] for x in screens)
            j2=min(x['J2_local_gap_mm'] for x in screens)
            geom_pass=all(x['represented_screen_met'] for x in screens)
            ratio_pass=min(s['min_J1_ratio'],s['min_J2_ratio'])>2.
            metrics=[s['represented_mass_kg'],-s['min_J1_ratio'],-s['min_J2_ratio'],
                s['max_primary_deflection_mm'],s['max_terminal_deflection_mm'],s['max_J1_twist_rad'],s['max_J2_twist_rad'],
                -gap,-j2,-ei,fore]
            layouts.append(dict(stock_key=list(k),spar_offset_mm=chord,fore_z_mm=fore,screens=screens,
                ideal_spar_EI_Nm2=ei,relative_EI_to_17mm=ei/base_EI,
                minimum_external_gap_mm=gap,J2_local_gap_mm=j2,ratio_reference_met=ratio_pass,
                represented_screen_met=geom_pass,debit_pass=[geom_pass and gap-d>=4. for d in DEBITS],
                joint_reference_and_debit_pass=[ratio_pass and geom_pass and gap-d>=4. for d in DEBITS],
                metrics=metrics,actual_attachment_compatible=None,actual_qualified=False))
    for i,d in enumerate(DEBITS):
        eligible=[x for x in layouts if x['joint_reference_and_debit_pass'][i]]
        for x in layouts:
            x.setdefault('conditional_front',[]).append(x['joint_reference_and_debit_pass'][i] and not any(dominates(y['metrics'],x['metrics']) for y in eligible))
    return dict(study_version='alba-upper-chord-clearance-v1',parent_sha256=digest(parent),axial_sha256=digest(axial),
        stock_count=len(selected),layout_count=len(layouts),screen_count=2*len(layouts),metric_order=METRICS,debits_mm=DEBITS,
        debit_pass_counts=[sum(x['debit_pass'][i] for x in layouts) for i in range(len(DEBITS))],
        joint_reference_and_debit_counts=[sum(x['joint_reference_and_debit_pass'][i] for x in layouts) for i in range(len(DEBITS))],
        front_counts=[sum(x['conditional_front'][i] for x in layouts) for i in range(len(DEBITS))],
        layouts=layouts,actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Upper tube and fore proxy translation only; root and distal interfaces are unchanged and may be incompatible. Shaft/attachment box checks are frozen from parent except shaft-to-drive proxy re-evaluation. No attachment-to-drive or new root/fore joint design.',
            'Ideal two-tube EI with assumed 100 GPa, 20/18 mm tubes and full composite action; not measured stiffness, no web, shear lag, joint or fatigue claim.',
            'Shoulder mass, reactions, stiffness and parent load histories frozen, no actual relocated moving mass, inertia, dynamic loads or tolerance stack. Reference C0 ratio >2 is exploratory, not a safety factor or release.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_coupled_support_lanes.json'),load('cad_domestic_axial_trade.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
