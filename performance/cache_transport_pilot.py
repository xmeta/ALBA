"""Qualification of CAS transport with a freshly audited real report.

No computational report is skipped. A fresh output SHA is the independent
oracle for this pilot, not a validation strategy for cross-HEAD reuse.
"""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import time

from content_cache import ContentCache,cache_key,canonical,digest_bytes,file_sha256
from profile_step import ROOT,environment

PARENTS=('cad_integrated_link_allocations.json','cad_evidence_mass_tip.json',
         'cad_webbed_spur_reference.json','cad_positive_offset_spur.json',
         'cad_supported_spur_allocation.json')
SCHEMA='alba-monolithic-output-v1'

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    results=ROOT/'results';fresh=results/'cad_monolithic_output_reference.json'
    expected=file_sha256(fresh)
    # Deliberately broad tracked source scope for this transport pilot.
    # No claim that this establishes the complete execution dependency DAG.
    files=subprocess.check_output(['git','ls-files','-z','--','cad','optimization','simulation','performance','config','bom'],cwd=ROOT).decode().split('\0')
    sources={name:file_sha256(ROOT/name) for name in files if name}
    inputs={f'results/{name}':file_sha256(results/name) for name in PARENTS}
    context=dict(node='monolithic-output-transport-pilot',algorithm_version='fresh-audited-v1',
        output_schema=SCHEMA,source_hashes=sources,input_hashes=inputs,dependency_keys={},
        environment_sha256=digest_bytes(canonical(environment(ROOT))),
        numerical_settings={'exact_fresh_output_sha256':expected,'audit_stop_reuse':True},as_of_utc=None)
    key=cache_key(**context)
    events=[];calls=0
    def generate():
        nonlocal calls
        calls+=1
        return fresh.read_bytes()
    def validate(payload):
        if digest_bytes(payload)!=expected:return False
        obj=json.loads(payload)
        return (obj['study_version']==SCHEMA and obj['candidate_count']==864
                and obj['stop_count']==165888 and len(obj['candidates'])==864
                and obj['physical_gates']=='OPEN' and obj['hardware_motion_authorized'] is False
                and obj['actual_qualified_ids']==[])
    with tempfile.TemporaryDirectory(prefix='alba-cas-pilot-') as tmp:
        store=ContentCache(Path(tmp)/'cache')
        for label in ('cold','warm','corrupt','disabled'):
            if label=='corrupt':
                with store.path(key).open('r+b') as f:
                    f.seek(-1,2);f.write(b'X')
            t=time.perf_counter()
            payload,event=store.get_or_generate(key,generate,validate,reuse=label!='disabled')
            event.update(case=label,transport_wall_seconds=time.perf_counter()-t)
            store.materialize(Path(tmp)/'restored.json',payload)
            if file_sha256(Path(tmp)/'restored.json')!=expected:raise ValueError('restored report mismatch')
            events.append(event)
    if [x['status'] for x in events]!=['generated','hit','generated','generated'] or calls!=3 or events[2]['reason']!='invalid_or_unreadable':
        raise ValueError('unexpected transport behavior')
    report=dict(schema='alba-cas-transport-pilot-v1',source_report_sha256=expected,
        key_context=context,events=events,generation_calls=calls,
        full_report_computation_skipped=False,cache_provenance_authenticated=False,
        physical_gates='OPEN',hardware_motion_authorized=False)
    a.report.parent.mkdir(parents=True,exist_ok=True)
    a.report.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print('CAS transport pilot:',json.dumps(dict(cases=[x['case'] for x in events],statuses=[x['status'] for x in events],payload_bytes=events[0]['payload_bytes'],generation_calls=calls)))

if __name__=='__main__':main()
