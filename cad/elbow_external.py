"""External envelope screen for all four connected relief variants.

A full disk enclosing each annulus is deliberately conservative. Failure
of an enclosing proxy is not proof of actual interference.
"""
import argparse
import json
import math
from pathlib import Path
from envelope import ROOT,load_model,Part,clearance
from refine_layout import CANDIDATES,candidate_parts
from integrated_elbow import box_proxy
from elbow_adapter_relief import report as relief_report,manifest as relief_manifest
from evidence_contract import digest,_read

VERSION='alba-relief-external-envelope-v2'
TARGET_MM=3.
FIXED={'primary1','primary2','motor1','motor2'}
ROTATION_INVARIANT={'upper','fore','remote_end','remote_span','upper_attachment','fore_attachment'}

def disk(a,E):
    return Part(a['name'],'annular_'+a['owner'],(E,0.),(E,0.),a['ro'],
                (a['z0']+a['z1'])/2,(a['z1']-a['z0'])/2)

def pair_screen(a,q):
    axial=abs(a.z-q.z)-a.half-q.half
    if q.group in FIXED:
        # Across all shoulder angles only invariant axial lower bound.
        lower=max(0.,axial)
        method='invariant_axial_only'
        semantics='nonnegative_distance_lower_bound'
    elif q.group in ROTATION_INVARIANT:
        # Both centres/axes either co-rotate or rotate around the circular
        # annulus centre. Radial gap is invariant over both joint angles.
        lower=clearance(a,q)
        method='rotation_invariant_disk_capsule'
        semantics='signed_enclosing_proxy_gap'
    else:
        raise ValueError('unclassified external motion group: '+q.group)
    # The filled elbow flange intentionally encloses the coaxial assembly;
    # no internal bore or contact inference is possible from it.
    scope='COARSE_ELBOW_DRIVE_ENVELOPE' if q.name=='remote_elbow_flange' else 'EXTERNAL_PROXY'
    return dict(pair=[a.name,q.name],method=method,scope=scope,
                lower_mm=lower,lower_semantics=semantics,status='PROXY_GAP_AT_LEAST_3MM' if lower>=TARGET_MM else 'NOT_ESTABLISHED')

def evaluate(m,c,seed):
    if c['bearing']!=seed['design_key']['bearing'] or c['design_key']['parent_concept_id']!=seed['concept_id']:
        raise ValueError('parent mismatch')
    E=m.arm.L1*1000
    layout=CANDIDATES['reduced_chord_and_offset']
    old=candidate_parts(m,0.,0.,layout)
    boxes=[box_proxy(b,E) for b in seed['attachment_boxes']]
    external=old+boxes
    rows=[pair_screen(disk(a,E),q) for a in c['stations'] for q in external]
    # No exclusions, even intended/possible interfaces are explicitly listed.
    return dict(relief_id=c['relief_id'],bearing=c['bearing'],mode=c['mode'],
                station_names=[a['name'] for a in c['stations']],
                external_names=[q.name for q in external],pairs=rows,
                pair_count=len(rows),
                unresolved_count=sum(p['status']=='NOT_ESTABLISHED' for p in rows),
                unresolved_pairs=[p['pair'] for p in rows if p['status']=='NOT_ESTABLISHED'],
                status='EXTERNAL_PROXY_ONLY_OPEN',physical_gates='OPEN')

def report(evidence_dir):
    parent=relief_report(evidence_dir)
    # relief_report already validates incoming and independently rebuilt
    # integrated parent against this tracked snapshot.
    integrated=_read(ROOT/'results/cad_integrated_elbow.json')
    seeds={x['concept_id']:x for x in integrated['candidates']}
    m=load_model(ROOT/'config/nominal.toml')
    cases=[evaluate(m,c,seeds[c['design_key']['parent_concept_id']])
           for c in parent['cases'] if c['mode'] in ('through_bore','local_counterbore')]
    if len(cases)!=4:raise ValueError('unexpected relief population')
    return dict(study_version=VERSION,status='EXTERNAL_PROXY_ONLY_OPEN',
                parent_manifest=relief_manifest(parent),integrated_parent_sha256=digest(integrated),
                threshold_mm=TARGET_MM,cases=cases,
                limitations=['Full outer disk envelopes omit annular bores; negative/zero or insufficient bounds do not establish real interference.',
                             'Includes all existing 18 proxy parts and four attachment boxes, even potential intended interfaces. No contact approvals or exclusions.',
                             'Fixed motors/primary drive: axial-only bound. Other disk/capsule pairs invariant under elbow/shoulder rotation in this model.',
                             'No actual tooth/flange, wiring, fasteners, tolerance, deformation, full assembly or release proof.'])

def manifest(r):
    return dict(study_version=VERSION,parent_report_sha256=r['parent_manifest']['canonical_report_sha256'],
                integrated_parent_sha256=r['integrated_parent_sha256'],canonical_report_sha256=digest(r))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence-dir',type=Path,default=ROOT/'results')
    p.add_argument('--report',type=Path,required=True)
    p.add_argument('--manifest',type=Path,required=True)
    a=p.parse_args();r=report(a.evidence_dir)
    a.report.write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
    a.manifest.write_text(json.dumps(manifest(r),indent=2,allow_nan=False)+'\n')
