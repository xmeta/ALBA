"""Structural evidence intake only; never authorizes physical motion."""
import argparse
import hashlib
import json
import re
import unicodedata
from datetime import date,datetime,timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
VERSION='alba-transmission-evidence-ledger-v4'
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

def canonical_digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),
        ensure_ascii=False,allow_nan=False).encode('utf-8')).hexdigest()

def timestamp(value):
    if not nonblank(value):raise ValueError('missing timestamp')
    t=datetime.fromisoformat(value)
    if t.tzinfo is None or t.utcoffset() is None:raise ValueError('timezone required')
    return t.astimezone(timezone.utc)

def locator_key(locator):
    exact_keys(locator,('kind','value'))
    if locator['kind'] not in ('whole','section','page','measurement_id','row_range') or not nonblank(locator['value']):
        raise ValueError('invalid locator')
    value=' '.join(unicodedata.normalize('NFKC',locator['value']).split()).casefold()
    if not value or (locator['kind']=='whole' and value!='whole'):raise ValueError('invalid locator value')
    return locator['kind'],value

def check_artifact(a,root):
    exact_keys(a,('role','path','sha256','locator'))
    locator_key(a['locator'])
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

SCOPE_ROLES={'configuration':{'bom','assembly_drawing','software_configuration'},
             'fixture':{'fixture_drawing','instrument_inventory','calibration_certificates'}}

def check_scope(scope,name,root):
    if scope is None:return None
    exact_keys(scope,('id','revision','artifacts'))
    if not nonblank(scope['id']) or not nonblank(scope['revision']) or not isinstance(scope['artifacts'],list):raise ValueError('invalid scope manifest')
    for a in scope['artifacts']:check_artifact(a,root)
    roles=[a['role'] for a in scope['artifacts']]
    if len(roles)!=len(set(roles)) or set(roles)!=SCOPE_ROLES[name]:raise ValueError('scope evidence roles mismatch')
    if len({(a['sha256'],locator_key(a['locator'])) for a in scope['artifacts']})!=len(roles):raise ValueError('scope duplicate evidence locator')
    return canonical_digest(scope)

def check_incidents(incidents,root,as_of):
    if not isinstance(incidents,list):raise ValueError('invalid incident ledger')
    seen=set();out=[];quarantine=set()
    for i in incidents:
        exact_keys(i,('id','gate_id','configuration','fixture','discovered_at','deviation','response','artifacts'))
        if not all(nonblank(i[k]) for k in ('id','gate_id','deviation','response','discovered_at')) or i['id'] in seen or i['gate_id'] not in {g[0] for g in REQUIREMENTS}:raise ValueError('invalid incident identity')
        for k in ('configuration','fixture'):
            if i[k] is not None and not nonblank(i[k]):raise ValueError('invalid reported incident scope')
        if timestamp(i['discovered_at']).date()>as_of:raise ValueError('future incident')
        if not isinstance(i['artifacts'],list) or not i['artifacts']:raise ValueError('incident raw evidence required')
        for a in i['artifacts']:
            check_artifact(a,root);quarantine.add(a['sha256'])
        seen.add(i['id']);out.append(dict(id=i['id'],gate_id=i['gate_id'],record_sha256=canonical_digest(i),verified_artifacts=i['artifacts'],eligible_for_pass=False))
    return out,quarantine

CHECKPOINT_VERSION='alba-incident-checkpoint-v1'

def history_checkpoint(data,incidents,as_of,previous,pin):
    """Check append-only incident history against an independently pinned snapshot.

    The caller must obtain the latest pin outside the submitted ledger.
    This does not provide a trusted storage service or authenticate a pin.
    """
    current={i['id']:dict(record_sha256=i['record_sha256'],
        artifact_sha256s=sorted({a['sha256'] for a in i['verified_artifacts']})) for i in incidents}
    if previous is None:
        if pin is not None or data['incidents'] or any(data[k] is not None for k in ('configuration','fixture')) or any(g['status']!='OPEN' or g['record'] is not None for g in data['gates']):
            raise ValueError('external checkpoint and pin required outside empty baseline')
        seq=0;parent=None;mode='EMPTY_BASELINE_ONLY_UNPINNED'
    else:
        exact_keys(previous,('schema_version','sequence','previous_checkpoint_sha256','ledger_sha256','as_of','incidents'))
        if not isinstance(pin,str) or not HEX.fullmatch(pin) or canonical_digest(previous)!=pin:
            raise ValueError('external checkpoint pin mismatch')
        if previous['schema_version']!=CHECKPOINT_VERSION or type(previous['sequence']) is not int or previous['sequence']<0:
            raise ValueError('invalid checkpoint version or sequence')
        for k in ('ledger_sha256','previous_checkpoint_sha256'):
            value=previous[k]
            if k=='previous_checkpoint_sha256' and previous['sequence']==0:
                if value is not None:raise ValueError('invalid genesis parent')
            elif not isinstance(value,str) or not HEX.fullmatch(value):raise ValueError('invalid checkpoint hash')
        if date.fromisoformat(previous['as_of'])>as_of:raise ValueError('checkpoint date rollback')
        old=previous['incidents']
        if not isinstance(old,dict):raise ValueError('invalid checkpoint incidents')
        for key,value in old.items():
            if key not in current or current[key]!=value:raise ValueError('incident history deletion or modification')
        seq=previous['sequence']+1;parent=pin;mode='CALLER_PINNED_PREDECESSOR_CHECKED'
    checkpoint=dict(schema_version=CHECKPOINT_VERSION,sequence=seq,previous_checkpoint_sha256=parent,
                    ledger_sha256=canonical_digest(data),as_of=as_of.isoformat(),incidents=current)
    return dict(mode=mode,candidate_checkpoint=checkpoint,candidate_checkpoint_sha256=canonical_digest(checkpoint),
                external_latest_pin_authenticity_verified=False,external_persistence_verified=False)

def validate(data,root,as_of,previous_checkpoint=None,expected_previous_sha256=None):
    exact_keys(data,('schema_version','configuration','fixture','gates','incidents'))
    if data['schema_version']!=VERSION:raise ValueError('wrong schema')
    scope_hashes={name:check_scope(data[name],name,root) for name in ('configuration','fixture')}
    incidents,quarantine=check_incidents(data['incidents'],root,as_of)
    if any(a['sha256'] in quarantine for name in scope_hashes if data[name] is not None for a in data[name]['artifacts']):raise ValueError('quarantined scope artifact')
    if not isinstance(data['gates'],list) or len(data['gates'])!=len(REQUIREMENTS):raise ValueError('gate population mismatch')
    history=history_checkpoint(data,incidents,as_of,previous_checkpoint,expected_previous_sha256)
    declared={};reviewable=[];details={};reuse={};records={}
    def index(a,source,**context):
        reuse.setdefault(a['sha256'],[]).append(dict(source=source,**context,**a))
    for name in scope_hashes:
        if data[name] is not None:
            for a in data[name]['artifacts']:index(a,'scope_manifest',scope=name,scope_sha256=scope_hashes[name])
    for i in incidents:
        for a in i['verified_artifacts']:index(a,'incident',incident_id=i['id'],gate_id=i['gate_id'])
    for gate,(id,requires,roles) in zip(data['gates'],REQUIREMENTS):
        exact_keys(gate,('id','requires','required_artifact_roles','status','record'))
        if (gate['id'],gate['requires'],gate['required_artifact_roles'])!=(id,requires,roles):raise ValueError('gate definition mismatch')
        status=gate['status'];record=gate['record']
        if status not in ('OPEN','PASS','FAIL'):raise ValueError('invalid status')
        if status=='OPEN':
            if record is not None:raise ValueError('OPEN record must be null; preserve drafts separately')
        else:
            exact_keys(record,('configuration','fixture','responsible_person','independent_reviewer','approved_scope',
                'acceptance_criteria','abort_criteria','calibration_valid_from','calibration_valid_until',
                'scope_approved_at','test_started_at','test_ended_at','reviewed_at',
                'revision','disposition','approval_reference','scope_approval_artifact','artifacts','prerequisite_records'))
            if not all(nonblank(record[k]) for k in record if k not in ('artifacts','prerequisite_records','scope_approval_artifact')):raise ValueError('empty record field')
            if any(scope_hashes[k] is None or record[k]!=scope_hashes[k] for k in scope_hashes):raise ValueError('scope manifest digest mismatch')
            approval=record['scope_approval_artifact'];check_artifact(approval,root)
            index(approval,'scope_preapproval',gate_id=id,disposition=status)
            if approval['role']!='scope_preapproval':raise ValueError('wrong approval artifact role')
            if status=='PASS' and approval['sha256'] in quarantine:raise ValueError('quarantined approval artifact')
            if record['responsible_person'].strip().casefold()==record['independent_reviewer'].strip().casefold():raise ValueError('independent reviewer required')
            approved,start,end,review,cal_from,cal_until=(timestamp(record[k]) for k in
                ('scope_approved_at','test_started_at','test_ended_at','reviewed_at','calibration_valid_from','calibration_valid_until'))
            if not approved<start<=end<=review or review.date()>as_of or not cal_from<=start<=end<=cal_until:
                raise ValueError('invalid chronology, prior scope approval, or calibration interval')
            refs=record['prerequisite_records']
            if not isinstance(refs,list):raise ValueError('invalid prerequisite records')
            if status=='PASS' or refs:
                if any(declared[x]!='PASS' for x in requires):raise ValueError('dependency not passed')
                expected=[dict(id=x,revision=records[x]['revision'],record_sha256=canonical_digest(records[x])) for x in requires]
                if refs!=expected:raise ValueError('stale or mismatched prerequisite record')
                if any(timestamp(records[x]['reviewed_at'])>=start or timestamp(records[x]['reviewed_at'])>approved for x in requires):
                    raise ValueError('prerequisite approval must precede dependent scope and test')
            if record['disposition']!=status:raise ValueError('disposition mismatch')
            if not isinstance(record['artifacts'],list):raise ValueError('invalid artifacts')
            for a in record['artifacts']:
                check_artifact(a,root)
                if status=='PASS' and a['sha256'] in quarantine:raise ValueError('quarantined evidence artifact')
            actual=[a['role'] for a in record['artifacts']]
            if len(set(actual))!=len(actual):raise ValueError('duplicate artifact role')
            if len({(a['sha256'],locator_key(a['locator'])) for a in record['artifacts']})!=len(actual):raise ValueError('same content and locator reused within gate')
            for a in record['artifacts']:
                index(a,'gate_evidence',gate_id=id,disposition=status)
            if status=='PASS':
                if set(actual)!=set(roles):raise ValueError('missing required evidence roles')
                if any(declared[x]!='PASS' for x in requires):raise ValueError('dependency not passed')
                reviewable.append(id)
            elif not actual:raise ValueError('FAIL requires retained evidence')
        declared[id]=status
        if record is not None:records[id]=record
        details[id]=None if record is None else dict(revision=record['revision'],record_sha256=canonical_digest(record),
            reviewed_at=record['reviewed_at'],prerequisite_records=record['prerequisite_records'],verified_artifacts=record['artifacts'],scope_approval_artifact=record['scope_approval_artifact'])
    return dict(schema_version=VERSION,as_of=as_of.isoformat(),declared_statuses=declared,
                configuration=data['configuration'],fixture=data['fixture'],ledger_sha256=canonical_digest(data),
                scope_manifest_sha256=scope_hashes,incident_details=incidents,quarantined_artifact_digests=sorted(quarantine),
                incident_history=history,artifact_digest_index=dict(sorted(reuse.items())),
                gate_record_details=details,reused_artifact_digests={k:v for k,v in sorted(reuse.items()) if len(v)>1},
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
    p.add_argument('--previous-checkpoint',type=Path)
    p.add_argument('--expected-previous-sha256')
    a=p.parse_args();r=validate(read_json(a.ledger),a.artifact_root,a.as_of,
        read_json(a.previous_checkpoint) if a.previous_checkpoint else None,a.expected_previous_sha256)
    output=json.dumps(r,indent=2)+'\n'
    if a.report:a.report.write_text(output)
    else:print(output,end='')
