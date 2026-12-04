"""Fail-closed same-run prepare -> screen output transfer (not a cache)."""
import argparse
import hashlib
import json
import os
import platform
import re
import stat
import shutil
import tempfile
import zipfile
from datetime import date
from pathlib import Path, PurePosixPath
from report_dag import execution_context, ReportDAG

SCHEMA='alba-same-run-handoff-v1'
PLAN='results/performance/dag-plan.json'
ENV='results/performance/environment.json'
VERIFIED='results/performance/same-run-handoff.json'


def require(ok,msg):
    if not ok: raise ValueError(msg)


def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()


def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def strict(data):
    def pairs(items):
        d=dict(items); require(len(d)==len(items),'duplicate JSON key'); return d
    def invalid(x): raise ValueError('nonfinite JSON')
    return json.loads(data,object_pairs_hook=pairs,parse_constant=invalid)


def output(name):
    p=PurePosixPath(name)
    return name.startswith('results/') or (len(p.parts)==2 and p.parts[0]=='cad' and p.suffix=='.scad')


def safe(name):
    p=PurePosixPath(name)
    require(type(name) is str and name and not p.is_absolute() and str(p)==name and not any(x in ('.','..') for x in p.parts) and not any(x in name for x in ('\\',':','\0')),'unsafe path')
    return p


def inventory(root):
    source=[]; outputs=[]
    for dirpath,dirs,files in os.walk(root,followlinks=False):
        d=Path(dirpath)
        for name in list(dirs)+files:
            p=d/name; s=p.lstat()
            if name in ('.git','__pycache__'):
                require(not stat.S_ISLNK(s.st_mode),'symlink excluded path');
                if name in dirs: dirs.remove(name)
                continue
            require(not stat.S_ISLNK(s.st_mode),'symlink: '+str(p))
            if stat.S_ISDIR(s.st_mode): continue
            require(stat.S_ISREG(s.st_mode),'nonregular file')
            rel=p.relative_to(root).as_posix(); safe(rel)
            row=dict(path=rel,size_bytes=s.st_size,sha256=sha(p))
            (outputs if output(rel) else source).append(row)
    return sorted(source,key=lambda r:r['path']),sorted(outputs,key=lambda r:r['path'])


def fingerprint(rows): return hashlib.sha256(canonical(rows)).hexdigest()


def external(root,p):
    p=Path(p).resolve(); require(not p.is_relative_to(root),'handoff paths must be outside checkout'); return p


def context(job):
    e=os.environ
    require(e.get('GITHUB_JOB')==job,'wrong current job')
    result=dict(checkout_head_sha=e.get('GITHUB_SHA'),requested_base_sha=e.get('ALBA_BASE_SHA'),github_run_id=e.get('GITHUB_RUN_ID'),github_run_attempt=e.get('GITHUB_RUN_ATTEMPT'),github_job=job,pr_head_sha=e.get('ALBA_PR_HEAD_SHA'))
    require(bool(re.fullmatch('[0-9a-f]{40}',result['checkout_head_sha'] or '')),'invalid checkout SHA')
    require(all(re.fullmatch('[0-9]+',result[k] or '') for k in ('github_run_id','github_run_attempt')),'invalid run identity')
    for k in ('requested_base_sha','pr_head_sha'): require(result[k] is not None and (result[k]=='' or re.fullmatch('[0-9a-f]{40}',result[k])),'invalid base/head')
    return result


def validate_context(root,producer,job):
    expected=context(job); graph=(root/'performance/report_dag.json').read_bytes()
    expected['graph_sha256']=hashlib.sha256(graph).hexdigest()
    require(execution_context(root,graph,expected['requested_base_sha'])==expected,'actual checkout context mismatch')
    expected['github_job']='prepare'
    require(producer==expected,'producer context mismatch')


def permitted_changes(root):
    graph=ReportDAG(strict((root/'performance/report_dag.json').read_bytes()))
    extra={'results/cad_drive_intake_traces.json','results/cad_drive_intake_traces_manifest.json',
           'results/cad_drive_intake_traces.csv.gz','results/cad_domestic_belt_screen.json',
           'results/cad_domestic_packaging.json','results/performance/dag-plan.json',
           'results/performance/environment.json','results/performance/steps.jsonl',
           'results/performance/pareto-smoke.json','results/performance/common-envelope-shadow.json'}
    extra.update(f'cad/domestic_{cid}_half{h}.scad' for cid in ('G-J1-530','G-J1-545') for h in ('16.5','22.0'))
    return set(graph.outputs)|extra,set(graph.verified)


def validate_changes(root,initial,files):
    allowed,verified=permitted_changes(root)
    before={r['path']:r for r in initial};after={r['path']:r for r in files}
    require(len(before)==len(initial) and len(after)==len(files),'duplicate output inventory')
    for name in set(before)|set(after):
        if before.get(name)==after.get(name):continue
        require(name not in verified,'verified input changed: '+name)
        require(name in allowed,'unexpected output change: '+name)
        require(name in after,'output deleted: '+name)


def validate_environment(env,producer):
    require(type(env) is dict and env.get('schema')=='alba-performance-environment-v1'
            and env.get('commit')==producer['checkout_head_sha']
            and env.get('github_run_id')==producer['github_run_id']
            and env.get('github_run_attempt')==producer['github_run_attempt']
            and env.get('github_head_sha')==(producer['pr_head_sha'] or None)
            and env.get('github_job')=='prepare'
            and isinstance(env.get('python'),str) and bool(env['python'])
            and isinstance(env.get('dependencies'),list) and bool(env['dependencies'])
            and isinstance(env.get('thread_environment'),dict),'invalid producer environment')


def baseline(root,path):
    root=Path(root).resolve(); path=external(root,path)
    source,outputs=inventory(root)
    producer=context('prepare');producer['graph_sha256']=sha(root/'performance/report_dag.json')
    validate_context(root,producer,'prepare')
    data=dict(schema=SCHEMA,producer_context=producer,immutable_source_sha256=fingerprint(source),source_files=source,initial_outputs=outputs)
    with path.open('xb') as f:f.write(canonical(data))
    return data


def pack(root,baseline_path,archive):
    root=Path(root).resolve(); archive=external(root,archive); baseline_path=external(root,baseline_path)
    b=strict(baseline_path.read_bytes()); source,files=inventory(root)
    require(b['schema']==SCHEMA and source==b['source_files'] and fingerprint(source)==b['immutable_source_sha256'],'immutable source changed')
    require(all(r['path']!=VERIFIED for r in files),'prior handoff evidence forbidden')
    plan=(root/PLAN).read_bytes(); parsed=strict(plan); producer=parsed['execution_context']; validate_context(root,producer,'prepare')
    require(b['producer_context']==producer,'baseline context mismatch')
    require(parsed.get('schema')=='alba-report-plan-v1' and parsed.get('execution_authorized') is False and parsed.get('full_workflow_required') is True and 'inventory' not in parsed,'invalid producer plan')
    validate_changes(root,b['initial_outputs'],files)
    as_of=parsed['as_of_utc']; require(date.fromisoformat(as_of).isoformat()==as_of,'invalid plan date')
    env=strict((root/ENV).read_bytes());validate_environment(env,producer)
    manifest=dict(schema=SCHEMA,producer_context=producer,consumer_job='screen',plan_sha256=hashlib.sha256(plan).hexdigest(),as_of_utc=as_of,immutable_source_sha256=fingerprint(source),files=files,initial_outputs=b['initial_outputs'],source_environment=env)
    manifest_bytes=canonical(manifest); manifest_sha=hashlib.sha256(manifest_bytes).hexdigest()
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
        z.writestr('manifest.json',manifest_bytes)
        for r in files: z.write(root/r['path'],r['path'])
    digest=sha(archive)
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'],'a',encoding='utf-8') as f: f.write('handoff_sha256='+digest+'\nhandoff_manifest_sha256='+manifest_sha+'\nas_of_utc='+as_of+'\npython_version='+platform.python_version()+'\n')
    print('handoff_sha256='+digest); return digest


def restore(root,archive,expected_sha):
    root=Path(root).resolve(); archive=external(root,archive)
    require(bool(re.fullmatch('[0-9a-f]{64}',expected_sha)) and sha(archive)==expected_sha,'archive hash mismatch')
    source,initial=inventory(root)
    with zipfile.ZipFile(archive) as z:
        infos=z.infolist(); names=[i.filename for i in infos]
        require(len(names)==len(set(names)) and 'manifest.json' in names,'duplicate or missing member')
        for i in infos:
            safe(i.filename); require(not i.is_dir() and stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG),'nonregular archive member')
        manifest_bytes=z.read('manifest.json'); m=strict(manifest_bytes); require(m['schema']==SCHEMA and m['consumer_job']=='screen','manifest schema/job')
        validate_context(root,m['producer_context'],'screen')
        require(fingerprint(source)==m['immutable_source_sha256'] and initial==m['initial_outputs'],'consumer checkout mismatch')
        files=m['files']; paths=[r['path'] for r in files]
        require(len(paths)==len(set(paths)) and set(names)==set(paths)|{'manifest.json'},'archive population mismatch')
        require(PLAN in paths and ENV in paths and VERIFIED not in paths,'missing or forbidden metadata')
        validate_changes(root,initial,files)
        validate_environment(m['source_environment'],m['producer_context'])
        with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
            stage=Path(tmp)
            for r in files:
                name=r['path']; safe(name); require(output(name),'non-output member')
                require(type(r['size_bytes']) is int and r['size_bytes']>=0 and z.getinfo(name).file_size==r['size_bytes'],'size mismatch')
                dest=stage/name; dest.parent.mkdir(parents=True,exist_ok=True)
                with z.open(name) as f,dest.open('xb') as out: shutil.copyfileobj(f,out)
                require(sha(dest)==r['sha256'],'member hash mismatch')
            plan=strict((stage/PLAN).read_bytes())
            require(sha(stage/PLAN)==m['plan_sha256'] and plan['execution_context']==m['producer_context'] and plan['as_of_utc']==m['as_of_utc'] and date.fromisoformat(m['as_of_utc']).isoformat()==m['as_of_utc'],'plan mismatch')
            require(plan.get('schema')=='alba-report-plan-v1' and plan.get('execution_authorized') is False and plan.get('full_workflow_required') is True and 'inventory' not in plan,'invalid transported plan')
            require(strict((stage/ENV).read_bytes())==m['source_environment'],'environment mismatch')
            # Full verified replacement, including deletion of initial outputs absent in producer.
            require(inventory(root)==(source,initial),'checkout changed during restore')
            for r in initial: (root/r['path']).unlink()
            for r in files:
                dest=root/r['path']; dest.parent.mkdir(parents=True,exist_ok=True); shutil.move(str(stage/r['path']),str(dest))
            require(inventory(root)==(source,files),'restored tree mismatch')
    (root/VERIFIED).write_bytes(manifest_bytes); return m


def main():
    p=argparse.ArgumentParser(); p.add_argument('mode',choices=('baseline','pack','restore')); p.add_argument('--root',type=Path,required=True); p.add_argument('--baseline',type=Path); p.add_argument('--archive',type=Path); p.add_argument('--expected-sha'); a=p.parse_args()
    if a.mode=='baseline': baseline(a.root,a.baseline)
    elif a.mode=='pack': pack(a.root,a.baseline,a.archive)
    else: restore(a.root,a.archive,a.expected_sha)


if __name__=='__main__': main()
