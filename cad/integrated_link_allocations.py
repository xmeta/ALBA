"""Selected shoulder/upper/distal allocation redesign and conditional task rerun.

Reconciles represented material rows, not a complete CAD union or release.
"""
import argparse
import itertools
import json
import math
import sys
from dataclasses import asdict,replace
from pathlib import Path
from envelope import ROOT,load_model
sys.path.insert(0,str(ROOT/'optimization'))
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from integrated_elbow import rectangle,ring_allocation,model_from_rows,MOVES
from shoulder_root_lightweight import geometry,root_load
from fore_motor_cycle import cycle,prepare
from focus_equal_task import TASKS
from uncertain_smooth_stop import bound,POSES,DIRECTIONS
from system_trade import distal_coefficients
from elbow_bearing_reactions import force_bound
from elbow_retention import Annulus,interface
from elbow_drive_interfaces import box_interval,distance
from compact_nested_shoulder import evaluate
from coaxial_shoulder_screen import catalogue
from nested_shoulder import nested_catalogue
from coupled_support_lanes import unique_map

DESIGNS=(('control',17.,51.,43.,31.),('balanced',16.,52.,43.5,33.),
         ('light',16.,52.,44.,33.),('section',16.,53.,43.5,33.))
STOCK=(-125.,26.,'61908-2RS1',-94.,7.,17.)
PRIMARY=(300.,600.,900.,1200.,1500.)

def translate(row,dx,dy,dz):
    r=dict(row,x_m=row['x_m']+dx/1000,y_m=row.get('y_m',0.)+dy/1000)
    if 'box_mm' in row:
        x0,x1,y0,y1,z0,z1=row['box_mm']
        r['box_mm']=[x0+dx,x1+dx,y0+dy,y1+dy,z0+dz,z1+dz]
    if 'x_interval_mm' in row:r['x_interval_mm']=[x+dx for x in row['x_interval_mm']]
    if 'axis_yz_mm' in row:r['axis_yz_mm']=[row['axis_yz_mm'][0]+dy,row['axis_yz_mm'][1]+dz]
    return r

def revise(m,ledger,stations,bridge,pads,design):
    name,c,t,a,f=design
    old=unique_map(ledger,lambda x:(x['owner'],x['name']),len(ledger))
    root=old['upper','root block/insert']
    if root['mass_kg']!=.045:raise ValueError('root allocation')
    rr,details=geometry('combined',c,t,a)
    span=(240.-2*t)/1000;off=c/1000
    tube=old['upper','two trimmed tubes'];web=old['upper','two shear webs']
    mass=2*math.pi*(.010**2-.009**2)*span*1600
    wmass=2*span*(2*off)*.0005*1600
    if name=='control':
        _compare(tube['mass_kg'],mass,'baseline tube')
        _compare(web['mass_kg'],wmass,'baseline web')
    rows=[]
    for r in ledger:
        k=(r['owner'],r['name'])
        if k==('upper','root block/insert'):continue
        if name=='control':rows.append(dict(r));continue
        if k==('upper','two trimmed tubes'):
            r=dict(r,mass_kg=mass,I_com_kgm2=mass*(span**2/12+off**2+(.020**2+.018**2)/16))
        elif k==('upper','two shear webs'):
            r=dict(r,mass_kg=wmass,I_com_kgm2=wmass*(span**2+(2*off)**2)/12)
        elif r['owner']=='upper' and r['name'] in ('insert_-1','insert_1','upper_post_-1','upper_post_1'):
            sign=int(r['name'].split('_')[-1])
            r=translate(r,51.-t,sign*(c-17.),0.)
        elif k==('fore','fore_bridge'):
            # Ledger may carry the original z30 stock box: use the authoritative
            # already shifted z31 envelope, not its stale z metadata.
            r=dict(r,box_mm=bridge['box_mm'])
            r=translate(r,0.,0.,f-31.)
        elif r['owner']=='fore' and r['name'].startswith(('pad_','plug','adhesive')):
            r=translate(r,0.,0.,f-31.)
        rows.append(dict(r))
    rows+=rr
    ub=old['upper','upper_bridge'];x0,x1,y0,y1,z0,z1=ub['box_mm']
    if x0!=189. or bridge['box_mm'][4:]!=[31.,37.]:raise ValueError('distal baseline geometry')
    # Retain original pocket subtraction, add disjoint full-width strip.
    # Shift posts and inserts to new tube end; strip extends bridge mating face.
    if t>51.:
        rows.append(rectangle('upper_bridge_added_strip','upper',240.-t,x0,y0,y1,z0,z1))
    terminal=[s for s in stations if s['owner']=='fore' and s['name'] in ('adapter','adapter_body','adapter_relief','rotor_extension') and s['z1']==31.]
    if len(terminal)!=1:raise ValueError('terminal identity')
    prior=Annulus(**terminal[0]);new=replace(prior,z1=f)
    newstations=[asdict(new) if s['name']==prior.name else s for s in stations]
    delta=new.mass()-prior.mass()
    if f>31.:
        rows.append(ring_allocation('additional_fore_adapter_extension','fore',delta,0.,prior.ro,prior.ri))
    unique_map(rows,lambda x:(x['owner'],x['name']),len(rows))
    overlaps=[interface(new,Annulus(**s)) for s in stations if s['name']!=prior.name]
    # Only terminal annulus vs other annuli; existing unmodeled contact paths
    # and nonterminal overlaps are not certified by this local inventory.
    added_overlap=[v['pair'] for v in overlaps if v['status']=='POSITIVE_VOLUME_OVERLAP']
    newbridge=dict(bridge,box_mm=bridge['box_mm'][:4]+[f,f+6.])
    newpads=[dict(p,box_mm=p['box_mm'][:4]+[p['box_mm'][4]+f-31.,p['box_mm'][5]+f-31.]) for p in pads]
    # Root and distal block stocks are different scopes. Check terminal against
    # distal boxes, including the intended end-face join.
    distal=[r for r in rows if r['name'] in ('upper_bridge','upper_bridge_added_strip','upper_post_-1','upper_post_1')]
    checks=[]
    for b in distal+[newbridge]+newpads:
        rel='TERMINAL_FACE_JOIN_OPEN' if b['name']=='fore_bridge' else 'SEPARATION_REQUIRED'
        checks.append(dict(pair=[new.name,b['name']],relation=rel,lower_mm=distance(asdict(new),box_interval(b,240.))['distance_mm']))
    bx=newbridge['box_mm']
    if not (bx[0]<=-new.ro and bx[1]>=new.ro and bx[2]<=-new.ro and bx[3]>=new.ro and bx[4]==new.z1):raise ValueError('terminal face envelope')
    return rows,dict(root_geometry=details,root_rows=rr,upper_tube_span_mm=1000*span,
        upper_chord_mm=c,distal_insert_center_y_mm=[-c,c],distal_tube_end_mm=240.-t,
        fore_bridge=newbridge,fore_pad_footprints=newpads,terminal_old=asdict(prior),terminal_new=asdict(new),
        terminal_added_mass_kg=delta,terminal_added_polar_I_kgm2=delta*(prior.ro**2+prior.ri**2)/2e6,
        terminal_annular_face_area_mm2=math.pi*(prior.ro**2-prior.ri**2),
        terminal_pair_checks=overlaps,terminal_positive_overlap_pairs=added_overlap,terminal_box_checks=checks,
        terminal_extra_L_over_J_mm3_inverse=(f-31.)/(math.pi*(prior.ro**4-prior.ri**4)/2),
        revised_elbow_annular_stations=newstations,actual_connection_verified=False)

def tasks(alt,chord,trim):
    cycles=[];stops=[];normal=[]
    for payload,v,T in TASKS:
        bm=.5 if payload==3 else .65;dwell=1. if payload==3 else 2.35
        bv=1.875*math.pi/3/bm;ba=10/math.sqrt(3)*math.pi/3/bm**2
        B,H,G=distal_coefficients(alt,payload)
        Q=(B+alt.drive.extra_inertia2)*ba+H*math.hypot(ba,bv*bv)+G+1.
        F=force_bound(alt,payload,bv,ba)
        normal.append(dict(payload_kg=payload,**root_load(alt,payload,[bv,bv],[ba,ba])))
        for name,delta in MOVES.items():
            pre=prepare(alt,payload,bm,delta)
            for setting,D in itertools.product((0.,3.,5.),(0.,.25,1.)):
                cycles.append(dict(payload_kg=payload,setting_kg=setting,move=name,drag_Nm=D,**cycle(alt,payload,bm,dwell,pre,setting,D)))
        for setting,pose,ray in itertools.product((0.,3.,5.),POSES,DIRECTIONS):
            b=bound(alt,payload,setting,1.,pose,[v*x for x in ray],T,Q,F)
            stops.append(dict(payload_kg=payload,setting_kg=setting,pose=list(pose),ray=list(ray),bounds=b,
                root_load=root_load(alt,payload,b['absolute_speed_box_rad_s'],b['absolute_acceleration_box_rad_s2'])))
    loads=normal+[v['root_load'] for v in stops]
    # Preserve the legacy x51/34mm diagnostic for control compatibility.
    # The revised force below uses the selected cut/spacing; do not use the legacy field for revised geometry.
    for v in loads:
        F=v['planar_moving_mass_force_triangle_N'];Q=v['gross_whole_assembly_moment_about_shoulder_triangle_Nm']
        N=F/2+(Q+trim/1000*F)*1000/(2*chord)
        v['revised_conditional_plug_force_N']=N
    return cycles,stops,normal

def report(m,root,post,coupled,light,cross,insert,low,e,leads):
    if post['coupled_parent_sha256']!=digest(coupled) or coupled['root_sha256']!=digest(root) or cross['lightweight_parent_sha256']!=digest(light):raise ValueError('parent lineage')
    focus=unique_map([r for r in root['cases'] if r['variant']=='combined'],lambda r:(r['architecture'],r['case_id']),8)
    paired=[x for x in light['cases'] if x['variant']=='pockets_shaft']
    src={('paired',k):v for k,v in unique_map(paired,lambda x:x['parent_case_id'],len(paired)).items()}
    src.update({('cross',k):v for k,v in unique_map(cross['cases'],lambda x:x['case_id'],12).items()})
    ins=unique_map(insert['cases'],lambda x:x['case_id'],96);ls=unique_map(low['cases'],lambda x:x['case_id'],12)
    stocks=unique_map(coupled['stocks'],lambda x:tuple(x['stock_key']),72)
    stock=stocks[STOCK];pmap=unique_map(post['layouts'],lambda x:(tuple(x['stock_key']),x['spar_offset_mm'],x['trim_mm'],x['post_start_mm'],x['fore_z_mm']),384)
    inner=catalogue(e)['61903-2RS1'];outer=nested_catalogue(leads)['61908-2RS1']
    out=[]
    for (arch,cid),p in sorted(focus.items()):
        q=src[arch,cid]
        if arch=='paired':
            i=ins[cid];l=ls[i['design_key']['parent_case_id']]
            ledger=q['geometry']['revised_mass_ledger'];stations=q['geometry']['active_annular_stations']
            bridge=l['dimensioned_stock']['shifted_bridge'];pads=i['monolithic_pad_footprints']
            j1=i['upstream_design_key']['candidate_id']
        else:
            ledger=q['mass_ledger'];stations=q['annular_stations']
            bridge=next(x for x in q['bridge_boxes'] if x['name']=='fore_bridge');pads=q['pad_footprints']
            j1=q['design_key']['candidate_id']
        for design in DESIGNS:
            name,c,t,a,f=design
            rows,geom=revise(m,ledger,stations,bridge,pads,design)
            alt,u,fo=model_from_rows(m,rows)
            if name=='control':
                _compare(list(u),p['upper_mass_com_I'],'control upper')
                _compare(list(fo),p['fore_mass_com_I'],'control fore')
            cycles,stops,normal=tasks(alt,c,t)
            if name=='control':
                _compare(cycles,p['cycles'],'control cycles')
                # Remove newly explicit diagnostic only for comparison.
                strip=lambda d:{k:v for k,v in d.items() if k!='revised_conditional_plug_force_N'}
                _compare([strip(x) for x in normal],p['normal_root_loads'],'control normal')
                _compare([dict(x,root_load=strip(x['root_load'])) for x in stops],p['stops'],'control stops')
            demands=[]
            if name!='control':
                parent=pmap[STOCK,c,t,a,f]
                if not parent['debit_pass'][3]:raise ValueError('selected proxy parent')
                loads=normal+[x['root_load'] for x in stops]
                F=max(x['planar_moving_mass_force_triangle_N'] for x in loads)
                Q1=max(x['gross_first_absolute_generalized_torque_triangle_Nm'] for x in loads)
                Q2=max(x['gross_second_absolute_generalized_torque_triangle_Nm'] for x in loads)
                shaft,sleeve=stock['rows'][:2]
                for P in PRIMARY:
                    demands.append(dict(primary_reaction_reference_N=P,**evaluate(shaft,sleeve,stock['material_sections'],-125.,-151.,inner,outer,P,F,Q1,Q2,(-94.,-36.75))))
            out.append(dict(architecture=arch,case_id=cid,J1_candidate_id=j1,design_id=name,chord_mm=c,trim_mm=t,post_start_mm=a,fore_z_mm=f,
                mass_ledger=rows,geometry=geom,upper_mass_com_I=list(u),fore_mass_com_I=list(fo),total_allocated_mass_kg=u[0]+fo[0],
                normal_root_loads=normal,cycles=cycles,stops=stops,updated_shoulder_reference_demands=demands,
                normal_peak_all=all(x['model_sampled_peak_guard_at_min_bus'] for x in cycles),
                matched_normal_rms_all=all(x['rated_torque_rms_reference_met'] for x in cycles if x['setting_kg']==x['payload_kg']),
                stop_model_all=all(x['bounds']['sufficient_model_inequalities_met'] for x in stops),actual_full_cost_JPY=None,actual_qualified=False))
    return dict(study_version='alba-integrated-link-allocations-v1',root_sha256=digest(root),post_sha256=digest(post),
        coupled_sha256=digest(coupled),light_sha256=digest(light),cross_sha256=digest(cross),insert_sha256=digest(insert),low_sha256=digest(low),
        case_count=len(out),normal_cycle_count=sum(len(x['cycles']) for x in out),stop_condition_count=sum(len(x['stops']) for x in out),
        shoulder_demand_count=sum(len(x['updated_shoulder_reference_demands']) for x in out),cases=out,
        actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',
        limitations=['Dimensioned allocation changes, not full CAD union. Root, tube/web, distal post/insert/bridge strip and fore extension represented; local terminal checks only, no full updated interference proof or actual joint/fatigue/capacity.',
            'Same retained planar mass and drive inertia assumptions; unmodeled hardware/rotor ownership, axial forces, structural flexibility, measured motor/thermal/stop behavior and manufacturing cost OPEN. Frozen shoulder stock and primary force references; updated link loads only.',
            'Do not infer physical qualification from conditional model guards or previous proxy debit eligibility.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_shoulder_root_lightweight.json'),load('cad_root_post_clearance.json'),
        load('cad_coupled_support_lanes.json'),load('cad_lightweight_subset.json'),load('cad_cross_roller_handoff.json'),load('cad_fore_insert_trade.json'),
        load('cad_low_overhang_interfaces.json'),read_json(ROOT/'bom/shoulder_bearing_leads.json'),read_json(ROOT/'bom/nested_bearing_leads.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
