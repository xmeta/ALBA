import copy
import hashlib
import tempfile
import unittest
from datetime import date
from pathlib import Path
from transmission_evidence_ledger import ROOT,read_json,validate

class LedgerTests(unittest.TestCase):
    def test_open_template(self):
        x=validate(read_json(ROOT/'config/transmission_evidence_ledger.json'),ROOT,date(2026,12,2))
        self.assertEqual(set(x['declared_statuses'].values()),{'OPEN'})
        self.assertFalse(x['hardware_motion_authorized'])

    def test_synthetic_evidence_never_authorizes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);d=read_json(ROOT/'config/transmission_evidence_ledger.json')
            d['configuration']='synthetic-config';d['fixture']='synthetic-fixture'
            for gate in d['gates']:
                artifacts=[]
                for role in gate['required_artifact_roles']:
                    path=gate['id']+'-'+role+'.txt';raw=('SYNTHETIC '+path).encode()
                    (root/path).write_bytes(raw)
                    artifacts.append(dict(role=role,path=path,sha256=hashlib.sha256(raw).hexdigest()))
                gate['status']='PASS'
                gate['record']=dict(configuration=d['configuration'],fixture=d['fixture'],responsible_person='synthetic operator',
                    independent_reviewer='synthetic reviewer',approved_scope='synthetic only',acceptance_criteria='synthetic',
                    abort_criteria='synthetic',calibration_valid_until='2026-12-02',test_date='2026-12-01',review_date='2026-12-02',
                    revision='synthetic',disposition='PASS',approval_reference='NOT A SIGNATURE',artifacts=artifacts)
            now=date(2026,12,2)
            result=validate(d,root,now)
            self.assertTrue(result['all_declared_pass_records_structurally_complete'])
            self.assertFalse(result['hardware_motion_authorized'])
            self.assertFalse(result['authenticated_signatures_verified'])
            self.assertFalse(result['physical_evidence_independently_verified'])
            for change in (
                lambda x:x['gates'][0].update(status='OPEN',record=None),
                lambda x:x['gates'][1]['record']['artifacts'].pop(),
                lambda x:x['gates'][2]['record'].update(configuration='other'),
                lambda x:x['gates'][3]['record'].update(independent_reviewer=' SYNTHETIC OPERATOR '),
                lambda x:x['gates'][4]['record'].update(calibration_valid_until='2026-11-30'),
                lambda x:x['gates'][5]['record']['artifacts'][0].update(sha256='0'*64),
                lambda x:x['gates'][6]['record']['artifacts'][0].update(path='../outside'),
                lambda x:x['gates'][6].update(requires=[]),
                lambda x:x['gates'][6]['record'].update(review_date='2026-12-03')):
                bad=copy.deepcopy(d);change(bad)
                with self.assertRaises(ValueError):validate(bad,root,now)
            path=root/d['gates'][0]['record']['artifacts'][0]['path'];path.write_text('tampered')
            with self.assertRaises(ValueError):validate(d,root,now)

if __name__=='__main__':unittest.main()
