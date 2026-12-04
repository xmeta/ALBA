"""Audit the no-skip Packaging split and actual profiled command sequence.

This is deliberately a narrow parser for the committed workflow's step style,
not a general YAML evaluator. GitHub remains the execution authority. The
reference digest covers the 191 run blocks of the reviewed #136 workflow.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import textwrap

ROOT=Path(__file__).resolve().parents[1]
REFERENCE='5bd6bf9439cf82a9b9cf6c139291035e4fccfb753d445add7b370d3cec24edcc'
ADDED={'python performance/test_same_run_handoff.py','python performance/test_workflow_split.py'}
COLOCATED=('python cad/test_remote_common_envelope.py',
           'python performance/test_common_envelope_shadow.py',
           'python performance/common_envelope_shadow.py --report results/performance/common-envelope-shadow.json')
SHADOW='results/performance/common-envelope-shadow.json'
SHADOW_REFERENCE=('results/cad_remote_common_envelope.json','results/cad_remote_common_envelope_manifest.json')
HANDOFF=' --handoff-manifest results/performance/same-run-handoff.json --handoff-manifest-sha256 "$ALBA_HANDOFF_MANIFEST_SHA"'
PATTERNS=('cad/*.scad','results/cad_*.json','results/cad_assembly_packages/','results/cad_drive_intake_traces.csv.gz','results/pareto_exploration.json','results/pareto_cost_evidence.json','results/performance/')


def require(ok,message):
    if not ok:raise ValueError(message)


def canonical_commands(commands):
    return hashlib.sha256(json.dumps(commands,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def blocks(workflow):
    jobs={};stage=None;row=None;in_jobs=False
    for line in workflow.splitlines():
        if line=='jobs:':in_jobs=True;continue
        if not in_jobs:continue
        m=re.fullmatch(r'  ([a-z_]+):',line)
        if m:
            stage=m.group(1);require(stage not in jobs,'duplicate job');jobs[stage]=[];row=None
        elif line.startswith('      - '):
            require(stage is not None,'step without job');row=[line];jobs[stage].append(row)
        elif row is not None:row.append(line)
    return jobs


def run_command(row):
    matches=[(i,x) for i,x in enumerate(row) if x.startswith('      - run: ') or x.startswith('        run: ')]
    require(len(matches)<=1,'multiple run keys')
    if not matches:return None
    i,line=matches[0];value=line.split('run: ',1)[1]
    if value=='|':
        end=i+1
        while end<len(row) and (row[end].startswith('          ') or not row[end].strip()):end+=1
        return textwrap.dedent('\n'.join(row[i+1:end])).strip()
    require(not value.startswith(('>','|','"',"'")),'unsupported run scalar')
    return value.strip()


def validate_workflow(workflow):
    jobs=blocks(workflow);require(list(jobs)==['prepare','screen'],'wrong job order')
    require('    needs: prepare\n    if: ${{ always() }}' in workflow,'missing fail-closed screen dependency')
    require(workflow.count('    timeout-minutes: 30')==2,'unexpected timeout change')
    require(workflow.count('          ref: ${{ github.sha }}')==2,'checkout SHA not pinned')
    require('run: test "$PREPARE_RESULT" = success' in '\n'.join(jobs['screen'][0]),'missing first upstream gate')
    require('continue-on-error:' not in workflow,'continue-on-error forbidden')
    require(workflow.count('          name: packaging-screen\n')==1,'final artifact name changed')
    upload=jobs['screen'][-1];require(upload[0]=='      - uses: actions/upload-artifact@v4','final upload missing')
    require('          if-no-files-found: error' in upload,'empty upload accepted')
    require([x.strip() for x in upload if x.startswith('            ')]==list(PATTERNS),'final artifact paths changed')
    require(workflow.count('name: packaging-handoff-${{ github.run_id }}-${{ github.run_attempt }}')==2,'handoff not attempt-scoped')
    require('          python-version: ${{ needs.prepare.outputs.python_version }}' in workflow,'unbound consumer Python')
    require('      ALBA_AS_OF: ${{ needs.prepare.outputs.as_of_utc }}' in workflow,'unbound evaluation date')
    profiled=[];reference=[];counts=[]
    for stage,rows in jobs.items():
        count=0
        for row in rows:
            require(not any(x.strip().startswith(('if:','continue-on-error:')) for x in row),'conditional step forbidden')
            cmd=run_command(row)
            if cmd is None:continue
            if '        shell: bash' in row:continue
            require(not any(x.strip().startswith('shell:') for x in row),'unexpected step shell')
            profiled.append((stage,cmd))
            if cmd in ADDED:
                require(stage=='prepare','new tests must be upstream');continue
            normalized=cmd
            if normalized.startswith(('python cad/domestic_belt_quote_intake.py --as-of ','python cad/transmission_evidence_ledger.py --as-of ')):
                require('"$ALBA_AS_OF"' in normalized,'unbound date-sensitive command')
                normalized=normalized.replace('"$ALBA_AS_OF"','$(date -u +%F)')
            if normalized.startswith('python performance/report_dag.py --base ') and '--inventory' in normalized:
                require(HANDOFF in normalized,'missing explicit DAG handoff')
                normalized=normalized.replace(HANDOFF,'')
            reference.append(normalized);count+=1
        counts.append(count)
    # Exactly one explicitly justified relocation: keep the three original
    # envelope checks together on the reference-producing runner. All other
    # original commands retain relative order and exact text (normalizations
    # above only bind date and DAG handoff). Reconstruct old order for digest.
    require(counts==[139,52] and len(reference)==191,'original profiled run block counts changed')
    require([cmd for stage,cmd in profiled if stage=='prepare'][-3:]==list(COLOCATED)
            and all(reference.count(cmd)==1 for cmd in COLOCATED),'envelope checks not colocated with producer')
    prefix=[cmd for stage,cmd in profiled if stage=='prepare']
    require(prefix.count('python cad/verify_evidence.py --publish-derived')==1
            and prefix.index('python cad/verify_evidence.py --publish-derived')<len(prefix)-3,'reference publication order changed')
    old_order=[cmd for cmd in reference if cmd not in COLOCATED]
    ending=[i for i,cmd in enumerate(old_order) if cmd.startswith('python performance/report_dag.py --base ') and '--inventory' in cmd]
    require(len(ending)==1,'missing original inventory boundary')
    old_order[ending[0]:ending[0]]=COLOCATED
    require(canonical_commands(old_order)==REFERENCE,'original run blocks or nonrelocated order changed')
    require(len(profiled)==193 and {cmd for _,cmd in profiled if cmd in ADDED}==ADDED,'new tests missing')
    return profiled


def validate_execution(profiled,rows,run_id,attempt):
    require(bool(run_id) and bool(attempt) and len(rows)==len(profiled),'missing/extra profiled steps')
    for i,((stage,cmd),row) in enumerate(zip(profiled,rows)):
        require(row.get('schema')=='alba-performance-step-v1' and row.get('github_job')==stage
                and row.get('github_run_id')==run_id and row.get('github_run_attempt')==attempt
                and type(row.get('exit_code')) is int and row['exit_code']==0
                and row.get('commands','').strip()==cmd,'profile step mismatch at '+str(i+1))


def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def verify_colocated_shadow(root,expected_manifest_sha):
    raw=(root/'results/performance/same-run-handoff.json').read_bytes()
    require(hashlib.sha256(raw).hexdigest()==expected_manifest_sha,'shadow handoff manifest digest mismatch')
    m=json.loads(raw)
    files={r['path']:r for r in m['files']};initial={r['path'] for r in m['initial_outputs']}
    require(SHADOW not in initial and SHADOW in files,'shadow is not fresh producer output')
    p=root/SHADOW;row=files[SHADOW]
    require(p.stat().st_size==row['size_bytes'] and sha(p)==row['sha256'],'shadow changed after transport')
    s=json.loads(p.read_bytes());ctx=m['producer_context']
    require(ctx['github_job']=='prepare' and s['github_event_sha']==ctx['checkout_head_sha'],'shadow source context mismatch')
    require(s['schema']=='alba-common-envelope-shadow-v3' and s['full_output_byte_equivalence'] is True
            and s['regeneration_summary']['count']==3 and s['physical_gates']=='OPEN'
            and all(s[k] is False for k in ('dependency_closure_proven','production_step_skipped','cross_revision_reuse_verified','cache_acceptance_authorized')),'shadow equivalence/authority mismatch')
    for name in SHADOW_REFERENCE:
        row=files[name];p=root/name
        require(p.stat().st_size==row['size_bytes'] and sha(p)==row['sha256']==s['output_hashes'][name],'shadow reference changed: '+name)


def verify_final_files(root):
    report=json.loads((root/'results/cad_assembly_packages.json').read_bytes());cad=root/'results/cad_assembly_packages'
    manifest=report['cad_file_manifest'];expected={x['path']:x for x in manifest}
    require(len(manifest)==len(expected)>0,'empty or duplicate CAD manifest')
    actual={p.relative_to(cad).as_posix():p for p in cad.rglob('*') if p.is_file()}
    require(set(actual)==set(expected),'CAD population mismatch')
    for name,p in actual.items():
        row=expected[name];require(not p.is_symlink() and p.stat().st_size==row['bytes'] and sha(p)==row['sha256'],'CAD digest mismatch: '+name)
    for pattern in PATTERNS:
        require(any(p.is_file() or (p.is_dir() and any(x.is_file() for x in p.rglob('*'))) for p in root.glob(pattern)),'missing final artifact group: '+pattern)
    d=json.loads((root/'results/performance/dag-inventory.json').read_bytes())
    require(d.get('cache_acceptance_authorized') is False and d.get('dependency_closure_proven') is False and 'same_run_handoff' in d,'missing final DAG binding')
    for name,digest in d['files_sha256'].items():
        p=root/name;require(p.is_file() and p.resolve().is_relative_to(root.resolve()) and sha(p)==digest,'final DAG inventory mismatch: '+name)
    return len(actual)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--verify-execution',action='store_true');a=p.parse_args()
    commands=validate_workflow((ROOT/'.github/workflows/cad-screen.yml').read_text())
    if a.verify_execution:
        require(os.environ.get('GITHUB_JOB')=='screen','wrong final job')
        rows=[json.loads(line) for line in (ROOT/'results/performance/steps.jsonl').read_text().splitlines()]
        validate_execution(commands,rows,os.environ.get('GITHUB_RUN_ID'),os.environ.get('GITHUB_RUN_ATTEMPT'))
        verify_colocated_shadow(ROOT,os.environ.get('ALBA_HANDOFF_MANIFEST_SHA'))
        count=verify_final_files(ROOT)
        print(f'Packaging execution verified: {len(rows)} profiled commands, {count} CAD files; no cache/skip authority')
    else:print('Packaging workflow: all 191 original run blocks preserved, 2 added checks')


if __name__=='__main__':main()
