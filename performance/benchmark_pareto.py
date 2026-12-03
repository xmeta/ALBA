"""Reproducible exact Pareto witness benchmarks, isolated worker per repeat.

The scalar baseline is the pre-#105 pair enumeration. No engineering
ranking across uncertainty groups. No 100k full witness allocation.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import resource
import statistics
import subprocess
import sys
import tempfile
import time
from profile_step import ROOT,environment
sys.path.insert(0,str(ROOT/'optimization'))
from pareto import dominates,_dominance_witnesses

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def sha(value):return hashlib.sha256(canonical(value)).hexdigest()

def synthetic(n,m,shape,seed):
    rng=random.Random(seed)
    obj={f'objective_{j}':('min' if j%2==0 else 'max') for j in range(m)}
    cases=[]
    for i in range(n):
        if shape=='random':v=[rng.randrange(1000000) for _ in obj]
        elif shape=='dense':v=[i//4 if d=='min' else -i//4 for d in obj.values()]
        elif shape=='front':v=[i if j==0 or d=='max' else -i for j,d in enumerate(obj.values())]
        else:raise ValueError('shape')
        cases.append(dict(id=f'case-{i:07d}',metrics=dict(zip(obj,v))))
    return dict(label=f'synthetic-{n}x{m}-{shape}',objectives=obj,candidates=cases,expected=None)

def actual(evidence):
    specs=(('cad_supported_spur_allocation.json',3456),('cad_monolithic_output_reference.json',864),('cad_hybrid_split_dowel.json',1728))
    for file,count in specs:
        raw=(evidence/file).read_bytes();r=json.loads(raw);all_rows=r['candidates']
        by={x['id']:x for x in all_rows}
        if len(by)!=count or len(all_rows)!=count:raise ValueError('source population '+file)
        for p in r['profiles']:
            ranking=p['ranking'];ids=p['candidate_ids'];obj=p['profile']['objectives']
            if len(ids)!=len(set(ids)) or not set(ids)<=set(by):raise ValueError('source identities')
            excluded={x['id'] for x in ranking['excluded']}
            eligible=[dict(id=i,metrics={k:by[i]['metrics'][k] for k in obj}) for i in ids if i not in excluded]
            if len(eligible)!=ranking['eligible_count']:raise ValueError('eligible population')
            expected={i:ranking['dominated_by'].get(i,[]) for i in sorted(x['id'] for x in eligible)}
            if sorted(i for i,v in expected.items() if not v)!=ranking['conditional_front_ids']:raise ValueError('stored front')
            yield dict(label=file+':'+p['profile']['id'],source_file_sha256=hashlib.sha256(raw).hexdigest(),
                objectives=obj,candidates=eligible,expected=sha(expected))

def worker(fixture,backend):
    data=json.loads(fixture.read_text());cases=data['candidates'];obj=data['objectives']
    start=time.perf_counter();cpu=time.process_time()
    if backend=='scalar':
        result={c['id']:sorted(b['id'] for b in cases if b['id']!=c['id'] and dominates(b['metrics'],c['metrics'],obj)) for c in cases}
    elif backend=='bitset':result=_dominance_witnesses(cases,obj)
    else:raise ValueError('backend')
    wall=time.perf_counter()-start;cp=time.process_time()-cpu
    t=time.perf_counter();raw=canonical(result);serialization=time.perf_counter()-t
    t=time.perf_counter();digest=hashlib.sha256(raw).hexdigest();hash_time=time.perf_counter()-t
    if data['expected'] is not None and digest!=data['expected']:raise ValueError('stored witness mismatch')
    return dict(wall_seconds=wall,cpu_seconds=cp,serialization_seconds=serialization,sha256_seconds=hash_time,
        peak_worker_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        output_bytes=len(raw),witness_count=sum(map(len,result.values())),front_count=sum(not v for v in result.values()),
        witness_sha256=digest)

def summarize(samples):
    fields=('wall_seconds','cpu_seconds','serialization_seconds','sha256_seconds','peak_worker_rss_kib','output_bytes')
    return {k:dict(min=min(s[k] for s in samples),median=statistics.median(s[k] for s in samples),max=max(s[k] for s in samples)) for k in fields}

def benchmark(data,repetitions):
    with tempfile.TemporaryDirectory(prefix='alba-pareto-') as tmp:
        p=Path(tmp)/'fixture.json';raw=canonical(data);p.write_bytes(raw)
        runs={backend:[] for backend in ('scalar','bitset')}
        # Alternate order to reduce order bias; a fresh process each run.
        for i in range(repetitions):
            for backend in (('scalar','bitset') if i%2==0 else ('bitset','scalar')):
                row=json.loads(subprocess.check_output([sys.executable,str(Path(__file__).resolve()),'--worker',str(p),'--backend',backend],text=True))
                runs[backend].append(row)
        hashes={x['witness_sha256'] for rows in runs.values() for x in rows}
        if len(hashes)!=1:raise ValueError('baseline/optimized mismatch '+data['label'])
        summary={k:summarize(v) for k,v in runs.items()}
        return dict(label=data['label'],candidate_count=len(data['candidates']),objectives=data['objectives'],
            fixture_sha256=hashlib.sha256(raw).hexdigest(),source_file_sha256=data.get('source_file_sha256'),
            repetitions=repetitions,witness_sha256=next(iter(hashes)),samples=runs,summary=summary,
            median_wall_speedup=summary['scalar']['wall_seconds']['median']/summary['bitset']['wall_seconds']['median'])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--suite',choices=('synthetic','actual'),default='synthetic')
    p.add_argument('--sizes',nargs='+',type=int,default=[1728,3456])
    p.add_argument('--dimensions',nargs='+',type=int,default=[6,8,11])
    p.add_argument('--shape',choices=('random','dense','front'),default='random')
    p.add_argument('--seed',type=int,default=106)
    p.add_argument('--repetitions',type=int,default=3)
    p.add_argument('--evidence-dir',type=Path,default=ROOT/'results')
    p.add_argument('--report',type=Path)
    p.add_argument('--worker',type=Path);p.add_argument('--backend',choices=('scalar','bitset'))
    a=p.parse_args()
    if a.worker:
        print(json.dumps(worker(a.worker,a.backend),allow_nan=False));return
    if a.report is None or a.repetitions<1 or any(not 1<=n<=3456 for n in a.sizes) or any(not 2<=m<=32 for m in a.dimensions):
        p.error('report required; sizes 1..3456, objectives 2..32, repetitions >=1')
    fixtures=actual(a.evidence_dir) if a.suite=='actual' else (synthetic(n,m,a.shape,a.seed) for n in a.sizes for m in a.dimensions)
    out=dict(schema='alba-pareto-witness-benchmark-v1',environment=environment(ROOT),suite=a.suite,seed=a.seed,shape=a.shape if a.suite=='synthetic' else None,
        method='Fresh worker processes, alternating scalar/bitset, elapsed kernel only; JSON serialization/hash measured separately. RSS includes Python and loaded fixture. OS cache uncontrolled. Actual cohorts remain separate.',cases=[])
    for d in fixtures:
        result=benchmark(d,a.repetitions);out['cases'].append(result)
        print(result['label'],result['median_wall_speedup'],flush=True)
    a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')

if __name__=='__main__':main()
