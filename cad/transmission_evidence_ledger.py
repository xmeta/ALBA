"""Structural evidence intake only; never authorizes physical motion."""
import argparse
import hashlib
import json
import re
from datetime import date
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
VERSION='alba-transmission-evidence-ledger-v1'
REQUIREMENTS=[["H0",[],["vendor_identity_reply","part_drawing_inspection","mass_inertia_ownership"]],["H1",["H0"],["fixture_risk_strength_isolation","calibration_certificates","install_tension_record","preliminary_vendor_fixture_limits","independent_fixture_authorization"]],["H2",["H1"],["synchronized_load_measurements","identified_inertia_loss_uncertainty","validity_range_residuals"]],["H3",["H2"],["manufacturer_final_selection","working_span_limits","approved_duty_test_scope"]],["H4",["H3"],["approved_stop_fault_test_scope","stop_brake_disturbance_results","safe_state_evidence"]],["H5",["H4"],["structural_allowables_fatigue_life","approved_proof_criteria","proof_thermal_results"]],["H6",["H5"],["command_envelope_uncertainty","guard_fault_tests","independent_protection_validation","release_disposition"]]]
HEX=re.compile(r'[0-9a-f]{64}')

def nonblank(x):
    return isinstance(x,str) and bool(x.strip())

def exact_keys(x,keys):
    if not isinstance(x,dict) or set(x)!=set(keys):raise ValueError('unexpected or missing fields')

def read_json(path):
    def pairs(items):
        result={}
        for k,v in items:
            if k in result:raise ValueError('duplicate key')
            result[k]=v
        return result
    def invalid(x):raise ValueError('nonfinite JSON')
    return json.loads(path.read_text(),object_pairs_hook=pairs,parse_constant=invalid)

def check_artifact(a,root):
    exact_keys(a,('role','path','sha256'))
    if not nonblank(a['role']) or not nonblank(a['path']) or not isinstance(a['sha256'],str) or not HEX.fullmatch(a['sha256']):
        raise ValueError('invalid artifact metadata')
    path=Path(a['path'])
    if path.is_absolute() or '..' in path.parts:raise ValueError('unsafe artifact path')
    p=(root/path).resolve()
    if not p.is_relative_to(root.resolve()) or not p.is_file():raise ValueError('missing or unsafe artifact')
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(65536),b''):h.update(chunk)
    if h.hexdigest()!=a['sha256']:raise ValueError('artifact digest mismatch')

def validate(data,root,as_of):
    exact_keys(data,('schema_version','configuration','fixture','gates'))
    if data['schema_version']!=VERSION:raise ValueError('wrong schema')
    for name in ('configuration','fixture'):
        if data[name] is not None and not nonblank(data[name]):raise ValueError('invalid scope')
    if not isinstance(data['gates'],list) or len(data['gates'])!=len(REQUIREMENTS):raise ValueError('gate population mismatch')
    declared={};reviewable=[]
    for gate,(id,requires,roles) in zip(data['gates'],REQUIREMENTS):
        exact_keys(gate,('id','requires','required_artifact_roles','status','record'))
        if (gate['id'],gate['requires'],gate['required_artifact_roles'])!=(id,requires,roles):raise ValueError('gate definition mismatch')
        status=gate['status'];record=gate['record']
        if status not in ('OPEN','PASS','FAIL'):raise ValueError('invalid status')
        if status=='OPEN':
            if record is not None:raise ValueError('OPEN record must be null; preserve drafts separately')
        else:
            exact_keys(record,('configuration','fixture','responsible_person','independent_reviewer','approved_scope',
                'acceptance_criteria','abort_criteria','calibration_valid_until','test_date','review_date',
                'revision','disposition','approval_reference','artifacts'))
            if not all(nonblank(record[k]) for k in record if k!='artifacts'):raise ValueError('empty record field')
            if not nonblank(data['configuration']) or not nonblank(data['fixture']) or record['configuration']!=data['configuration'] or record['fixture']!=data['fixture']:raise ValueError('scope mismatch')
            if record['responsible_person'].strip().casefold()==record['independent_reviewer'].strip().casefold():raise ValueError('independent reviewer required')
            td,rd,expiry=(date.fromisoformat(record[k]) for k in ('test_date','review_date','calibration_valid_until'))
            if not td<=rd<=as_of or expiry<td:raise ValueError('invalid dates or expired calibration at test')
            if record['disposition']!=status:raise ValueError('disposition mismatch')
            if not isinstance(record['artifacts'],list):raise ValueError('invalid artifacts')
            for a in record['artifacts']:check_artifact(a,root)
            actual=[a['role'] for a in record['artifacts']]
            if len(set(actual))!=len(actual):raise ValueError('duplicate artifact role')
            if status=='PASS':
                if set(actual)!=set(roles):raise ValueError('missing required evidence roles')
                if any(declared[x]!='PASS' for x in requires):raise ValueError('dependency not passed')
                reviewable.append(id)
            elif not actual:raise ValueError('FAIL requires retained evidence')
        declared[id]=status
    return dict(schema_version=VERSION,as_of=as_of.isoformat(),declared_statuses=declared,
                structurally_reviewable_declared_passes=reviewable,
                all_declared_pass_records_structurally_complete=len(reviewable)==len(REQUIREMENTS),
                authenticated_signatures_verified=False,physical_evidence_independently_verified=False,
                hardware_motion_authorized=False,physical_gates='OPEN',
                status='STRUCTURAL_INTAKE_ONLY_NO_AUTHORIZATION')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ledger',type=Path,default=ROOT/'config/transmission_evidence_ledger.json')
    p.add_argument('--artifact-root',type=Path,default=ROOT)
    p.add_argument('--as-of',required=True,type=date.fromisoformat)
    p.add_argument('--report',type=Path)
    a=p.parse_args();r=validate(read_json(a.ledger),a.artifact_root,a.as_of)
    output=json.dumps(r,indent=2)+'\n'
    if a.report:a.report.write_text(output)
    else:print(output,end='')
