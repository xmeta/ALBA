"""Rebuild the historical #105 timing snapshot from the two original job logs.

Use the raw GitHub Actions job log text, not a UI-rendered summary.
Timestamps are subtracted as integer nanoseconds before conversion.
"""
import argparse
import calendar
import json
import re
from datetime import datetime
from pathlib import Path

BASELINE=Path(__file__).resolve().parent/'baselines/2026-12-03-packaging-log.json'
METHOD=('Observed UTC log timestamps, exact nanosecond subtraction before conversion to seconds. '
        'Step-start to next step-start includes runner overhead; final successful step interval unavailable. '
        'Log span includes setup and teardown; not billable duration. Last cancelled command ends at explicit '
        'cancellation marker, truncated. No controlled same-host repetitions or CPU/RSS measurements in these logs.')
RUNS=(
    dict(head='f01ac92568cf43fa8796794167a7efbf7d0e2a88',run=47024837577,job=143975094830,status='cancelled'),
    dict(head='8b8215e6a9e4260b6f7b2f17205eb01c3f430ccb',run=47028266133,job=143986484464,status='success'),
)
TIMESTAMP=re.compile(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)\.(\d{1,9})Z')
STEP=re.compile(r'^(\S+) ##\[group\]Run (.+)$')
ARTIFACT=re.compile(r'artifact.*(bytes|size)|uploaded bytes|final artifact|artifact.*successfully uploaded',re.I)

def ticks(value):
    match=TIMESTAMP.fullmatch(value)
    if match is None:raise ValueError('invalid UTC timestamp: '+value)
    sec=calendar.timegm(datetime.strptime(match[1],'%Y-%m-%dT%H:%M:%S').timetuple())
    return sec*10**9+int(match[2].ljust(9,'0'))

def elapsed(start,end):
    delta=ticks(end)-ticks(start)
    if delta<0:raise ValueError('non-monotonic timestamps')
    return delta/10**9

def only(values,label):
    if len(values)!=1:raise ValueError('expected one '+label)
    return values[0]

def parse_log(raw,identity):
    lines=raw.lstrip('\ufeff').splitlines()
    dated=[line for line in lines if re.match(r'^\d{4}-',line)]
    if not dated:raise ValueError('missing dated log lines')
    start=dated[0].split(' ',1)[0];end=dated[-1].split(' ',1)[0]
    span=elapsed(start,end)
    matches=[m for line in lines if (m:=STEP.fullmatch(line))]
    if not matches:raise ValueError('missing run groups')
    cancelled=[line.split(' ',1)[0] for line in lines if '##[error]The operation was canceled.' in line]
    if identity['status']=='cancelled':cancel_at=only(cancelled,'cancellation marker')
    elif identity['status']=='success' and not cancelled:cancel_at=None
    else:raise ValueError('inconsistent run status')
    elapsed(start,matches[0][1]);elapsed(matches[-1][1],end)
    if cancel_at is not None:
        elapsed(matches[-1][1],cancel_at);elapsed(cancel_at,end)
    steps=[]
    for i,m in enumerate(matches):
        following=matches[i+1][1] if i+1<len(matches) else cancel_at
        steps.append(dict(name=m[2],started_at=m[1],
            elapsed_to_next_step_seconds=elapsed(m[1],following) if following is not None else None,
            interrupted=i==len(matches)-1 and cancel_at is not None))
    # Use the actual runner image block, not the provisioner version.
    image_group=only([i for i,line in enumerate(lines) if line.endswith(' ##[group]Runner Image')],'runner image block')
    image_lines=lines[image_group+1:]
    stop=next((i for i,line in enumerate(image_lines) if '##[endgroup]' in line),len(image_lines))
    image_lines=image_lines[:stop]
    image=only([line.split(' Image: ',1)[1] for line in image_lines if ' Image: ubuntu' in line],'runner image')
    version=only([line.split(' Version: ',1)[1] for line in image_lines if ' Version: ' in line],'runner image version')
    python=only(re.findall(r'Successfully set up CPython \(([^)]+)\)',raw),'Python setup version')
    return dict(identity,log_start=start,log_end=end,log_span_seconds=span,runner_image=image,
        runner_image_version=version,python_version=python,cpu_model=None,logical_cpus=None,
        cpu_seconds=None,peak_rss_kib=None,cache_state=None,
        artifact_log_lines=[line for line in lines if ARTIFACT.search(line)][-20:],steps=steps,cancelled_at=cancel_at)

def regenerate(cancelled,successful):
    return dict(schema='alba-ci-historical-log-baseline-v1',method=METHOD,
        reports=[parse_log(path.read_text(encoding='utf-8-sig'),identity)
                 for path,identity in zip((cancelled,successful),RUNS)])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('cancelled_log',type=Path)
    p.add_argument('successful_log',type=Path)
    p.add_argument('--output',type=Path,default=BASELINE)
    p.add_argument('--check',action='store_true',help='Compare with stored snapshot without writing')
    a=p.parse_args()
    result=regenerate(a.cancelled_log,a.successful_log)
    if a.check:
        if result!=json.loads(a.output.read_text(encoding='utf-8')):raise SystemExit('historical baseline mismatch')
        print('Historical baseline matches original log inputs.')
    else:
        a.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf-8')

if __name__=='__main__':main()
