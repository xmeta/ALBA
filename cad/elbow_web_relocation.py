"""Exploratory axial web relocation and side-gap stock comparison.

No actual belt tooth/width tolerance, material allowable or connection proof.
"""
import argparse
from dataclasses import asdict,replace
from itertools import combinations
import json
import math
from pathlib import Path
from elbow_retention import ROOT,Annulus,interface
from elbow_adapter_relief import report as relief_report
from elbow_drive_interfaces import report as drive_report,manifest as drive_manifest,distance,span_interval,box_interval
from envelope import load_model
from refine_layout import CANDIDATES,candidate_parts
from evidence_contract import digest,_read

VERSION='alba-web-relocation-v2'
SIDE_DEBIT=.25
SIDE_TARGET=.50
WEB_TARGET=3.
# Move web inner axial face from -1.25 to +/-16, retaining 2.5 mm thickness.
WEB_NEAR=16.
MODES=('centered','positive','negative')
SIDE_GAPS=(0.,.75)

def row(a):
    return Annulus(**{k:a[k] for k in ('name','owner','ri','ro','z0','z1','density')})

def dist(a,b):return distance(asdict(a),asdict(b))['distance_mm']

def linked(a,b):
    x=interface(a,b)
    return x['status'] in ('AXIAL_FACE_CONTACT','RADIAL_SURFACE_CONTACT')

def reachable(edges,start):
    seen={start}
    while True:
        nxt=seen|{b for a,b in edges if a in seen}|{a for a,b in edges if b in seen}
        if nxt==seen:return seen
        seen=nxt

def evaluate(m,c,parent,seed,mode,side_gap):
    base=[row(a) for a in c['stations']]
    by={a.name:a for a in base}
    web=by['web'];rim=by['rim'];hub=by['hub']
    if mode=='positive':web=replace(web,z0=WEB_NEAR,z1=WEB_NEAR+2.5)
    elif mode=='negative':web=replace(web,z0=-WEB_NEAR-2.5,z1=-WEB_NEAR)
    elif mode!='centered':raise ValueError('unknown mode')
    if side_gap not in SIDE_GAPS:raise ValueError('unknown gap')
    # Continuous extended rim stock, including the added axial length.
    rim=replace(rim,z0=rim.z0-side_gap,z1=rim.z1+side_gap)
    solids=[a for a in base if a.name not in ('web','rim')]+[web,rim]
    wrap_spec=next(x for x in parent['new_drive_hypotheses'] if x['name']=='wrap_band')
    # Treat belt envelope separately; its actual moving material is unknown.
    wrap=Annulus('wrap_band','fore',wrap_spec['ri'],wrap_spec['ro'],wrap_spec['z0'],wrap_spec['z1'],None)
    flanges=[]
    for side,sign in (('negative',-1),('positive',1)):
        x=next(x for x in parent['new_drive_hypotheses'] if x['name']=='flange_'+side)
        flanges.append(Annulus(x['name'],'fore',x['ri'],x['ro'],x['z0']+sign*side_gap,x['z1']+sign*side_gap,2810.))
    solids+=flanges
    by={a.name:a for a in solids}
    pairs=[interface(a,b) for a,b in combinations(solids,2)]
    overlap=[p['pair'] for p in pairs if p['status']=='POSITIVE_VOLUME_OVERLAP']
    cross=[p['pair'] for p in pairs if {by[n].owner for n in p['pair']}=={'upper','fore'} and p['status']!='DISJOINT']
    # Only structural rotor solids participate in the hypothesized path;
    # neither bearing envelopes nor incidental belt contact may close it.
    names={'hub','web','rim','flange_negative','flange_positive','adapter','adapter_relief','adapter_body'}
    structural=[a for a in solids if a.name in names]
    edges=[(a.name,b.name) for a,b in combinations(structural,2) if linked(a,b)]
    seen=reachable(edges,'hub')
    E=m.arm.L1*1000
    ext=candidate_parts(m,0.,0.,CANDIDATES['reduced_chord_and_offset'])
    spans=[p for p in ext if p.group=='remote_span']
    web_gaps=[dict(span=p.name,distance_mm=distance(asdict(web),span_interval(p,E))['distance_mm']) for p in spans]
    side=[dict(flange=a.name,axial_gap_mm=max(a.z0-wrap.z1,wrap.z0-a.z1,0.),
               residual_mm=max(a.z0-wrap.z1,wrap.z0-a.z1,0.)-SIDE_DEBIT,
               target_margin_mm=max(a.z0-wrap.z1,wrap.z0-a.z1,0.)-SIDE_DEBIT-SIDE_TARGET,
               interface_status='BELT_WRAP_SIDE_GUIDE_OPEN',
               ideal_distance_mm=dist(a,wrap)) for a in flanges]
    # New flange stock and changed web/rim vs all old external parts,
    # retaining old coarse elbow flange as a separately unresolved proxy.
    outside=[]
    for a in (web,rim,*flanges):
        for p in ext:
            if p.group in ('primary1','primary2','motor1','motor2'):
                d=max(a.z0-(p.z+p.half),(p.z-p.half)-a.z1,0.)
                method='axial_lower_bound'
            elif p.group in ('upper','fore','remote_end','remote_span'):
                d=distance(asdict(a),span_interval(p,E))['distance_mm'];method='ideal_distance'
            else:raise ValueError('unknown external motion')
            relation='coarse_elbow_envelope_open' if p.name=='remote_elbow_flange' else ('possible_drive_engagement_open' if a.name=='rim' and p.group=='remote_span' else 'separation_required')
            outside.append(dict(pair=[a.name,p.name],method=method,value_mm=d,relation=relation,
                                gap_at_least_3mm=d>=WEB_TARGET))
        for box in seed['attachment_boxes']:
            d=distance(asdict(a),box_interval(box,E))['distance_mm']
            outside.append(dict(pair=[a.name,box['name']],method='ideal_distance',value_mm=d,
                                relation='separation_required',gap_at_least_3mm=d>=WEB_TARGET))
    entry=[]
    for a in flanges:
        for p in spans:
            x=distance(asdict(a),span_interval(p,E))
            entry.append(dict(pair=[a.name,p.name],**x,external_target_mm=WEB_TARGET,
                external_target_margin_mm=x['distance_mm']-WEB_TARGET,
                hypothetical_axial_residual_mm=x['axial_gap_mm']-SIDE_DEBIT,
                hypothetical_side_target_margin_mm=x['axial_gap_mm']-SIDE_DEBIT-SIDE_TARGET,
                status='BELT_ENTRY_INTERFACE_OPEN',
                unresolved_reason='actual belt lateral tracking, entry geometry and guide clearance not established'))
    key=dict(parent_relief_id=c['relief_id'],mode=mode,side_gap_mm=side_gap,web_near_mm=WEB_NEAR,
             side_debit_mm=SIDE_DEBIT,side_target_mm=SIDE_TARGET,web_target_mm=WEB_TARGET,version=VERSION)
    # Local filters only; external findings remain independently OPEN.
    flags=dict(web_span_gap=min(x['distance_mm'] for x in web_gaps)>=WEB_TARGET,
               web_wrap_gap=dist(web,wrap)>=WEB_TARGET,
               side_gap=all(x['residual_mm']>=SIDE_TARGET for x in side),
               path_to_rim='rim' in seen,path_to_web='web' in seen,
               no_solid_overlap=not overlap,no_cross_owner_contact=not cross)
    # Flanges are new, no flange mass was included in the parent ledger.
    delta=rim.mass()-next(a for a in base if a.name=='rim').mass()+sum(a.mass() for a in flanges)
    return dict(case_id='web-'+digest(key),design_key=key,bearing=c['bearing'],adapter_mode=c['mode'],
                stations=[asdict(a) for a in solids],wrap=asdict(wrap),solid_interfaces=pairs,
                positive_overlap_pairs=overlap,cross_owner_contact_pairs=cross,
                structural_edges=edges,reachable_from_hub=sorted(seen),
                web_span_gaps=web_gaps,web_wrap_gap_mm=dist(web,wrap),belt_side_gaps=side,belt_entry_interfaces=entry,
                local_pass_includes_external_clearance=False,
                wrap_vs_solids=[dict(station=a.name,distance_mm=dist(wrap,a),
                    contact=interface(wrap,a)) for a in solids],
                external_checks=outside,local_filters=flags,passes_local_sensitivity=all(flags.values()),
                added_rim_and_flange_stock_kg=delta,physical_gates='OPEN')

def report(evidence_dir):
    drive=drive_report(evidence_dir);rel=relief_report(evidence_dir)
    by={x['relief_id']:x for x in rel['cases']}
    seeds={x['concept_id']:x for x in _read(ROOT/'results/cad_integrated_elbow.json')['candidates']}
    m=load_model(ROOT/'config/nominal.toml')
    cases=[evaluate(m,by[p['relief_id']],p,seeds[by[p['relief_id']]['design_key']['parent_concept_id']],mode,g)
           for p in drive['cases'] for mode in MODES for g in SIDE_GAPS]
    return dict(study_version=VERSION,status='WEB_RELOCATION_HYPOTHESIS_ONLY_OPEN',
                parent_manifest=drive_manifest(drive),cases=cases,
                limitations=['All shapes are ideal annular stock and belt envelopes; no tooth profiles or actual flange width.',
                             'Graph connectivity means positive-area ideal face/radial contact only; not fastening or verified load transfer.',
                             'Side debit/target and web gap are hypothetical, not manufacturing clearance specifications.',
                             'Local filters do not establish external clearance, bearing fit or stiffness; all original unresolved pairs remain OPEN.',
                             'Additional solid stock is not booked into integrated mass or performance. No physical release.'])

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
