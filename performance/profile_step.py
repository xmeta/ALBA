"""Linux/WSL step profiler; preserves child exit status and streams output.

No dependency beyond Python stdlib, bash and GNU time. Peak RSS is the
largest process RSS reported by GNU time, NOT concurrent tree memory.
"""
import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
THREAD_VARS=('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','RAYON_NUM_THREADS')
PATTERNS=('results/cad_*.json','results/cad_drive_intake_traces.csv.gz',
          'results/pareto_exploration.json','results/pareto_cost_evidence.json','cad/*.scad')

def capture(args,cwd):
    try:return subprocess.check_output(args,cwd=cwd,text=True,stderr=subprocess.DEVNULL).strip()
    except (OSError,subprocess.CalledProcessError):return None

def snapshot(root):
    out={}
    for pattern in PATTERNS:
        for path in root.glob(pattern):
            if path.is_file():
                s=path.stat()
                out[str(path.relative_to(root))]=(s.st_size,s.st_mtime_ns)
    return out

def environment(root):
    cpu=None
    try:
        for line in Path('/proc/cpuinfo').read_text().splitlines():
            if line.startswith('model name'):
                cpu=line.split(':',1)[1].strip();break
    except OSError:pass
    return dict(schema='alba-performance-environment-v1',
        commit=capture(['git','rev-parse','HEAD'],root),
        tracked_worktree_status=capture(['git','status','--porcelain','--untracked-files=no'],root),
        github_head_sha=os.environ.get('ALBA_PR_HEAD_SHA') or None,
        github_run_id=os.environ.get('GITHUB_RUN_ID'),github_run_attempt=os.environ.get('GITHUB_RUN_ATTEMPT'),
        github_job=os.environ.get('GITHUB_JOB'),
        runner_os=os.environ.get('RUNNER_OS'),runner_arch=os.environ.get('RUNNER_ARCH'),
        image_os=os.environ.get('ImageOS'),image_version=os.environ.get('ImageVersion'),
        platform=platform.platform(),machine=platform.machine(),cpu_model=cpu,logical_cpus=os.cpu_count(),
        affinity_cpus=len(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else None,
        python=sys.version,python_executable=sys.executable,rustc=capture(['rustc','--version'],root),
        dependencies=sorted([dict(name=d.metadata['Name'],version=d.version) for d in importlib.metadata.distributions() if d.metadata['Name']],key=lambda d:d['name'].lower()),
        thread_environment={v:os.environ.get(v) for v in THREAD_VARS},
        cache_policy='no explicit report cache; OS filesystem and package caches uncontrolled')

def append_record(dest,row):
    dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open('a',encoding='utf-8') as f:
        f.write(json.dumps(row,sort_keys=True,allow_nan=False)+'\n')

def read_handoff_environment(path,expected_sha):
    raw=path.read_bytes()
    if not isinstance(expected_sha,str) or hashlib.sha256(raw).hexdigest()!=expected_sha:
        raise ValueError('handoff environment manifest digest mismatch')
    m=json.loads(raw)
    if m.get('schema')!='alba-same-run-handoff-v1' or m.get('consumer_job')!='screen':
        raise ValueError('invalid handoff environment schema')
    e=m['source_environment']
    if e.get('schema')!='alba-performance-environment-v1' or e.get('github_job')!='prepare':
        raise ValueError('invalid producer environment')
    return e

def dependency_constraints(e):
    rows=e['dependencies'];seen=set();lines=[]
    for row in rows:
        name,version=row['name'],row['version']
        key=re.sub(r'[-_.]+','-',name).lower()
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*',name) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.+!_-]*',version) or key in seen:
            raise ValueError('invalid or duplicate dependency identity')
        seen.add(key);lines.append(f'{name}=={version}')
    if 'numpy' not in seen:raise ValueError('producer numpy missing')
    return '\n'.join(lines)+'\n'

def verify_environment_handoff(producer,consumer):
    if producer.get('github_job')!='prepare' or consumer.get('github_job')!='screen':
        raise ValueError('wrong environment stage')
    for k in ('commit','github_head_sha','github_run_id','github_run_attempt','runner_os','runner_arch','python','dependencies','thread_environment'):
        if k not in producer or k not in consumer or producer[k]!=consumer[k]:
            raise ValueError('environment handoff mismatch: '+k)
    if not producer['commit'] or not producer['github_run_id'] or not producer['github_run_attempt']:
        raise ValueError('missing environment identity')
    dependency_constraints(producer)

def run_step(script,root,dest):
    # The script is exactly the runner-generated script. Same fail-fast bash
    # invocation as GitHub's explicit bash shell, not shell=True/eval.
    commands=script.read_text(encoding='utf-8')
    before=snapshot(root)
    start=time.perf_counter()
    with tempfile.TemporaryDirectory(prefix='alba-time-') as tmp:
        timing=Path(tmp)/'time.tsv'
        proc=subprocess.run(['/usr/bin/time','-q','-o',str(timing),'-f','%U\t%S\t%M',
            'bash','--noprofile','--norc','-e','-o','pipefail',str(script.resolve())],cwd=root)
        wall=time.perf_counter()-start
        cpu_user=cpu_sys=rss=None
        try:
            user,system,peak=timing.read_text().strip().split('\t')
            cpu_user=float(user);cpu_sys=float(system);rss=int(peak)
        except (OSError,ValueError):pass
    after=snapshot(root)
    changed=[dict(path=k,size_bytes=after[k][0]) for k in sorted(after) if before.get(k)!=after[k]]
    rc=proc.returncode if proc.returncode>=0 else 128-proc.returncode
    row=dict(schema='alba-performance-step-v1',commands=commands,exit_code=rc,
        github_job=os.environ.get('GITHUB_JOB'),github_run_id=os.environ.get('GITHUB_RUN_ID'),github_run_attempt=os.environ.get('GITHUB_RUN_ATTEMPT'),
        wall_seconds=wall,cpu_user_seconds=cpu_user,cpu_system_seconds=cpu_sys,
        peak_single_process_rss_kib=rss,observed_output_files=changed,
        observed_output_bytes=sum(x['size_bytes'] for x in changed),
        artifact_input_bytes=sum(s[0] for s in after.values()))
    append_record(dest,row)
    print(f'ALBA profile: {wall:.3f}s wall, {cpu_user}s user, {cpu_sys}s sys, {rss} KiB peak RSS, exit {rc}',flush=True)
    return rc

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=('step','environment','inventory','handoff-constraints'))
    p.add_argument('script',nargs='?',type=Path)
    p.add_argument('--root',type=Path,default=ROOT)
    p.add_argument('--output-dir',type=Path,default=None)
    p.add_argument('--handoff-manifest',type=Path)
    p.add_argument('--handoff-manifest-sha256')
    a=p.parse_args();root=a.root.resolve();out=a.output_dir or root/'results/performance'
    out.mkdir(parents=True,exist_ok=True)
    if (a.handoff_manifest is None)!=(a.handoff_manifest_sha256 is None) or (a.handoff_manifest is not None and a.mode not in ('environment','handoff-constraints')):
        p.error('handoff environment requires both manifest and digest')
    prior=read_handoff_environment(a.handoff_manifest,a.handoff_manifest_sha256) if a.handoff_manifest else None
    if a.mode=='handoff-constraints':
        if prior is None or a.script is not None or a.output_dir is None:p.error('handoff-constraints requires manifest, digest and output directory')
        with (out/'constraints.txt').open('x',encoding='utf-8') as f:f.write(dependency_constraints(prior))
        return 0
    if a.mode=='step':
        if a.script is None:p.error('step requires script')
        return run_step(a.script,root,out/'steps.jsonl')
    if a.script is not None:p.error('script only applies to step')
    if a.mode=='environment':
        value=environment(root)
        if prior is not None:
            if out.resolve()!=(root/'results/performance/screen').resolve():p.error('consumer environment must use separate screen directory')
            verify_environment_handoff(prior,value)
    else:
        files=[dict(path=k,size_bytes=v[0]) for k,v in sorted(snapshot(root).items())]
        value=dict(schema='alba-artifact-inventory-v1',files=files,uncompressed_bytes=sum(v['size_bytes'] for v in files),
            scope='existing packaging artifact inputs; profile metadata excluded; actual compression/upload metrics from Actions logs')
    (out/(a.mode+'.json')).write_text(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n',encoding='utf-8')
    return 0

if __name__=='__main__':sys.exit(main())
