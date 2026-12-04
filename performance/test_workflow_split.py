import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from workflow_split_contract import ROOT,validate_workflow,validate_execution,verify_final_files


class SplitContractTests(unittest.TestCase):
    def setUp(self):self.w=(ROOT/'.github/workflows/cad-screen.yml').read_text()

    def test_real_workflow(self):self.assertEqual(len(validate_workflow(self.w)),193)

    def test_mutations(self):
        for old,new in [('needs: prepare','needs: unrelated'),('test "$PREPARE_RESULT" = success','true'),
                        ('      - run: python cad/test_assembly_packages.py\n',''),
                        ('      - run: python cad/test_assembly_packages.py','      - run: python cad/test_assembly_readiness.py'),
                        ('            results/cad_assembly_packages/\n',''),
                        ('--as-of "$ALBA_AS_OF"','--as-of $(date -u +%F)')]:
            self.assertIn(old,self.w)
            with self.subTest(old=old),self.assertRaises(ValueError):validate_workflow(self.w.replace(old,new,1))

    def test_execution(self):
        cmds=validate_workflow(self.w)
        rows=[dict(schema='alba-performance-step-v1',github_job=stage,github_run_id='123',github_run_attempt='1',commands=cmd+'\n',exit_code=0) for stage,cmd in cmds]
        validate_execution(cmds,rows,'123','1')
        for k,v in [('github_job','other'),('github_run_attempt','2'),('exit_code',1),('exit_code',False),('commands','true')]:
            bad=copy.deepcopy(rows);bad[-1][k]=v
            with self.subTest(k=k),self.assertRaises(ValueError):validate_execution(cmds,bad,'123','1')
        with self.assertRaises(ValueError):validate_execution(cmds,rows[:-1],'123','1')

    def test_final_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            def put(name,b):
                p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b);return p
            obj=b'fixture CAD';p=put('results/cad_assembly_packages/a.obj',obj)
            put('results/cad_assembly_packages.json',json.dumps({'cad_file_manifest':[{'path':'a.obj','bytes':len(obj),'sha256':hashlib.sha256(obj).hexdigest()}]}).encode())
            for name in ('cad/a.scad','results/cad_drive_intake_traces.csv.gz','results/pareto_exploration.json','results/pareto_cost_evidence.json'):put(name,b'fixture')
            put('results/performance/dag-inventory.json',json.dumps(dict(cache_acceptance_authorized=False,dependency_closure_proven=False,same_run_handoff={},files_sha256={'cad/a.scad':hashlib.sha256(b'fixture').hexdigest()})).encode())
            self.assertEqual(verify_final_files(root),1)
            p.write_bytes(b'changed')
            with self.assertRaises(ValueError):verify_final_files(root)
            p.write_bytes(obj);put('results/cad_assembly_packages/extra.obj',b'extra')
            with self.assertRaises(ValueError):verify_final_files(root)


if __name__=='__main__':unittest.main()
