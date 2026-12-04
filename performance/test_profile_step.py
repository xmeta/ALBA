import json
from pathlib import Path
import tempfile
import unittest
from profile_step import run_step,snapshot,verify_environment_handoff,dependency_constraints

class ProfileTests(unittest.TestCase):
    def test_handoff_environment(self):
        e=dict(github_job='prepare',commit='a'*40,github_head_sha=None,github_run_id='12',github_run_attempt='1',runner_os='Linux',runner_arch='X64',python='3.11.18',dependencies=[dict(name='numpy',version='2.4.0')],thread_environment={})
        c=dict(e,github_job='screen',cpu_model='different runner')
        verify_environment_handoff(e,c)
        self.assertEqual(dependency_constraints(e),'numpy==2.4.0\n')
        for k in ('commit','github_run_id','github_run_attempt','github_job','runner_os','runner_arch','python','dependencies','thread_environment'):
            with self.subTest(k=k),self.assertRaises(ValueError):verify_environment_handoff(e,dict(c,**{k:'different'}))
        for rows in ([],[dict(name='numpy',version='bad\nvalue')],[dict(name='numpy',version='1'),dict(name='NumPy',version='2')]):
            with self.assertRaises(ValueError):dependency_constraints(dict(e,dependencies=rows))

    def test_step_preserves_output_and_exit_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'results').mkdir();dest=root/'profile/steps.jsonl'
            script=root/'step.sh'
            script.write_text("printf 'abc' > results/cad_fixture.json\n")
            self.assertEqual(run_step(script,root,dest),0)
            first=json.loads(dest.read_text())
            self.assertEqual(first['exit_code'],0)
            self.assertEqual(first['observed_output_files'],[dict(path='results/cad_fixture.json',size_bytes=3)])
            self.assertEqual(first['artifact_input_bytes'],3)
            self.assertGreater(first['wall_seconds'],0.)
            for key in ('cpu_user_seconds','cpu_system_seconds','peak_single_process_rss_kib'):
                self.assertIsNotNone(first[key]);self.assertGreaterEqual(first[key],0)
            script.write_text("false | true\nprintf 'bad' > results/cad_should_not_exist.json\n")
            self.assertNotEqual(run_step(script,root,dest),0)
            rows=[json.loads(line) for line in dest.read_text().splitlines()]
            self.assertEqual(len(rows),2);self.assertNotEqual(rows[1]['exit_code'],0)
            self.assertEqual(rows[1]['observed_output_files'],[])
            self.assertFalse((root/'results/cad_should_not_exist.json').exists())
            self.assertEqual(set(snapshot(root)),{'results/cad_fixture.json'})

if __name__=='__main__':unittest.main()
