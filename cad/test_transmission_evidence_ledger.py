import copy
import hashlib
import tempfile
import unittest
from datetime import date
from pathlib import Path
from transmission_evidence_ledger import ROOT,read_json,validate,canonical_digest

class LedgerTests(unittest.TestCase):
    def test_open_template(self):
        x=validate(read_json(ROOT/'config/transmission_evidence_ledger.json'),ROOT,date(2026,12,2))
        self.assertEqual(set(x['declared_statuses'].values()),{'OPEN'})
        self.assertFalse(x['hardware_motion_authorized'])

    def test_synthetic_evidence_never_authorizes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);d=read_json(ROOT/'config/transmission_evidence_ledger.json')
            def artifact(role,path):
                raw=('SYNTHETIC '+path).encode();(root/path).write_bytes(raw)
                return dict(role=role,path=path,sha256=hashlib.sha256(raw).hexdigest(),locator=dict(kind='whole',value='whole'))
            for name,roles in (('configuration',('bom','assembly_drawing','software_configuration')),('fixture',('fixture_drawing','instrument_inventory','calibration_certificates'))):
                d[name]=dict(id='synthetic-'+name,revision='1',artifacts=[artifact(role,name+'-'+role+'.txt') for role in roles])
            records={}
            for i,gate in enumerate(d['gates']):
                artifacts=[]
                for role in gate['required_artifact_roles']:
                    path=gate['id']+'-'+role+'.txt';raw=('SYNTHETIC '+path).encode()
                    (root/path).write_bytes(raw)
                    artifacts.append(dict(role=role,path=path,sha256=hashlib.sha256(raw).hexdigest(),locator=dict(kind='whole',value='whole')))
                gate['status']='PASS'
                gate['record']=dict(configuration=canonical_digest(d['configuration']),fixture=canonical_digest(d['fixture']),responsible_person='synthetic operator',
                    independent_reviewer='synthetic reviewer',approved_scope='synthetic only',acceptance_criteria='synthetic',
                    abort_criteria='synthetic',calibration_valid_from='2026-12-01T00:00:00Z',calibration_valid_until='2026-12-03T00:00:00Z',
                    scope_approved_at=f'2026-12-02T{i*3:02d}:00:00Z',test_started_at=f'2026-12-02T{i*3+1:02d}:00:00Z',
                    test_ended_at=f'2026-12-02T{i*3+1:02d}:30:00Z',reviewed_at=f'2026-12-02T{i*3+2:02d}:00:00Z',
                    revision='synthetic',disposition='PASS',approval_reference='NOT A SIGNATURE',artifacts=artifacts,
                    scope_approval_artifact=artifact('scope_preapproval',gate['id']+'-approval.txt'),
                    prerequisite_records=[dict(id=k,revision=records[k]['revision'],record_sha256=canonical_digest(records[k])) for k in gate['requires']])
                records[gate['id']]=gate['record']
            now=date(2026,12,2)
            result=validate(d,root,now)
            self.assertTrue(result['all_declared_pass_records_structurally_complete'])
            self.assertFalse(result['hardware_motion_authorized'])
            self.assertFalse(result['authenticated_signatures_verified'])
            self.assertFalse(result['physical_evidence_independently_verified'])
            self.assertEqual(result['ledger_sha256'],canonical_digest(d))
            self.assertEqual(result['configuration'],d['configuration'])
            self.assertEqual(result['fixture'],d['fixture'])
            for k,record in records.items():
                self.assertEqual(result['gate_record_details'][k]['record_sha256'],canonical_digest(record))
                self.assertEqual(result['gate_record_details'][k]['verified_artifacts'],record['artifacts'])
            self.assertEqual(result['reused_artifact_digests'],{})
            # Shared document is permitted when its distinct content locators are explicit.
            shared=copy.deepcopy(d)
            a,b=shared['gates'][6]['record']['artifacts'][:2]
            b.update(path=a['path'],sha256=a['sha256'],locator=dict(kind='section',value='section 2'))
            out=validate(shared,root,now)
            self.assertEqual(len(out['reused_artifact_digests'][a['sha256']]),2)
            self.assertNotEqual(out['ledger_sha256'],result['ledger_sha256'])
            a['locator']=dict(kind='section',value='SECTION ２')
            b['locator']=dict(kind='section',value=' section 2 ')
            with self.assertRaises(ValueError):validate(shared,root,now)
            for change in (
                lambda x:x['gates'][0].update(status='OPEN',record=None),
                lambda x:x['gates'][1]['record']['artifacts'].pop(),
                lambda x:x['gates'][2]['record'].update(configuration='other'),
                lambda x:x['gates'][3]['record'].update(independent_reviewer=' SYNTHETIC OPERATOR '),
                lambda x:x['gates'][4]['record'].update(calibration_valid_until='2026-11-30T00:00:00Z'),
                lambda x:x['gates'][5]['record']['artifacts'][0].update(sha256='0'*64),
                lambda x:x['gates'][6]['record']['artifacts'][0].update(path='../outside'),
                lambda x:x['gates'][6].update(requires=[]),
                lambda x:x['gates'][6]['record'].update(reviewed_at='2026-12-03T00:00:00Z'),
                lambda x:x['gates'][0]['record'].update(revision='retested'),
                lambda x:x['configuration'].update(revision='2'),
                lambda x:x['fixture'].update(revision='2'),
                lambda x:x['gates'][6]['record']['scope_approval_artifact'].update(sha256='0'*64),
                lambda x:x['gates'][1]['record'].update(scope_approved_at='2026-12-02T01:00:00Z'),
                lambda x:x['gates'][1]['record'].update(test_started_at='2026-12-02T04:00:00'),
                lambda x:x['gates'][2]['record'].update(calibration_valid_from='2026-12-03T00:00:00Z')):
                bad=copy.deepcopy(d);change(bad)
                with self.assertRaises(ValueError):validate(bad,root,now)
            self.assertEqual(result['scope_manifest_sha256'],{k:canonical_digest(d[k]) for k in ('configuration','fixture')})
            rejected=copy.deepcopy(d);rejected['gates']=[{**g,'status':'OPEN','record':None} for g in rejected['gates']]
            bad_art=d['gates'][2]['record']['artifacts'][0]
            incident=dict(id='incident-1',gate_id='H2',configuration='unknown revision',fixture=None,discovered_at='2026-12-02T22:00:00Z',deviation='uncalibrated and unapproved trial',response='isolated raw data',artifacts=[bad_art])
            rejected['incidents']=[incident]
            out=validate(rejected,root,now)
            self.assertFalse(out['incident_details'][0]['eligible_for_pass'])
            self.assertEqual(out['quarantined_artifact_digests'],[bad_art['sha256']])
            self.assertFalse(out['hardware_motion_authorized'])
            replay=copy.deepcopy(d);replay['incidents']=[incident]
            with self.assertRaises(ValueError):validate(replay,root,now)
            path=root/d['gates'][0]['record']['artifacts'][0]['path'];path.write_text('tampered')
            with self.assertRaises(ValueError):validate(d,root,now)

if __name__=='__main__':unittest.main()
