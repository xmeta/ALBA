"""Regenerate every tracked CAD evidence file and fail on semantic drift."""
import argparse
import json
import shutil
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from envelope import ROOT

FILES=('cad/nominal_pose.scad','cad/offset_folded_pose.scad','results/cad_envelope_screen.json','results/cad_mass_sensitivity.json','cad/refined_folded_pose.scad','results/cad_refined_layout.json','cad/elbow_stack_section.scad','results/cad_elbow_stack.json','results/cad_lightweight_elbow.json','results/cad_fork_elbow.json','results/cad_moment_elbow.json','results/cad_system_trade.json','results/pareto_exploration.json','results/pareto_cost_evidence.json','results/cad_integrated_elbow.json')

def compare(a,b,path='root'):
    if type(a) is not type(b):
        raise AssertionError(f'{path}: type mismatch')
    if isinstance(a,dict):
        if a.keys()!=b.keys(): raise AssertionError(f'{path}: key mismatch')
        for k in a: compare(a[k],b[k],f'{path}.{k}')
    elif isinstance(a,list):
        if len(a)!=len(b): raise AssertionError(f'{path}: length mismatch')
        for i,(x,y) in enumerate(zip(a,b)): compare(x,y,f'{path}[{i}]')
    elif isinstance(a,float):
        if not math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-8): raise AssertionError(f'{path}: {a} != {b}')
    elif a!=b:
        raise AssertionError(f'{path}: {a!r} != {b!r}')

# Compare full SCAD text with only decimal-coordinate rounding tolerance.
# All names, topology, integer tokens, and nonnumeric syntax must match.
DECIMAL=re.compile(r'(?<![\w.])-?\d+\.\d+(?![\w.])')
def compare_scad(a,b):
    if DECIMAL.sub('<number>',a)!=DECIMAL.sub('<number>',b):
        raise AssertionError('SCAD structure mismatch')
    for i,(x,y) in enumerate(zip(DECIMAL.findall(a),DECIMAL.findall(b))):
        if abs(float(x)-float(y))>1.1e-6:
            raise AssertionError(f'SCAD decimal {i}: {x} != {y}')

# Only reports already generated twice and compared in full below.
# The intake CSV/gzip path still runs separately, with its trace output.
DERIVED_OUTPUTS={
    'retention':'cad_elbow_retention',
    'abutment':'cad_elbow_abutment',
    'relief':'cad_adapter_relief',
    'external':'cad_elbow_external',
    'drive':'cad_elbow_drive_interfaces',
    'web':'cad_elbow_web_relocation',
    'torque':'cad_elbow_torque_interfaces',
    'distal':'cad_elbow_distal_loads',
    'tension':'cad_elbow_tension_sensitivity',
    'reactions':'cad_elbow_bearing_reactions',
    'drag':'cad_remote_inertia_drag',
    'common':'cad_remote_common_envelope',
}

def publish_derived(tmp,destination):
    """Publish the verified tracked-parent reports under the existing CLI names."""
    pairs=[]
    for label,name in DERIVED_OUTPUTS.items():
        for src_suffix,dst_suffix in (('.json','.json'),('-manifest.json','_manifest.json')):
            source=tmp/f'{label}-tracked{src_suffix}'
            target=destination/f'{name}{dst_suffix}'
            pairs.append((source,target))
    # Fail before publication if the complete expected population is absent.
    if not destination.is_dir() or any(not source.is_file() for source,_ in pairs):
        raise ValueError('incomplete verified derived output population')
    for source,target in pairs:
        shutil.copyfile(source,target)
        print(f'PUBLISHED verified evidence: {target.name}')

def main(publish=False):
    with tempfile.TemporaryDirectory() as tmp:
        t=Path(tmp)
        for p in FILES: (t/p).parent.mkdir(parents=True,exist_ok=True)
        def run(*args): subprocess.run([sys.executable,*map(str,args)],cwd=ROOT,check=True)
        run('cad/envelope.py','--q1',30,'--q2',-75,'--scad',t/FILES[0],'--report',t/FILES[2])
        run('cad/envelope.py','--q1',30,'--q2',-150,'--forearm-z',35,'--scad',t/FILES[1])
        run('cad/mass_budget.py','--report',t/FILES[3])
        run('cad/refine_layout.py','--scad',t/FILES[4],'--report',t/FILES[5])
        run('cad/elbow_stack.py','--scad',t/FILES[6],'--report',t/FILES[7])
        run('cad/lightweight_elbow.py','--report',t/FILES[8])
        run('cad/fork_elbow.py','--report',t/FILES[9])
        run('cad/moment_elbow.py','--report',t/FILES[10])
        run('cad/system_trade.py','--report',t/FILES[11])
        run('optimization/explore.py','--evidence-dir',t/'results','--report',t/FILES[12])
        run('optimization/cost.py','--evidence-dir',t/'results','--report',t/FILES[13])
        run('cad/integrated_elbow.py','--evidence-dir',t/'results','--report',t/FILES[14])
        for p in FILES:
            a,b=(ROOT/p).read_text(),(t/p).read_text()
            try:
                if p.endswith('.json'): compare(json.loads(a),json.loads(b))
                else: compare_scad(a,b)
            except AssertionError as exc:
                raise AssertionError(f'{p}: {exc}') from exc
            print(f'PASS evidence: {p}')
        # Derived retention proof is not a tracked numerical snapshot. Generate
        # it from both tracked and freshly regenerated parent evidence, then
        # compare the entire result and canonical provenance manifest exactly.
        for source,label in ((ROOT/'results','tracked'),(t/'results','regenerated')):
            run('cad/elbow_retention.py','--evidence-dir',source,
                '--report',t/f'retention-{label}.json','--manifest',t/f'retention-{label}-manifest.json')
        for suffix in ('.json','-manifest.json'):
            a,b=(json.loads((t/f'retention-{label}{suffix}').read_text()) for label in ('tracked','regenerated'))
            if a!=b:raise AssertionError('retention evidence mismatch '+suffix)
            print('PASS derived retention evidence: '+suffix)
        for source,label in ((ROOT/'results','tracked'),(t/'results','regenerated')):
            run('cad/elbow_abutment.py','--evidence-dir',source,
                '--report',t/f'abutment-{label}.json','--manifest',t/f'abutment-{label}-manifest.json')
        for suffix in ('.json','-manifest.json'):
            a,b=(json.loads((t/f'abutment-{label}{suffix}').read_text()) for label in ('tracked','regenerated'))
            if a!=b:raise AssertionError('abutment evidence mismatch '+suffix)
            print('PASS derived abutment evidence: '+suffix)
        for source,label in ((ROOT/'results','tracked'),(t/'results','regenerated')):
            run('cad/elbow_adapter_relief.py','--evidence-dir',source,
                '--report',t/f'relief-{label}.json','--manifest',t/f'relief-{label}-manifest.json')
        for suffix in ('.json','-manifest.json'):
            a,b=(json.loads((t/f'relief-{label}{suffix}').read_text()) for label in ('tracked','regenerated'))
            if a!=b:raise AssertionError('adapter relief evidence mismatch '+suffix)
            print('PASS derived adapter relief evidence: '+suffix)
        for source,label in ((ROOT/'results','tracked'),(t/'results','regenerated')):
            run('cad/elbow_external.py','--evidence-dir',source,
                '--report',t/f'external-{label}.json','--manifest',t/f'external-{label}-manifest.json')
        for suffix in ('.json','-manifest.json'):
            a,b=(json.loads((t/f'external-{label}{suffix}').read_text()) for label in ('tracked','regenerated'))
            if a!=b:raise AssertionError('external evidence mismatch '+suffix)
            print('PASS derived external evidence: '+suffix)
        for source,label in ((ROOT/'results','tracked'),(t/'results','regenerated')):
            run('cad/elbow_drive_interfaces.py','--evidence-dir',source,
                '--report',t/f'drive-{label}.json','--manifest',t/f'drive-{label}-manifest.json')
        for suffix in ('.json','-manifest.json'):
            a,b=(json.loads((t/f'drive-{label}{suffix}').read_text()) for label in ('tracked','regenerated'))
            if a!=b:raise AssertionError('drive interface evidence mismatch '+suffix)
            print('PASS derived drive interface evidence: '+suffix)
        for source,label in ((ROOT/'results','tracked'),(t/'results','regenerated')):
            run('cad/elbow_web_relocation.py','--evidence-dir',source,
                '--report',t/f'web-{label}.json','--manifest',t/f'web-{label}-manifest.json')
        for suffix in ('.json','-manifest.json'):
            a,b=(json.loads((t/f'web-{label}{suffix}').read_text()) for label in ('tracked','regenerated'))
            if a!=b:raise AssertionError('web relocation evidence mismatch '+suffix)
            print('PASS derived web relocation evidence: '+suffix)
        for source,label in ((ROOT/'results','tracked'),(t/'results','regenerated')):
            run('cad/elbow_torque_interfaces.py','--evidence-dir',source,
                '--report',t/f'torque-{label}.json','--manifest',t/f'torque-{label}-manifest.json')
        for suffix in ('.json','-manifest.json'):
            a,b=(json.loads((t/f'torque-{label}{suffix}').read_text()) for label in ('tracked','regenerated'))
            if a!=b:raise AssertionError('torque interface evidence mismatch '+suffix)
            print('PASS derived torque interface evidence: '+suffix)
        for source,label in ((ROOT/'results','tracked'),(t/'results','regenerated')):
            run('cad/elbow_distal_loads.py','--evidence-dir',source,
                '--report',t/f'distal-{label}.json','--manifest',t/f'distal-{label}-manifest.json')
        for suffix in ('.json','-manifest.json'):
            a,b=(json.loads((t/f'distal-{label}{suffix}').read_text()) for label in ('tracked','regenerated'))
            if a!=b:raise AssertionError('distal load evidence mismatch '+suffix)
            print('PASS derived distal load evidence: '+suffix)
        for source,label in ((ROOT/'results','tracked'),(t/'results','regenerated')):
            run('cad/elbow_tension_sensitivity.py','--evidence-dir',source,
                '--report',t/f'tension-{label}.json','--manifest',t/f'tension-{label}-manifest.json')
        for suffix in ('.json','-manifest.json'):
            a,b=(json.loads((t/f'tension-{label}{suffix}').read_text()) for label in ('tracked','regenerated'))
            if a!=b:raise AssertionError('tension sensitivity evidence mismatch '+suffix)
            print('PASS derived tension sensitivity evidence: '+suffix)
        for source,label in ((ROOT/'results','tracked'),(t/'results','regenerated')):
            run('cad/elbow_bearing_reactions.py','--evidence-dir',source,
                '--report',t/f'reactions-{label}.json','--manifest',t/f'reactions-{label}-manifest.json')
        for suffix in ('.json','-manifest.json'):
            a,b=(json.loads((t/f'reactions-{label}{suffix}').read_text()) for label in ('tracked','regenerated'))
            if a!=b:raise AssertionError('bearing reaction evidence mismatch '+suffix)
            print('PASS derived bearing reaction evidence: '+suffix)
        for source,label in ((ROOT/'results','tracked'),(t/'results','regenerated')):
            run('cad/drive_intake_traces.py','--evidence-dir',source,
                '--report',t/f'intake-{label}.json','--manifest',t/f'intake-{label}-manifest.json')
        for suffix in ('.json','-manifest.json'):
            a,b=(json.loads((t/f'intake-{label}{suffix}').read_text()) for label in ('tracked','regenerated'))
            if a!=b:raise AssertionError('drive intake evidence mismatch '+suffix)
            print('PASS derived drive intake evidence: '+suffix)
        for source,label in ((ROOT/'results','tracked'),(t/'results','regenerated')):
            run('cad/remote_inertia_drag.py','--evidence-dir',source,
                '--report',t/f'drag-{label}.json','--manifest',t/f'drag-{label}-manifest.json')
        for suffix in ('.json','-manifest.json'):
            a,b=(json.loads((t/f'drag-{label}{suffix}').read_text()) for label in ('tracked','regenerated'))
            if a!=b:raise AssertionError('remote inertia drag evidence mismatch '+suffix)
            print('PASS derived remote inertia drag evidence: '+suffix)
        for source,label in ((ROOT/'results','tracked'),(t/'results','regenerated')):
            run('cad/remote_common_envelope.py','--evidence-dir',source,
                '--report',t/f'common-{label}.json','--manifest',t/f'common-{label}-manifest.json')
        for suffix in ('.json','-manifest.json'):
            a,b=(json.loads((t/f'common-{label}{suffix}').read_text()) for label in ('tracked','regenerated'))
            if a!=b:raise AssertionError('common envelope evidence mismatch '+suffix)
            print('PASS derived common envelope evidence: '+suffix)

        if publish:
            publish_derived(t,ROOT/'results')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--publish-derived',action='store_true',help='Publish verified derived reports after all comparisons succeed')
    main(p.parse_args().publish_derived)
