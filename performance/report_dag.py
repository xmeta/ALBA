"""Conservative report dependency planner (no execution or cache acceptance).

Only the declared subgraph is analysed. All other workflow stages remain
mandatory; unknown changes invalidate the whole subgraph and require the
full workflow. The supplied change set must include additions, deletions,
and both names of renames. No source-import closure proof is implied.
"""
import argparse
from datetime import date,datetime,timezone
import json
import os
from pathlib import Path,PurePosixPath
import re
import subprocess
from content_cache import digest_bytes,file_sha256,strict_json

ROOT=Path(__file__).resolve().parents[1]
GRAPH=Path(__file__).with_name('report_dag.json')
SCHEMA='alba-report-dag-v2'

def path_value(p):
    if type(p) is not str or not p or '\\' in p or '\0' in p:raise ValueError('invalid repository path')
    q=PurePosixPath(p)
    if q.is_absolute() or not q.parts or str(q)!=p or any(x in ('.','..') for x in q.parts):raise ValueError('invalid repository path')
    return p

def day(value):
    if type(value) is not str or date.fromisoformat(value).isoformat()!=value:raise ValueError('invalid UTC date')
    return value

def string_list(value):
    if type(value) is not list or any(type(x) is not str or not x for x in value) or len(set(value))!=len(value):raise ValueError('invalid or duplicate list')
    return value

class ReportDAG:
    def __init__(self,spec):
        if type(spec) is not dict or set(spec)!={'schema','scope','nodes'} or spec['schema']!=SCHEMA or type(spec['scope']) is not str or type(spec['nodes']) is not list or not spec['nodes']:
            raise ValueError('graph schema')
        self.nodes={};self.outputs={};self.verified={};self.scripts=set()
        required={'id','script','output','depends_on','inputs','date_sensitive'}
        optional={'extra_outputs','verified_inputs','dependency_inputs','always_run_reason'}
        for n in spec['nodes']:
            if type(n) is not dict or not required<=set(n) or set(n)-required-optional:raise ValueError('node schema')
            i=n['id']
            if type(i) is not str or not re.fullmatch(r'[a-z][a-z0-9_]*',i) or i in self.nodes:raise ValueError('node identity')
            script=path_value(n['script'])
            if script!=f'cad/{i}.py' or script in self.scripts:raise ValueError('node script ownership')
            outputs=[path_value(n['output']),*map(path_value,string_list(n.get('extra_outputs',[])))]
            for out in outputs:
                if not out.startswith('results/cad_') or not out.endswith('.json') or out in self.outputs:
                    raise ValueError('node output ownership')
                self.outputs[out]=i
            deps=string_list(n['depends_on']);inputs=list(map(path_value,string_list(n['inputs'])))
            verified=list(map(path_value,string_list(n.get('verified_inputs',[]))))
            reason=n.get('always_run_reason')
            if 'always_run_reason' in n and (type(reason) is not str or not reason):raise ValueError('always-run reason')
            if verified and (not set(verified)<=set(inputs) or reason is None):raise ValueError('verified inputs require explicit always-run verification gate')
            for p in verified:
                if p in self.verified:raise ValueError('verified input ownership')
                self.verified[p]=i
            if type(n['date_sensitive']) is not bool:raise ValueError('date sensitivity')
            self.nodes[i]=dict(n,depends_on=tuple(deps),inputs=tuple(inputs),
                outputs=tuple(outputs),verified_inputs=tuple(verified),always_run_reason=reason)
            self.scripts.add(script)
        if set(self.outputs)&set(self.verified) or (set(self.outputs)|set(self.verified))&self.scripts:
            raise ValueError('generated/verified/script ownership overlap')
        self.providers={**self.outputs,**self.verified}
        for i,n in self.nodes.items():
            deps=n['depends_on']
            if any(d not in self.nodes for d in deps):raise ValueError('unknown dependency')
            if any(p in self.outputs or (p in self.verified and self.verified[p]!=i) for p in n['inputs']):
                raise ValueError('provided input must be a dependency edge')
            if 'dependency_inputs' in n:
                paths=list(map(path_value,string_list(n['dependency_inputs'])))
            else:
                if any(len(self.nodes[d]['outputs'])!=1 or self.nodes[d]['verified_inputs'] for d in deps):
                    raise ValueError('multi-output dependency requires exact input paths')
                paths=[self.nodes[d]['output'] for d in deps]
            if any(p not in self.providers or self.providers[p]==i for p in paths) or {self.providers[p] for p in paths}!=set(deps):
                raise ValueError('dependency input ownership mismatch')
            n['dependency_inputs']=tuple(paths)
        self.order=self._sort()
        self.consumers={i:set() for i in self.nodes}
        self.input_consumers={}
        for i,n in self.nodes.items():
            for d in n['depends_on']:self.consumers[d].add(i)
            for p in n['inputs']:self.input_consumers.setdefault(p,set()).add(i)

    def unresolved_boundaries(self):
        return {p:sorted(consumers) for p,consumers in sorted(self.input_consumers.items())
                if p.startswith('results/') and p not in self.verified}

    def _sort(self):
        remaining=set(self.nodes);done=set();order=[]
        while remaining:
            ready=sorted(i for i in remaining if set(self.nodes[i]['depends_on'])<=done)
            if not ready:raise ValueError('cyclic graph')
            order.extend(ready);done.update(ready);remaining.difference_update(ready)
        return tuple(order)

    def plan(self,changed,as_of,previous_date=None,*,complete=False):
        day(as_of)
        if previous_date is not None:day(previous_date)
        if type(complete) is not bool:raise ValueError('complete must be boolean')
        changed=sorted(set(path_value(p) for p in changed))
        reasons={i:set() for i in self.nodes}
        unknown=[]
        for p in changed:
            # All code/config outside declared direct inputs, workflows,
            # graph definitions, artifact attachments, etc. are unknown.
            # Even known scripts can import each other, so code changes
            # deliberately invalidate everything until closure is proven.
            direct=set(self.input_consumers.get(p,()))
            if p in self.outputs:direct.add(self.outputs[p])
            if not direct:unknown.append(p)
            for i in direct:reasons[i].add('changed:'+p)
        # An external generated report is an unresolved dependency
        # boundary, not an independent immutable source. Even an empty
        # committed delta cannot prove the fresh boundary bytes unchanged.
        # Mark each consumer affected and propagate through the DAG.
        for i,n in self.nodes.items():
            for p in n['inputs']:
                if p.startswith('results/') and p not in self.verified:
                    reasons[i].add('unresolved_generated_input:'+p)
            if n['always_run_reason'] is not None:reasons[i].add('always_run:'+n['always_run_reason'])
        # These two intake CLIs resolve artifact paths from input records.
        # Direct CLI paths alone cannot establish their complete closure.
        for i,n in self.nodes.items():
            if n['date_sensitive']:reasons[i].add('dynamic_artifact_dependencies_unresolved')
        if previous_date is None or previous_date!=as_of:
            for i,n in self.nodes.items():
                if n['date_sensitive']:reasons[i].add('utc_date_changed_or_unknown')
        if not complete or unknown:
            for i in self.nodes:reasons[i].add('full_fallback')
        for i in self.order:
            if reasons[i]:
                for j in self.consumers[i]:reasons[j].add('upstream:'+i)
        return dict(schema='alba-report-plan-v1',as_of_utc=as_of,previous_date_utc=previous_date,
            supplied_change_set_complete=complete,changed_paths=changed,unknown_paths=unknown,
            full_fallback=not complete or bool(unknown),
            affected=[i for i in self.order if reasons[i]],unaffected=[i for i in self.order if not reasons[i]],
            unresolved_generated_inputs=self.unresolved_boundaries(),
            reasons={i:sorted(reasons[i]) for i in self.order},
            execution_authorized=False,full_workflow_required=True,
            scope='declared subgraph only; no report or test may be skipped using this plan')

    def inventory(self,root):
        # Only inspect fresh workflow files. No trust or freshness proof
        # from these hashes alone, no cache identity or execution authority.
        root=Path(root).resolve()
        paths=sorted(self.scripts|set(self.outputs)|set(self.input_consumers))
        hashes={}
        for name in paths:
            p=root/name
            if not p.is_file() or not p.resolve().is_relative_to(root):raise ValueError('missing or external graph file: '+name)
            hashes[name]=file_sha256(p)
        return dict(schema='alba-report-dag-inventory-v1',topological_order=list(self.order),
            files_sha256=hashes,graph_nodes=len(self.nodes),
            report_edges=sum(len(n['depends_on']) for n in self.nodes.values()),
            external_inputs=sorted(self.input_consumers),
            unresolved_generated_inputs=self.unresolved_boundaries(),
            generated_output_owners=dict(sorted(self.outputs.items())),
            tracked_verification_gates=dict(sorted(self.verified.items())),
            dependency_closure_proven=False,cache_acceptance_authorized=False)

def git_changes(root,base):
    """Committed delta, only from a clean checkout and known full base SHA.

    Missing shallow-history base, dirty worktree, or Git error all make
    the change set incomplete. Do not treat a rename as a single path.
    """
    if type(base) is not str or not re.fullmatch(r'[0-9a-f]{40}',base):
        return [],False,'invalid_or_missing_base'
    def git(*args):
        return subprocess.check_output(['git',*args],cwd=root,stderr=subprocess.DEVNULL)
    try:
        git('cat-file','-e',base+'^{commit}')
        if git('status','--porcelain','--untracked-files=normal'):
            return [],False,'dirty_worktree'
        raw=git('diff','--no-renames','--name-only','-z',base,'HEAD')
        return [path_value(x) for x in raw.decode('utf-8').split('\0') if x],True,'committed_delta'
    except (OSError,subprocess.CalledProcessError,ValueError):
        return [],False,'unavailable_git_delta'

def execution_context(root,graph_bytes,base):
    try:
        head=subprocess.check_output(['git','rev-parse','--verify','HEAD'],cwd=root,stderr=subprocess.DEVNULL).decode('ascii').strip()
        if not re.fullmatch(r'[0-9a-f]{40}',head):head=None
    except (OSError,subprocess.CalledProcessError,ValueError):head=None
    return dict(graph_sha256=digest_bytes(graph_bytes),checkout_head_sha=head,
        requested_base_sha=base,github_run_id=os.environ.get('GITHUB_RUN_ID'),
        github_run_attempt=os.environ.get('GITHUB_RUN_ATTEMPT'),
        github_job=os.environ.get('GITHUB_JOB'),pr_head_sha=os.environ.get('ALBA_PR_HEAD_SHA'))

def bind_handoff(plan_bytes,plan,context,manifest_bytes,expected_sha256):
    """Only the explicit fresh prepare -> screen transport in the same run.

    The workflow first verifies/restores the archive and supplies the producer
    job's exact manifest digest. This is not a cache key or closure proof.
    """
    if (type(expected_sha256) is not str or not re.fullmatch(r'[0-9a-f]{64}',expected_sha256)
            or digest_bytes(manifest_bytes)!=expected_sha256):
        raise ValueError('handoff manifest digest mismatch')
    m=strict_json(manifest_bytes);producer=plan.get('execution_context')
    if (type(m) is not dict or m.get('schema')!='alba-same-run-handoff-v1'
            or type(producer) is not dict or producer.get('github_job')!='prepare'
            or context.get('github_job')!='screen' or m.get('consumer_job')!='screen'
            or m.get('producer_context')!=producer
            or dict(producer,github_job='screen')!=context
            or m.get('plan_sha256')!=digest_bytes(plan_bytes)
            or m.get('as_of_utc')!=plan.get('as_of_utc')
            or not re.fullmatch(r'[0-9a-f]{64}',str(m.get('immutable_source_sha256','')))):
        raise ValueError('same-run handoff context mismatch')
    day(m['as_of_utc'])
    for k in ('github_run_id','github_run_attempt'):
        if not re.fullmatch(r'[1-9][0-9]*',str(context.get(k,''))):raise ValueError('invalid handoff run identity')
    if not re.fullmatch(r'[0-9a-f]{40}',str(context.get('checkout_head_sha',''))):raise ValueError('invalid handoff checkout')
    if not re.fullmatch(r'[0-9a-f]{64}',str(context.get('graph_sha256',''))):raise ValueError('invalid handoff graph')
    files=m.get('files')
    if type(files) is not list or not files:raise ValueError('missing handoff file inventory')
    seen=set();bound=False
    for f in files:
        if type(f) is not dict:raise ValueError('invalid handoff file')
        name=path_value(f.get('path'))
        if (not (name.startswith('results/') or (name.startswith('cad/') and name.count('/')==1 and name.endswith('.scad')))
                or name in seen or type(f.get('size_bytes')) is not int or f['size_bytes']<0
                or not re.fullmatch(r'[0-9a-f]{64}',str(f.get('sha256','')))):
            raise ValueError('invalid or duplicate handoff file')
        seen.add(name)
        if name=='results/performance/dag-plan.json':
            bound=f['sha256']==digest_bytes(plan_bytes) and f['size_bytes']==len(plan_bytes)
    if not bound:raise ValueError('handoff plan file mismatch')
    return dict(schema=m['schema'],producer_context=producer,consumer_job='screen',
        manifest_sha256=expected_sha256,source_fingerprint=m['immutable_source_sha256'],as_of_utc=m['as_of_utc'])

def bind_inventory(plan_bytes,context,inventory,*,handoff_bytes=None,handoff_sha256=None):
    """Bind observed inventory to exact earlier plan bytes, not a trust proof."""
    plan=strict_json(plan_bytes)
    if (type(plan) is not dict or plan.get('schema')!='alba-report-plan-v1'
            or plan.get('execution_authorized') is not False
            or plan.get('full_workflow_required') is not True
            or 'inventory' in plan
            or context['checkout_head_sha'] is None):
        raise ValueError('prior plan context mismatch or invalid plan')
    if handoff_bytes is None:
        if handoff_sha256 is not None or plan.get('execution_context')!=context:
            raise ValueError('prior plan context mismatch or invalid plan')
        transport={}
    else:
        transport={'same_run_handoff':bind_handoff(plan_bytes,plan,context,handoff_bytes,handoff_sha256)}
    return dict(inventory,execution_context=context,prior_plan_sha256=digest_bytes(plan_bytes),
        observed_at_utc=datetime.now(timezone.utc).isoformat(),
        dependency_closure_proven=False,cache_acceptance_authorized=False,**transport)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--graph',type=Path,default=GRAPH)
    p.add_argument('--report',type=Path,required=True)
    p.add_argument('--changed',nargs='*',default=[])
    p.add_argument('--complete-change-set',action='store_true')
    p.add_argument('--base',help='Full Git base commit SHA; incomplete delta falls back to all nodes')
    p.add_argument('--as-of',default=datetime.now(timezone.utc).date().isoformat())
    p.add_argument('--previous-date')
    p.add_argument('--inventory',action='store_true')
    p.add_argument('--prior-plan',type=Path,help='Bind ending inventory to the exact starting plan and context')
    p.add_argument('--handoff-manifest',type=Path,help='Verified same-run prepare -> screen manifest')
    p.add_argument('--handoff-manifest-sha256',help='Producer job output binding the exact manifest bytes')
    a=p.parse_args();graph_bytes=a.graph.read_bytes();g=ReportDAG(strict_json(graph_bytes))
    context=execution_context(ROOT,graph_bytes,a.base)
    if (a.handoff_manifest is None)!=(a.handoff_manifest_sha256 is None) or (a.handoff_manifest is not None and a.prior_plan is None):
        p.error('handoff requires manifest, producer digest and --prior-plan')
    if a.prior_plan is not None:
        if not a.inventory or a.changed or a.complete_change_set or a.previous_date is not None or a.report.resolve()==a.prior_plan.resolve():
            p.error('--prior-plan requires --inventory, distinct output, and no manual delta/date override')
        prior=a.prior_plan.read_bytes()
        handoff=None
        if a.handoff_manifest is not None:
            if a.handoff_manifest.resolve()!=(ROOT/'results/performance/same-run-handoff.json').resolve():
                p.error('expected verified handoff manifest at canonical results path')
            handoff=a.handoff_manifest.read_bytes()
            if strict_json(prior).get('as_of_utc')!=os.environ.get('ALBA_AS_OF'):
                p.error('handoff requires original UTC evaluation date')
        result=bind_inventory(prior,context,g.inventory(ROOT),handoff_bytes=handoff,handoff_sha256=a.handoff_manifest_sha256)
        a.report.parent.mkdir(parents=True,exist_ok=True)
        a.report.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
        print('Report DAG inventory bound to starting plan:',result['prior_plan_sha256'])
        return
    if a.base is not None:
        if a.changed or a.complete_change_set:p.error('--base cannot be combined with manual change set')
        changed,complete,origin=git_changes(ROOT,a.base)
    else:changed,complete,origin=a.changed,a.complete_change_set,'manual'
    result=g.plan(changed,a.as_of,a.previous_date,complete=complete)
    result['change_set_origin']=origin
    result['execution_context']=context
    if a.inventory:result['inventory']=dict(g.inventory(ROOT),execution_context=context,prior_plan_sha256=None)
    a.report.parent.mkdir(parents=True,exist_ok=True)
    a.report.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print('Report DAG plan:',json.dumps(dict(nodes=len(g.nodes),affected=len(result['affected']),full_fallback=result['full_fallback'],execution_authorized=False)))

if __name__=='__main__':main()
