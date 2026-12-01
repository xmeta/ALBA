"""Three dimensioned attachment concepts with candidate-local planar mass properties.
Not fabrication CAD, complete mass, actual loads, or a cost-performance front.
"""
import argparse
from dataclasses import replace
import json
import math
from pathlib import Path
import sys
import numpy as np
from envelope import ROOT, load_model, Part, clearance
from refine_layout import CANDIDATES, candidate_parts, pair_lower_bounds
from mass_budget import ledger
from system_trade import REPLACED, sample, trajectory, distal_box_bound, guard_configuration
from adaptive_gap import certify, moving_radius
sys.path.insert(0,str(ROOT/'optimization'))
from evidence_contract import load_evidence, case_key, stable_id, digest, VERSION

CHOICES=(('cantilever',dict(bearing='61903-2RS1',spacing_mm=20,shaft_id_mm=12)),
         ('cantilever',dict(bearing='61804-2RS1',spacing_mm=24,shaft_id_mm=12)),
         ('moment',dict(bearing='RE 3010',ring_z_mm=0.,forearm_z_mm=30.)))
MOVES={'corotation':(60,60),'counterrotation':(60,-60),'shoulder_only':(60,0),'forearm_only':(0,60)}


def rectangle(name,owner,x0,x1,y0,y1,z0,z1):
    if not (x1>x0 and y1>y0 and z1>z0): raise ValueError('invalid box')
    mass=(x1-x0)*(y1-y0)*(z1-z0)*2810e-9
    return dict(name=name,owner=owner,mass_kg=mass,x_m=(x0+x1)/2000,y_m=(y0+y1)/2000,
                I_com_kgm2=mass*((x1-x0)**2+(y1-y0)**2)/12e6,box_mm=[x0,x1,y0,y1,z0,z1])


def ring_allocation(name,owner,mass,x,r_out,r_in=0.):
    return dict(name=name,owner=owner,mass_kg=mass,x_m=x,y_m=0.,I_com_kgm2=mass*(r_out**2+r_in**2)/2e6)


def components(m,kind,c,cat):
    """Reuse source annular allocations, not actual component solid unions.
    Bearing mass split equally between stationary and rotating members is a hypothesis.
    """
    mass=c['components_kg']; E=m.arm.L1; L=1000*E; rows=[]
    def add(k,owner,ro,ri=0.,fraction=1.):
        rows.append(ring_allocation(k+('_'+owner if fraction!=1 else ''),owner,mass[k]*fraction,E if owner=='upper' else 0.,ro,ri))
    if kind=='cantilever':
        root=c['root_z_mm']; hub=cat['od_mm']/2+3; offset=30.; r=cat['bore_mm']/2
        add('bearings','upper',cat['od_mm']/2,r,.5);add('bearings','fore',cat['od_mm']/2,r,.5)
        add('shaft','upper',r,c['shaft_id_mm']/2);add('hub','fore',hub,cat['od_mm']/2)
        add('adapter','fore',hub,r+1)
    else:
        z=c['ring_z_mm'];half=cat['B']/2;root=min(-19.5,z-half-3);hub=cat['D']/2+2.5;offset=c['forearm_z_mm'];r=cat['d']/2
        add('ring_catalogue','upper',cat['D']/2,r,.5);add('ring_catalogue','fore',cat['D']/2,r,.5)
        add('steel_stub','upper',r,r-3);add('two_inner_clamp_shoulders','upper',cat['ds_max']/2,r)
        add('outer_seat','fore',hub,cat['D']/2);add('two_outer_clamp_shoulders','fore',hub,cat['Dh_min']/2)
        add('rotor_extension','fore',hub,cat['D']/2)
    add('rim','fore',34.5,31);add('web','fore',31,hub)
    # Inserts oriented along x; each centroid at tube end minus 20 mm, lateral ±17 mm.
    trim=51.;end=L-trim;overlap=m.bond.bond_overlap_mm
    for sign in (-1,1):
        kg=mass['inserts']/2
        rows.append(dict(name='insert_'+str(sign),owner='upper',mass_kg=kg,x_m=(end-overlap/2)/1000,y_m=sign*.017,
                         I_com_kgm2=kg*(overlap**2/12+(8.8**2+6**2)/4)/1e6))
    # Actual rectangular stock envelopes, flat contact faces, no holes or fillets.
    # Posts meet upper tubes at their x=end end face. Bridge supports spindle at root z.
    # Fore plate meets the end face of fore tubes at x=48 and hub at z=offset.
    boxes=[rectangle('upper_bridge','upper',end,L+max(r+3,20),-22,22,root-6,root),
           rectangle('fore_bridge','fore',-hub,48,-max(hub,20),max(hub,20),offset,offset+6)]
    for sign in (-1,1):
        y=sign*17
        boxes.append(rectangle('upper_post_'+str(sign),'upper',end,end+8,y-5,y+5,root,8))
    rows+=boxes
    return rows,boxes,offset,root,hub


def model_from_rows(m,rows):
    def combine(owner):
        r=[x for x in rows if x['owner']==owner]; mass=sum(x['mass_kg'] for x in r)
        x=sum(v['mass_kg']*v['x_m'] for v in r)/mass
        y=sum(v['mass_kg']*v.get('y_m',0.) for v in r)/mass
        if abs(y)>1e-12: raise ValueError('non-symmetric planar model')
        I=sum(v['I_com_kgm2']+v['mass_kg']*((v['x_m']-x)**2+v.get('y_m',0.)**2) for v in r)
        return mass,x,I
    a,b=combine('upper'),combine('fore')
    return replace(m,arm=replace(m.arm,m1=a[0],c1=a[1],I1=a[2],m2=b[0],c2=b[1],I2=b[2])),a,b


def retained(m):
    out=[r for r in ledger(m) if r['owner'] in ('upper','fore') and (r['owner'],r['name']) not in REPLACED]
    # Recompute geometry-dependent upper tube/web allocation for revised 138 mm / ±17 mm.
    for r in out:
        if r['owner']!='upper': continue
        if r['name']=='two trimmed tubes':
            r['mass_kg']*=138/144;r['I_com_kgm2']=r['mass_kg']*(.138**2/12+.017**2+(.020**2+.018**2)/16)
        if r['name']=='two shear webs':
            r['mass_kg']*=138/144*34/36;r['I_com_kgm2']=r['mass_kg']*(.138**2+.034**2)/12
    return out


def resultant_series(m,p,q,w,a):
    """Ideal signed planar distal support force in absolute-angle coordinates."""
    u=np.stack([np.cos(q),np.sin(q)],axis=-1);v=np.stack([-np.sin(q),np.cos(q)],axis=-1)
    acc=-w[...,None]**2*u+a[...,None]*v
    arm=m.arm;mt=p+arm.tool_mass;mass=arm.m2+mt
    force=mass*np.array([0.,-9.81])-mass*arm.L1*acc[:,0,:]-(arm.m2*arm.c2+mt*arm.L2)*acc[:,1,:]
    return force


def resultant_peak(m,p,T,move):
    return float(np.max(np.linalg.norm(resultant_series(m,p,*trajectory(T,move)),axis=1)))


def box_proxy(b,E,q2=0.):
    x0,x1,y0,y1,z0,z1=b['box_mm'];y=(y0+y1)/2
    # Capsule enclosing rectangular footprint (extra rounded ends).
    def transform(x):
        if b['owner']=='upper':return (x,y)
        a=math.radians(q2);return (E+x*math.cos(a)-y*math.sin(a),x*math.sin(a)+y*math.cos(a))
    if x1-x0 <= y1-y0:
        centre=transform((x0+x1)/2)
        return Part(b['name'],b['owner']+'_attachment',centre,centre,math.hypot(x1-x0,y1-y0)/2,(z0+z1)/2,(z1-z0)/2)
    return Part(b['name'],b['owner']+'_attachment',transform(x0),transform(x1),(y1-y0)/2,(z0+z1)/2,(z1-z0)/2)


def gap_screen(m,boxes,offset):
    layout=replace(CANDIDATES['reduced_chord_and_offset'],forearm_z_mm=offset);E=m.arm.L1*1000
    old=candidate_parts(m,0,0,layout);new=[box_proxy(b,E) for b in boxes]
    rows=[]
    # New-vs-old relevant interfaces: same-owner link connection excluded; fore
    # bridge to its own hub is omitted (hub not represented); remote drive not excluded.
    for i,p in enumerate(new):
        for q in old+new[:i]:
            if (p.group=='upper_attachment' and q.group in ('upper','upper_attachment')) or (p.group=='fore_attachment' and q.group in ('fore','fore_attachment')):continue
            axial=abs(p.z-q.z)-p.half-q.half
            if q.group in ('primary1','primary2','motor1','motor2'):
                r=dict(status='PROVEN_PROXY' if axial>=3 else 'UNPROVEN',lower_mm=axial,sample_min_mm=None,samples=0)
            elif not ('fore' in p.group or 'fore' in q.group):
                g=clearance(p,q);r=dict(status='PROVEN_PROXY' if g>=3 else 'VIOLATION_SAMPLE',lower_mm=g,sample_min_mm=g,samples=1)
            else:
                def at(part,a):
                    if part.group=='fore_attachment':return box_proxy(next(b for b in boxes if b['name']==part.name),E,a)
                    if part.group=='fore':return next(k for k in candidate_parts(m,0,a,layout) if k.name==part.name)
                    return part
                moving=p if 'fore' in p.group else q
                r=certify(lambda a:clearance(at(p,a),at(q,a)),moving_radius(moving,(E,0)),axial)
            rows.append(dict(pair=p.name+' / '+q.name,**r))
    status='VIOLATION_SAMPLE' if any(x['status']=='VIOLATION_SAMPLE' for x in rows) else 'UNPROVEN' if any(x['status']=='UNPROVEN' for x in rows) else 'PROVEN_PROXY'
    old_lower=pair_lower_bounds(m,layout)[0]['lower_bound_mm']
    added_lower=min(x['lower_mm'] for x in rows)
    return dict(status=status,pairs=rows,added_pair_count=len(rows),
                old_pair_lower_mm=old_lower,added_stock_lower_mm=added_lower,
                combined_represented_lower_mm=min(old_lower,added_lower),
                old_hypothetical_debit_mm=1.,added_stock_hypothetical_debit_mm=0.,
                old_after_hypothetical_debit_mm=old_lower-1.)


def report(m,evidence_dir):
    if m != load_model(ROOT/'config/nominal.toml'):
        raise ValueError('integration concept requires locked nominal model')
    src,provenance=load_evidence(evidence_dir);out=[]
    for kind,key in CHOICES:
        c=next(r for r in src[kind]['cases'] if case_key(kind,r)==key)
        cat=next(b for b in src[kind]['catalogue'] if b['name']==key['bearing'])
        local,boxes,offset,root,hub=components(m,kind,c,cat);rows=retained(m)+local
        alt,a,b=model_from_rows(m,rows)
        bench=[]
        for p,T in ((m.duty.hd_payload,m.duty.hd_move_time),(m.duty.medium_payload,m.duty.medium_move_time)):
            v=1.875*math.pi/3/T; acc=10/math.sqrt(3)*math.pi/3/T**2
            moves={name:{**sample(alt,p,p,T,move),'sampled_distal_resultant_N':resultant_peak(alt,p,T,move)} for name,move in MOVES.items()}
            bench.append(dict(payload_kg=p,T_s=T,distal_box_bound_Nm=distal_box_bound(alt,p,v,acc,acc),moves=moves))
        f=max(x['sampled_distal_resultant_N'] for v in bench for x in v['moves'].values());proof=m.belts.remote_proof_reaction
        M=(proof*abs(root)+f*abs(offset-root))/1000
        if kind=='cantilever':
            spacing=c['spacing_mm'];r=cat['bore_mm']/2;ri=c['shaft_id_mm']/2
            ratio=cat['C0_N']/(proof/2+f*(offset+spacing/2)/spacing)
        else:
            z=c['ring_z_mm'];r=cat['d']/2;ri=r-3
            ratio=cat['C0_N']/(proof+f+2*(proof*abs(z)+f*abs(offset-z))/cat['dp'])
        stress=M*(r/1000)/(math.pi/4*(r**4-ri**4)*1e-12)/1e6
        parent=stable_id(kind,key)
        concept_key=dict(parent_id=parent,attachment_model='rectangular-stock-v1',bearing_mass_split_upper=.5,boxes=[dict(name=x['name'],owner=x['owner'],box_mm=x['box_mm']) for x in boxes])
        out.append(dict(concept_id='attachment-'+digest(concept_key),concept_key=concept_key,parent_id=parent,parent_source_sha256=provenance[kind]['canonical_snapshot_sha256'],design_key=key,
                        attachment_boxes=boxes,mass_ledger=rows,whole_arm_allocated_mass_kg=a[0]+b[0],upper_mass_com_I=a,fore_mass_com_I=b,
                        local_parent_mass_kg=c['subtotal_kg'],attachment_stock_mass_kg=sum(x['mass_kg'] for x in boxes),benchmarks=bench,
                        proof_plus_sampled_force_at_fore_lane_only=dict(peak_sampled_distal_force_N=f,root_bending_moment_Nm=M,ratio=ratio,unnotched_root_stress_MPa=stress),
                        clearance=gap_screen(m,boxes,offset),complete_machine_cost_JPY=None,physical_gates='OPEN'))
    return dict(status='ATTACHMENT_CONCEPT_ONLY_OPEN',comparison_contract=VERSION,guard_configuration=guard_configuration(m),candidates=out,
                limitations=['Three selected seed concepts, not full search or a Pareto front. Old annular allocations plus rectangular stock; holes, fasteners, actual mating geometry and real ownership omitted. Volume overlaps at intended interfaces not subtracted; mass is an allocation, not a CAD lower bound.',
                             'Only added box-vs-represented envelopes, excluding intended same-link attachments. No joint internal clearances or actual tooth/bridge/retention/insert interface validation. Envelope violation is not actual collision.',
                             'Planar mass properties use hypothesized split of bearing mass, existing retained allocations, unchanged nominal extra inertia. All distal resultant applied at fore lane for comparative root/ratio screen, not comprehensive actual loading. No strength, bridge stiffness, bond or fatigue acceptance.',
                             'No actual BOM, supplier or cost completion; all hardware gates OPEN.'])

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--evidence-dir',type=Path,default=ROOT/'results');ap.add_argument('--report',type=Path,default=ROOT/'results/cad_integrated_elbow.json');a=ap.parse_args()
    a.report.write_text(json.dumps(report(load_model(ROOT/'config/nominal.toml'),a.evidence_dir),separators=(',',':'))+'\n')
