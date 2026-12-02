"""Symmetric spar trim and matching shoulder-root stock hypothesis.

The distal interface, whole moving assembly and actual joints remain OPEN.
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
from coupled_support_lanes import clearance_groups,unique_map,LENGTH,AZ
from shoulder_relocation import relocated
from shoulder_support_relief import boxes,dominates
from shoulder_root_lightweight import geometry
from shoulder_preform_trade import attachment_checks
from upper_chord_clearance import shift_chords
from coaxial_shoulder_screen import proxy_checks
from domestic_axial_trade import bounds
from refine_layout import Layout,spar_bending

CHORDS=(17.,16.5,16.)
TRIMS=(51.,52.,53.)
FORE=(32.,32.5,33.)
DEBITS=(0.,.5,1.)
METRICS=('shoulder_and_root_stock_mass_kg','negative_J1_reference_ratio','negative_J2_reference_ratio',
         'max_primary_deflection_mm','max_terminal_deflection_mm','max_J1_twist_rad','max_J2_twist_rad',
         'negative_all_represented_gap_mm','negative_ideal_spar_EI_Nm2','root_conditional_plug_force_N',
         'trim_mm','fore_z_mm')

def shift_trim(m,parts,chord,trim):
    if type(chord) not in (int,float) or chord not in CHORDS:raise ValueError('unsupported root chord')
    if type(trim) not in (int,float) or trim not in TRIMS:raise ValueError('unsupported trim')
    L=1000*m.arm.L1
    out=[]
    for p in shift_chords(parts,chord):
        if p.group=='upper':
            if p.a[0]!=51. or p.b[0]!=L-51.:raise ValueError('unexpected tube span')
            p=replace(p,a=(trim,p.a[1]),b=(L-trim,p.b[1]))
        out.append(p)
    return out

def root_moments(rows):
    mass=sum(x['mass_kg'] for x in rows)
    x=sum(r['mass_kg']*r['x_m'] for r in rows)/mass
    y=sum(r['mass_kg']*r['y_m'] for r in rows)/mass
    if abs(y)>1e-12:raise ValueError('asymmetric root stock')
    return dict(mass_kg=mass,com_x_m=x,com_y_m=y,
        planar_I_origin_kgm2=sum(r['I_com_kgm2']+r['mass_kg']*(r['x_m']**2+r['y_m']**2) for r in rows))

def root_cases(root):
    focus=[x for x in root['cases'] if x['variant']=='combined']
    unique_map(focus,lambda p:(p['architecture'],p['case_id']),8)
    old=geometry('combined')[0]
    base=root_moments(old)
    out=[]
    for chord,trim in itertools.product(CHORDS,TRIMS):
        rows,details=geometry('combined',chord,trim)
        mom=root_moments(rows)
        loads=[]
        for p in focus:
            _compare(p['root_attachment_rows'],old,'root baseline')
            u=p['upper_mass_com_I']
            # Replace only the root stock allocation, leave other moving stock frozen.
            mass=u[0]-base['mass_kg']+mom['mass_kg']
            x=(u[0]*u[1]-base['mass_kg']*base['com_x_m']+mom['mass_kg']*mom['com_x_m'])/mass
            I=u[2]+u[0]*u[1]**2-base['planar_I_origin_kgm2']+mom['planar_I_origin_kgm2']-mass*x*x
            if mass<=0 or I<=0:raise ValueError('invalid root-only mass replacement')
            if chord==17. and trim==51.:_compare([mass,x,I],u,'root-only replacement control')
            conditions=p['normal_root_loads']+[v['root_load'] for v in p['stops']]
            forces=[]
            for v in conditions:
                F=v['planar_moving_mass_force_triangle_N'];Q=v['gross_whole_assembly_moment_about_shoulder_triangle_Nm']
                forces.append(F/2+(Q+trim/1000*F)*1000/(2*chord))
            N=max(forces)
            loads.append(dict(architecture=p['architecture'],case_id=p['case_id'],
                root_only_updated_upper_mass_com_I=[mass,x,I],
                frozen_load_conditional_plug_force_N=N,
                conditional_mean_bond_shear_MPa=N/(2*math.pi*8.8*40),
                conditional_hollow_plug_normal_MPa=N/(math.pi*(8.8**2-6.**2))))
        out.append(dict(chord_mm=chord,trim_mm=trim,root_rows=rows,root_geometry=details,
            root_moments=mom,root_mass_change_kg=mom['mass_kg']-base['mass_kg'],
            tube_centerline_span_mm=240.-2*trim,plug_tube_center_offset_mm=0.,
            frozen_loads=loads,actual_joint_capacity=None))
    return out

def report(m,parent,chords,root,axial):
    if chords['study_version']!='alba-upper-chord-clearance-v1' or chords['parent_sha256']!=digest(parent) or parent['root_sha256']!=digest(root) or parent['axial_sha256']!=digest(axial) or chords['axial_sha256']!=digest(axial):raise ValueError('parent lineage')
    if m.arm.L1!=.24:raise ValueError('unsupported upper length')
    stocks=unique_map(parent['stocks'],lambda x:tuple(x['stock_key']),72)
    prior=unique_map(chords['layouts'],lambda x:(tuple(x['stock_key']),x['spar_offset_mm'],x['fore_z_mm']),384)
    selected={k:c for k,c in stocks.items() if k[0]==-125. and k[1] in (26.,32.) and k[2]=='61908-2RS1'}
    if len(selected)!=16:raise ValueError('focus stock population')
    gs=[g for g in axial['cases'] if g['candidate_id'] in ('G-J1-530','G-J1-545') and g['remote_end_full_width_mm']==44 and g['shoulder_proxy_center_z_mm']==g['elbow_proxy_center_z_mm']==-3 and g['adjusted']['fore_z_mm']==31]
    if set(unique_map(gs,lambda g:g['candidate_id'],2))!={'G-J1-530','G-J1-545'}:raise ValueError('J1 identity')
    roots=root_cases(root);layouts=[]
    for k,c in sorted(selected.items()):
        lane,offset,sku,z,ri,bore=k;s=c['summary'];rows=c['rows']
        for rc,fore in itertools.product(roots,FORE):
            chord,trim=rc['chord_mm'],rc['trim_mm'];rr=rc['root_rows']
            box=boxes(rows,rr)
            ei=spar_bending(m,Layout(chord,trim,fore))['ideal_EI_Nm2']
            screens=[]
            for g in gs:
                parts,geom=relocated(m,g['j1_center_mm'],lane,LENGTH,AZ,fore)
                parts=shift_trim(m,parts,chord,trim)
                drive=bounds(m,parts);shaft=proxy_checks(m,rows,g['j1_center_mm'],parts)
                for x in shaft:
                    if x['pair']==['J1_nested_bearing','remote_shoulder_flange']:x['relation']='NESTED_PULLEY_BORE_OPEN'
                groups,gap,j1,j2=clearance_groups(drive,shaft,box,rows,parts)
                # Root boxes versus drive and moving proxies; intended tube joins remain OPEN.
                attach=attachment_checks(m,rr,g['j1_center_mm'],parts)
                ap=unique_map(attach,lambda x:tuple(x['pair']),54)
                expected=set(itertools.product(('shoulder_bridge','shoulder_post_-1','shoulder_post_1'),[x.name for x in parts]))
                if set(ap)!=expected:raise ValueError('root proxy coverage')
                for (a,b),v in ap.items():
                    intended=a in ('shoulder_post_-1','shoulder_post_1') and b=='upper'+a.split('_')[-1]
                    if v['relation']!=('TUBE_JOIN_OPEN' if intended else 'SEPARATION_REQUIRED'):raise ValueError('root proxy relation')
                    if not math.isfinite(v['lower_mm']):raise ValueError('invalid root proxy bound')
                rgap=min(x['lower_mm'] for x in attach if x['relation']=='SEPARATION_REQUIRED')
                root_lim=[x['pair'] for x in attach if x['relation']=='SEPARATION_REQUIRED' and math.isclose(x['lower_mm'],rgap,abs_tol=1e-9,rel_tol=0)]
                if trim==51. and fore in (32.,32.5):
                    prev=next(x for x in prior[k,chord,fore]['screens'] if x['candidate_id']==g['candidate_id'])
                    _compare(drive,prev['drive'],'drive control');_compare(shaft,prev['shaft'],'shaft control')
                    if chord==17.:
                        _compare(box,c['attachment_boxes'],'root box control')
                        _compare(groups,prev['clearance_groups'],'clearance control')
                prerequisites=not any(v['positive_volume_overlap'] for v in c['internal_pairs']) and geom['small_teeth_in_mesh']>=m.belts.minimum_teeth_in_mesh and geom['pitch_circle_gap_mm']>=1000*m.geometry.primary_pitch_circle_clearance_min
                screens.append(dict(candidate_id=g['candidate_id'],geometry=geom,drive=drive,shaft=shaft,annulus_root_boxes=box,
                    clearance_groups=groups,root_attachment_checks=attach,root_minimum_gap_mm=rgap,root_limiting_pairs=root_lim,
                    external_gap_mm=gap,all_represented_gap_mm=min(gap,rgap),prerequisites_met=prerequisites,
                    J1_local_gap_mm=j1,J2_local_gap_mm=j2))
            gap=min(x['all_represented_gap_mm'] for x in screens)
            external=min(x['external_gap_mm'] for x in screens)
            rootgap=min(x['root_minimum_gap_mm'] for x in screens)
            pre=all(x['prerequisites_met'] for x in screens)
            ratio=min(s['min_J1_ratio'],s['min_J2_ratio'])>2.
            mass=s['represented_mass_kg']+rc['root_moments']['mass_kg']
            N=max(v['frozen_load_conditional_plug_force_N'] for v in rc['frozen_loads'])
            metrics=[mass,-s['min_J1_ratio'],-s['min_J2_ratio'],s['max_primary_deflection_mm'],s['max_terminal_deflection_mm'],
                s['max_J1_twist_rad'],s['max_J2_twist_rad'],-gap,-ei,N,trim,fore]
            layouts.append(dict(stock_key=list(k),spar_offset_mm=chord,trim_mm=trim,fore_z_mm=fore,screens=screens,
                combined_partial_mass_kg=mass,ideal_spar_EI_Nm2=ei,external_gap_mm=external,root_gap_mm=rootgap,
                all_represented_gap_mm=gap,ratio_reference_met=ratio,metrics=metrics,
                external_debit_pass=[pre and ratio and external-d>=4. for d in DEBITS],
                all_represented_debit_pass=[pre and ratio and gap-d>=4. for d in DEBITS],
                actual_distal_interface_compatible=None,actual_qualified=False))
    for i,d in enumerate(DEBITS):
        e=[x for x in layouts if x['all_represented_debit_pass'][i]]
        for x in layouts:
            x.setdefault('conditional_front',[]).append(x['all_represented_debit_pass'][i] and not any(dominates(y['metrics'],x['metrics']) for y in e))
    return dict(study_version='alba-trim-root-interface-v1',coupled_parent_sha256=digest(parent),chord_parent_sha256=digest(chords),
        root_parent_sha256=digest(root),axial_sha256=digest(axial),root_count=len(roots),root_cases=roots,
        stock_count=len(selected),layout_count=len(layouts),screen_count=2*len(layouts),metric_order=METRICS,debits_mm=DEBITS,
        external_pass_counts=[sum(x['external_debit_pass'][i] for x in layouts) for i in range(len(DEBITS))],
        all_represented_pass_counts=[sum(x['all_represented_debit_pass'][i] for x in layouts) for i in range(len(DEBITS))],
        front_counts=[sum(x['conditional_front'][i] for x in layouts) for i in range(len(DEBITS))],
        layouts=layouts,actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Root posts/plug axes and insertion start follow the revised tube centres and start faces. No distal insert/web redesign, actual fits, retention, tolerance, joint capacity or manufacturing approval.',
            'Root-only mass/COM/inertia replacement excludes changed upper tube/web and distal stock, fore offset and complete dynamics. Frozen parent loads and shoulder stiffness/reaction references only.',
            'External and root-box proxy bounds are separate; intended tube joins remain OPEN. A failed lower bound does not prove collision. Plugs/adhesive are contained within nominal tubes; actual ends/clearance not qualified. All gates OPEN.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_coupled_support_lanes.json'),load('cad_upper_chord_clearance.json'),load('cad_shoulder_root_lightweight.json'),load('cad_domestic_axial_trade.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
