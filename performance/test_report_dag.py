"""Check declared DAG against actual report CLI inputs and impact semantics."""
import ast
import copy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from report_dag import ReportDAG,GRAPH,ROOT,git_changes

DATE='2026-12-03'
def spec():return json.loads(GRAPH.read_text())

class ReportDAGTests(unittest.TestCase):
    def test_cli_edges_and_workflow_order(self):
        g=ReportDAG(spec())
        self.assertEqual(len(g.nodes),12)
        workflow=(ROOT/'.github/workflows/cad-screen.yml').read_text()
        positions={}
        for i,n in g.nodes.items():
            source=ast.parse((ROOT/n['script']).read_text())
            mains=[s for s in source.body if isinstance(s,ast.If) and ast.unparse(s.test)=="__name__ == '__main__'"]
            self.assertEqual(len(mains),1,i)
            inputs=set();date_sensitive=False
            for x in ast.walk(mains[0]):
                if isinstance(x,ast.Call) and isinstance(x.func,ast.Name) and x.func.id=='load':
                    self.assertEqual(len(x.args),1)
                    self.assertIsInstance(x.args[0],ast.Constant)
                    inputs.add('results/'+x.args[0].value)
                if isinstance(x,ast.BinOp) and isinstance(x.op,ast.Div) and isinstance(x.left,ast.Name) and x.left.id=='ROOT':
                    if isinstance(x.right,ast.Constant) and x.right.value!='results':
                        inputs.add(x.right.value)
                if isinstance(x,ast.Call) and isinstance(x.func,ast.Attribute) and x.func.attr=='add_argument':
                    date_sensitive|=any(isinstance(a,ast.Constant) and a.value=='--as-of' for a in x.args)
            declared=set(n['inputs'])|{g.nodes[d]['output'] for d in n['depends_on']}
            self.assertEqual(inputs,declared,i)
            self.assertEqual(date_sensitive,n['date_sensitive'],i)
            lines=[(j,s) for j,s in enumerate(workflow.splitlines()) if s.strip().startswith(' - run: python '+n['script']+' ') or s.strip().startswith('- run: python '+n['script']+' ')]
            lines=[(j,s) for j,s in lines if '--report '+n['output'] in s]
            self.assertEqual(len(lines),1,i);positions[i]=lines[0][0]
        for i,n in g.nodes.items():
            for d in n['depends_on']:self.assertLess(positions[d],positions[i])
        self.assertEqual(set(g.order),set(g.nodes))

    def test_transitive_and_fail_closed_plans(self):
        g=ReportDAG(spec())
        def affected(paths,previous=DATE,complete=True):
            p=g.plan(paths,DATE,previous,complete=complete)
            self.assertFalse(p['execution_authorized']);self.assertTrue(p['full_workflow_required'])
            self.assertEqual(set(p['affected'])|set(p['unaffected']),set(g.nodes))
            self.assertFalse(set(p['affected'])&set(p['unaffected']))
            return p
        dynamic={'domestic_belt_quote_intake','transmission_evidence_ledger'}
        self.assertEqual(set(affected([])['affected']),dynamic)
        self.assertEqual(set(affected(['bom/spur_support_catalogue.json'])['affected']),
            {'spur_support_evidence','supported_spur_allocation','monolithic_output_reference','hybrid_split_dowel'}|dynamic)
        self.assertEqual(set(affected(['results/cad_monolithic_output_reference.json'])['affected']),
            {'monolithic_output_reference','hybrid_split_dowel'}|dynamic)
        self.assertEqual(set(affected(['bom/integrated_procurement_observations.json'])['affected']),{'integrated_procurement'}|dynamic)
        self.assertEqual(set(affected([],previous='2026-12-02')['affected']),{'domestic_belt_quote_intake','transmission_evidence_ledger'})
        self.assertEqual(set(affected([],previous=None)['affected']),dynamic)
        for i in dynamic:
            self.assertIn('utc_date_changed_or_unknown',affected([],previous=None)['reasons'][i])
            self.assertNotIn('utc_date_changed_or_unknown',affected([])['reasons'][i])
        for paths in (['cad/hybrid_split_dowel.py'],['new_file.py'],['.github/workflows/cad-screen.yml'],['performance/report_dag.json']):
            p=affected(paths);self.assertTrue(p['full_fallback']);self.assertEqual(set(p['affected']),set(g.nodes))
            self.assertEqual(p['unknown_paths'],paths)
        p=affected([],complete=False);self.assertTrue(p['full_fallback']);self.assertEqual(set(p['affected']),set(g.nodes))
        self.assertEqual(g.plan(['bom/spur_support_catalogue.json','config/nominal.toml'],DATE,DATE,complete=True),
            g.plan(['config/nominal.toml','bom/spur_support_catalogue.json'],DATE,DATE,complete=True))

    def test_graph_and_path_rejections(self):
        base=spec()
        for change in ('duplicate','unknown','cycle','duplicate_output','implicit_edge','unsafe_path','date_type'):
            bad=copy.deepcopy(base);nodes=bad['nodes']
            if change=='duplicate':nodes.append(copy.deepcopy(nodes[0]))
            elif change=='unknown':nodes[0]['depends_on'].append('absent')
            elif change=='cycle':nodes[0]['depends_on'].append('hybrid_split_dowel')
            elif change=='duplicate_output':nodes[1]['output']=nodes[0]['output']
            elif change=='implicit_edge':nodes[1]['inputs'].append(nodes[0]['output'])
            elif change=='unsafe_path':nodes[0]['inputs'].append('../outside')
            else:nodes[0]['date_sensitive']=1
            with self.subTest(change=change),self.assertRaises(ValueError):ReportDAG(bad)
        for path in ('','../outside','/outside','cad//a','cad\\a','cad/./a','.') :
            with self.subTest(path=path),self.assertRaises(ValueError):ReportDAG(base).plan([path],DATE,DATE,complete=True)

    def test_git_committed_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            def git(*args):return subprocess.check_output(['git',*args],cwd=root,stderr=subprocess.DEVNULL).decode().strip()
            git('init');git('config','user.email','fixture@example.invalid');git('config','user.name','Fixture')
            (root/'old').write_text('old');(root/'deleted').write_text('delete')
            git('add','.');git('commit','-m','base');base=git('rev-parse','HEAD')
            (root/'old').rename(root/'new');(root/'deleted').unlink();(root/'added').write_text('added')
            git('add','-A');git('commit','-m','change')
            changed,complete,origin=git_changes(root,base)
            self.assertTrue(complete);self.assertEqual(origin,'committed_delta')
            self.assertEqual(set(changed),{'old','new','deleted','added'})
            self.assertFalse(git_changes(root,'0'*40)[1])
            self.assertFalse(git_changes(root,'HEAD')[1])
            (root/'untracked').write_text('dirty')
            self.assertEqual(git_changes(root,base),([],False,'dirty_worktree'))

if __name__=='__main__':unittest.main()
