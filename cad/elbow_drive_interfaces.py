"""Refine unresolved external envelopes using radial/axial interval geometry.
These are ideal solid hypotheses, not pulley teeth, belt or assembly CAD.
"""
import argparse
import json
import math
from itertools import combinations
from elbow_retention import Annulus,interface
from pathlib import Path
from envelope import ROOT,load_model,point_seg
from refine_layout import CANDIDATES,candidate_parts
from elbow_external import report as external_report,manifest as external_manifest
from elbow_adapter_relief import report as relief_report
from evidence_contract import digest,_read

VERSION='alba-elbow-drive-interfaces-v2'
TARGET=3.

def interval_gap(a,b):
    return max(a[0]-b[1],b[0]-a[1],0.)

def radial_axial(a):
    return (a['ri'],a['ro']),(a['z0'],a['z1'])

def distance(a,b):
    """Distance for full coaxial annulus vs a connected extruded footprint.
    Its attainable radial interval is continuous. Nonnegative distance:
    contact and penetration are NOT distinguished here.
    """
    ar,az=radial_axial(a);br,bz=radial_axial(b)
    dr=interval_gap(ar,br);dz=interval_gap(az,bz)
    return dict(radial_gap_mm=dr,axial_gap_mm=dz,distance_mm=math.hypot(dr,dz))

def span_interval(p,E):
    c=(E,0.)
    return dict(ri=max(0.,point_seg(c,p.a,p.b)-p.r),
                ro=max(math.dist(c,p.a),math.dist(c,p.b))+p.r,
                z0=p.z-p.half,z1=p.z+p.half)

def box_interval(box,E):
    x0,x1,y0,y1,z0,z1=box['box_mm']
    if box['owner']=='upper':x0-=E;x1-=E
    elif box['owner']!='fore':raise ValueError('unknown box owner')
    nearest=lambda lo,hi:max(lo,-hi,0.)
    return dict(ri=math.hypot(nearest(x0,x1),nearest(y0,y1)),
                ro=max(math.hypot(x,y) for x in (x0,x1) for y in (y0,y1)),z0=z0,z1=z1)

def drive_parts(m):
    pitch=m.belts.remote_teeth*m.belts.pitch*1000/(2*math.pi)
    t=m.geometry.remote_belt_radial_thickness*1000
    half=m.belts.remote_width*500
    # Full-circumference wrap is conservative angular coverage of the old
    # pitch-line radial band. Flanges are illustrative stock rings using
    # the old +4 mm axial/+max(3,t) radial envelope. No vendor tooth data.
    outer=pitch+max(3.,t)
    return [dict(name='wrap_band',owner='belt',ri=pitch-t,ro=pitch+t,z0=-half,z1=half),
            dict(name='flange_negative',owner='fore',ri=31.,ro=outer,z0=-half-4,z1=-half),
            dict(name='flange_positive',owner='fore',ri=31.,ro=outer,z0=half,z1=half+4)]

def classify(a,b,relation):
    x=distance(a,b)
    # An intended relation is a hypothesis, never an exemption or approval.
    if relation=='possible_drive_engagement':status='DRIVE_INTERFACE_OPEN'
    elif relation=='possible_structural_join':status='STRUCTURAL_INTERFACE_OPEN'
    elif x['distance_mm']>=TARGET:status='IDEAL_GAP_AT_LEAST_3MM'
    else:status='IDEAL_GAP_BELOW_3MM_OPEN'
    return dict(target=b['name'],relation=relation,distance_semantics='ideal_nonnegative_distance',**x,status=status)

def evaluate(m,c,old,seed):
    if old['relief_id']!=c['relief_id'] or c['design_key']['parent_concept_id']!=seed['concept_id']:
        raise ValueError('parent mismatch')
    E=m.arm.L1*1000
    stations={a['name']:a for a in c['stations']}
    external={p.name:p for p in candidate_parts(m,0.,0.,CANDIDATES['reduced_chord_and_offset'])}
    boxes={b['name']:b for b in seed['attachment_boxes']}
    new=drive_parts(m);rows=[]
    for a_name,b_name in old['unresolved_pairs']:
        a=stations[a_name];comparisons=[]
        if b_name=='remote_elbow_flange':
            # hub/web/rim are already in the station population and checked
            # internally by the parent; do not model duplicate solid bodies.
            for b in new:
                if b['name']=='wrap_band' and a_name=='rim':relation='possible_drive_engagement'
                elif b['name'].startswith('flange_') and a_name=='rim':relation='possible_structural_join'
                else:relation='separation_required'
                comparisons.append(classify(a,b,relation))
            coverage='REPLACEMENT_HYPOTHESIS_NOT_EQUIVALENT'
        elif b_name in ('remote_span-1','remote_span1'):
            b={'name':b_name,**span_interval(external[b_name],E)}
            comparisons.append(classify(a,b,'possible_drive_engagement' if a_name=='rim' else 'separation_required'))
            coverage='SAME_CAPSULE_EXACT_RADIAL_INTERVAL'
        elif b_name in boxes:
            b={'name':b_name,**box_interval(boxes[b_name],E)}
            relation='possible_structural_join' if ((a_name=='shaft' and b_name=='upper_bridge') or
                (a_name in ('adapter','adapter_body') and b_name=='fore_bridge')) else 'separation_required'
            comparisons.append(classify(a,b,relation))
            coverage='RECTANGULAR_STOCK_EXACT_RADIAL_INTERVAL'
        else:raise ValueError('unclassified unresolved pair')
        rows.append(dict(prior_pair=[a_name,b_name],coverage=coverage,comparisons=comparisons))
    # Also check new flange/wrap hypotheses against EVERY non-elbow external
    # proxy, not just the old unresolved subset. Fixed parts use axial bound.
    external_new=[]
    for a in new:
        for name,p in external.items():
            if name=='remote_elbow_flange':continue
            if p.group in {'primary1','primary2','motor1','motor2'}:
                d=interval_gap((a['z0'],a['z1']),(p.z-p.half,p.z+p.half))
                external_new.append(dict(pair=[a['name'],name],method='axial_only',distance_lower_mm=d,
                                         relation='separation_required',distance_semantics='nonnegative_axial_lower_bound',
                                         status='IDEAL_GAP_AT_LEAST_3MM' if d>=TARGET else 'IDEAL_GAP_BELOW_3MM_OPEN'))
            elif p.group in {'upper','fore','remote_end','remote_span'}:
                b={'name':name,**span_interval(p,E)}
                relation='possible_drive_engagement' if a['name']=='wrap_band' and p.group=='remote_span' else 'separation_required'
                external_new.append(dict(pair=[a['name'],name],method='radial_interval',**classify(a,b,relation)))
            else:raise ValueError('unknown external motion')
        for name,box in boxes.items():
            b={'name':name,**box_interval(box,E)}
            external_new.append(dict(pair=[a['name'],name],method='rectangular_interval',**classify(a,b,'separation_required')))
    internal=[]
    for a,b in combinations(new,2):
        ann=lambda x:Annulus(x['name'],'fore',x['ri'],x['ro'],x['z0'],x['z1'],None)
        # Annulus owner is immaterial to the interval intersection.
        relation='possible_belt_side_guide' if a['name']=='wrap_band' else 'separation_required'
        x=interface(ann(a),ann(b))
        x['contact_status']=x.pop('status')
        internal.append(dict(**x,**distance(a,b),relation=relation,
            status='BELT_SIDE_GUIDE_OPEN' if relation=='possible_belt_side_guide' else
                   ('IDEAL_GAP_AT_LEAST_3MM' if distance(a,b)['distance_mm']>=TARGET else 'IDEAL_GAP_BELOW_3MM_OPEN')))
    return dict(relief_id=c['relief_id'],bearing=c['bearing'],mode=c['mode'],
                original_unresolved_count=old['unresolved_count'],refinements=rows,
                new_drive_hypotheses=new,new_vs_external=external_new,new_internal_pairs=internal,
                prior_internal_pulley_stations=['hub','web','rim'],
                status='DRIVE_INTERFACE_HYPOTHESIS_ONLY_OPEN',physical_gates='OPEN')

def report(evidence_dir):
    ext=external_report(evidence_dir);rel=relief_report(evidence_dir)
    seeds={x['concept_id']:x for x in _read(ROOT/'results/cad_integrated_elbow.json')['candidates']}
    by={x['relief_id']:x for x in rel['cases']}
    m=load_model(ROOT/'config/nominal.toml')
    cases=[evaluate(m,by[x['relief_id']],x,seeds[by[x['relief_id']]['design_key']['parent_concept_id']]) for x in ext['cases']]
    return dict(study_version=VERSION,status='DRIVE_INTERFACE_HYPOTHESIS_ONLY_OPEN',
                parent_manifest=external_manifest(ext),threshold_mm=TARGET,cases=cases,
                limitations=['No old unresolved pair is retired. Replacement flange/wrap hypotheses are not verified supersets of real parts.',
                             'Exact nonnegative distance for ideal coaxial annulus and connected capsule/box footprint; zero includes contact and overlap.',
                             'Full wrap and flange stock hypotheses are not teeth, belt manufacturer geometry or proof of load transfer.',
                             'Potential drive and structural interfaces stay OPEN even with positive gap; no physical release or mass update.'])

def manifest(r):
    return dict(study_version=VERSION,parent_report_sha256=r['parent_manifest']['canonical_report_sha256'],canonical_report_sha256=digest(r))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence-dir',type=Path,default=ROOT/'results')
    p.add_argument('--report',type=Path,required=True)
    p.add_argument('--manifest',type=Path,required=True)
    a=p.parse_args();r=report(a.evidence_dir)
    a.report.write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
    a.manifest.write_text(json.dumps(manifest(r),indent=2,allow_nan=False)+'\n')
