"""Check declared DAG against actual report CLI inputs and impact semantics."""
import ast
import copy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from content_cache import digest_bytes
from report_dag import ReportDAG,GRAPH,ROOT,git_changes,execution_context,bind_inventory

DATE='2026-12-03'
def spec():return json.loads(GRAPH.read_text())

class ReportDAGTests(unittest.TestCase):
    def test_cli_edges_and_workflow_order(self):
        g=ReportDAG(spec())
        self.assertEqual(len(g.nodes),56)
        self.assertEqual(sum(len(n['depends_on']) for n in g.nodes.values()),214)
        self.assertEqual(len(g.input_consumers),33)
        self.assertEqual(len(g.outputs),79)
        self.assertEqual(len(g.verified),15)
        self.assertEqual(g.unresolved_boundaries(),{})
        workflow=(ROOT/'.github/workflows/cad-screen.yml').read_text()
        positions={}
        for i,n in g.nodes.items():
            source=ast.parse((ROOT/n['script']).read_text())
            mains=[s for s in source.body if isinstance(s,ast.If) and ast.unparse(s.test)=="__name__ == '__main__'"]
            self.assertEqual(len(mains),1,i)
            inputs=set();date_sensitive=False
            scan=[mains[0]]
            if i=='assembly_packages':
                scan.extend(s for s in source.body if isinstance(s,ast.FunctionDef) and s.name in ('load_sources','generate'))
            for x in (x for root in scan for x in ast.walk(root)):
                if isinstance(x,ast.Call) and isinstance(x.func,ast.Name) and x.func.id=='load':
                    self.assertEqual(len(x.args),1)
                    self.assertIsInstance(x.args[0],ast.Constant)
                    inputs.add('results/'+x.args[0].value)
                if (isinstance(x,ast.BinOp) and isinstance(x.op,ast.Div)
                        and isinstance(x.left,ast.Attribute) and isinstance(x.left.value,ast.Name)
                        and x.left.value.id=='a' and x.left.attr=='evidence_dir'
                        and isinstance(x.right,ast.Constant)):
                    inputs.add('results/'+x.right.value)
                if isinstance(x,ast.BinOp) and isinstance(x.op,ast.Div) and isinstance(x.left,ast.Name) and x.left.id=='ROOT':
                    if isinstance(x.right,ast.Constant) and x.right.value!='results':
                        inputs.add(x.right.value)
                if isinstance(x,ast.Call) and isinstance(x.func,ast.Attribute) and x.func.attr=='add_argument':
                    date_sensitive|=any(isinstance(a,ast.Constant) and a.value=='--as-of' for a in x.args)
            declared=set(n['inputs'])|set(n['dependency_inputs'])
            if i=='verify_evidence':
                literals={s.targets[0].id:ast.literal_eval(s.value) for s in source.body
                          if isinstance(s,ast.Assign) and len(s.targets)==1 and isinstance(s.targets[0],ast.Name)
                          and s.targets[0].id in ('FILES','DERIVED_OUTPUTS')}
                self.assertEqual(set(n['verified_inputs']),set(literals['FILES']))
                self.assertEqual(set(n['outputs']),{f'results/{name}{suffix}.json'
                    for name in literals['DERIVED_OUTPUTS'].values() for suffix in ('','_manifest')})
                self.assertEqual(declared,set(literals['FILES'])|{'config/nominal.toml'})
            elif i=='domestic_axial_trade':
                # Additional implicit reads: bearing regeneration, catalogue baseline,
                # pinned evidence. The node must remain always-run.
                self.assertTrue(n['always_run_reason'])
                self.assertEqual(set(n['dependency_inputs']),{
                    'results/cad_elbow_bearing_reactions.json','results/cad_elbow_bearing_reactions_manifest.json',
                    'results/cad_integrated_elbow.json','results/cad_system_trade.json',
                    'results/cad_lightweight_elbow.json','results/cad_fork_elbow.json','results/cad_moment_elbow.json'})
            elif i=='cross_roller_handoff':
                self.assertTrue(n['always_run_reason'])
                self.assertEqual(declared-inputs,{'results/cad_fore_insert_trade.json','results/cad_system_trade.json',
                    'results/cad_lightweight_elbow.json','results/cad_fork_elbow.json','results/cad_moment_elbow.json'})
                self.assertTrue(inputs<=declared)
            elif i=='assembly_packages':
                self.assertTrue(n['always_run_reason'])
                self.assertEqual(declared-inputs,{'config/nominal.toml','bom/shoulder_bearing_leads.json','bom/nested_bearing_leads.json'})
                self.assertTrue(inputs<=declared)
            else:self.assertEqual(inputs,declared,i)
            self.assertEqual(date_sensitive,n['date_sensitive'],i)
            lines=[(j,s) for j,s in enumerate(workflow.splitlines()) if s.strip().startswith(' - run: python '+n['script']+' ') or s.strip().startswith('- run: python '+n['script']+' ')]
            lines=[(j,s) for j,s in lines if ('--publish-derived' in s if i=='verify_evidence' else '--report '+n['output'] in s)]
            self.assertEqual(len(lines),1,i);positions[i]=lines[0][0]
        for i,n in g.nodes.items():
            for d in n['depends_on']:self.assertLess(positions[d],positions[i])
        self.assertEqual(set(g.order),set(g.nodes))
        # Check coverage of simple CLI report commands; explicit exceptions
        # have hidden inputs or multi-output/validation behavior.
        import re
        simple=set(re.findall(r'- run: python cad/([a-z0-9_]+)\.py --report results/cad_[a-z0-9_]+\.json',workflow))
        self.assertEqual(simple-set(g.nodes),{'drive_intake_traces','domestic_belt_screen','domestic_packaging'})
        self.assertEqual(set(g.nodes)-simple,{'domestic_belt_quote_intake','transmission_evidence_ledger','verify_evidence','domestic_axial_trade'})

    def test_transitive_and_fail_closed_plans(self):
        g=ReportDAG(spec())
        def affected(paths,previous=DATE,complete=True):
            p=g.plan(paths,DATE,previous,complete=complete)
            self.assertFalse(p['execution_authorized']);self.assertTrue(p['full_workflow_required'])
            self.assertEqual(set(p['affected'])|set(p['unaffected']),set(g.nodes))
            self.assertFalse(set(p['affected'])&set(p['unaffected']))
            return p
        dynamic={'domestic_belt_quote_intake','transmission_evidence_ledger'}
        # All current nodes either consume unresolved external generated
        # inputs, inherit such a dependency, or resolve dynamic artifacts.
        # Independently derive the unresolved closure from raw declarations.
        raw=spec()['nodes']
        blocked={n['id'] for n in raw if n['date_sensitive'] or n.get('always_run_reason') or any(p.startswith('results/') and p not in n.get('verified_inputs',[]) for p in n['inputs'])}
        while True:
            expanded=blocked|{n['id'] for n in raw if set(n['depends_on'])&blocked}
            if expanded==blocked:break
            blocked=expanded
        self.assertEqual(blocked,set(g.nodes))
        boundaries={name:sorted(n['id'] for n in raw if name in n['inputs'])
                    for name in {p for n in raw for p in n['inputs'] if p.startswith('results/') and p not in n.get('verified_inputs',[])}}
        self.assertEqual(g.unresolved_boundaries(),boundaries)
        self.assertEqual(affected([])['unresolved_generated_inputs'],boundaries)
        self.assertEqual(len(boundaries),0)
        for paths in ([],['config/nominal.toml'],['bom/spur_support_catalogue.json'],
                      ['results/cad_monolithic_output_reference.json'],
                      ['bom/integrated_procurement_observations.json']):
            p=affected(paths)
            self.assertFalse(p['full_fallback'])
            self.assertEqual(set(p['affected']),blocked)
            self.assertEqual(p['unaffected'],[])
            for n in raw:
                for name in n['inputs']:
                    if name.startswith('results/') and name not in n.get('verified_inputs',[]):
                        self.assertIn('unresolved_generated_input:'+name,p['reasons'][n['id']])
                if n.get('always_run_reason'):self.assertIn('always_run:'+n['always_run_reason'],p['reasons'][n['id']])
        nominal=affected(['config/nominal.toml'])
        self.assertIn('integrated_procurement',nominal['affected'])
        self.assertIn('changed:config/nominal.toml',nominal['reasons']['evidence_mass_tip'])
        self.assertIn('changed:config/nominal.toml',nominal['reasons']['direct_drive_reference'])
        self.assertIn('upstream:evidence_mass_tip',nominal['reasons']['integrated_procurement'])
        self.assertIn('upstream:direct_drive_reference',nominal['reasons']['integrated_procurement'])
        # Earlier boundary reports now have explicit producer edges.
        self.assertNotIn('results/cad_evidence_mass_tip.json',g.input_consumers)
        self.assertNotIn('results/cad_direct_drive_reference.json',g.input_consumers)
        self.assertIn('evidence_mass_tip',g.nodes['integrated_procurement']['depends_on'])
        support=affected(['bom/spur_support_catalogue.json'])
        self.assertIn('changed:bom/spur_support_catalogue.json',support['reasons']['spur_support_evidence'])
        self.assertIn('upstream:spur_support_evidence',support['reasons']['supported_spur_allocation'])
        self.assertIn('upstream:supported_spur_allocation',support['reasons']['monolithic_output_reference'])
        self.assertIn('upstream:monolithic_output_reference',support['reasons']['hybrid_split_dowel'])
        for i in dynamic:
            self.assertIn('utc_date_changed_or_unknown',affected([],previous=None)['reasons'][i])
            self.assertIn('utc_date_changed_or_unknown',affected([],previous='2026-12-02')['reasons'][i])
            self.assertNotIn('utc_date_changed_or_unknown',affected([])['reasons'][i])
        for paths in (['cad/hybrid_split_dowel.py'],['new_file.py'],['.github/workflows/cad-screen.yml'],['performance/report_dag.json']):
            p=affected(paths);self.assertTrue(p['full_fallback']);self.assertEqual(set(p['affected']),set(g.nodes))
            self.assertEqual(p['unknown_paths'],paths)
        p=affected([],complete=False);self.assertTrue(p['full_fallback']);self.assertEqual(set(p['affected']),set(g.nodes))
        self.assertEqual(g.plan(['bom/spur_support_catalogue.json','config/nominal.toml'],DATE,DATE,complete=True),
            g.plan(['config/nominal.toml','bom/spur_support_catalogue.json'],DATE,DATE,complete=True))

    def test_closed_fixture_selectivity_and_boundary_propagation(self):
        def node(i,deps,inputs):
            return dict(id=i,script=f'cad/{i}.py',output=f'results/cad_{i}.json',
                depends_on=deps,inputs=inputs,date_sensitive=False)
        fixture=dict(schema='alba-report-dag-v2',scope='test only',
            nodes=[node('a',[],['config/a.json']),node('b',['a'],[]),node('c',[],['config/c.json'])])
        g=ReportDAG(fixture)
        self.assertEqual(g.plan([],DATE,DATE,complete=True)['affected'],[])
        self.assertEqual(g.plan(['config/a.json'],DATE,DATE,complete=True)['affected'],['a','b'])
        self.assertEqual(g.plan(['config/c.json'],DATE,DATE,complete=True)['affected'],['c'])
        fixture['nodes'][0]['inputs'].append('results/external.json')
        p=ReportDAG(fixture).plan(['config/c.json'],DATE,DATE,complete=True)
        self.assertEqual(set(p['affected']),{'a','b','c'})
        self.assertIn('unresolved_generated_input:results/external.json',p['reasons']['a'])
        self.assertIn('upstream:a',p['reasons']['b'])
        p=ReportDAG(fixture).plan([],DATE,DATE,complete=True)
        self.assertEqual(p['unaffected'],['c'])
        self.assertFalse(p['execution_authorized'])

    def test_multi_output_gate_and_exact_paths(self):
        def node(i,deps,inputs,**kw):
            return dict(id=i,script=f'cad/{i}.py',output=f'results/cad_{i}.json',
                        depends_on=deps,inputs=inputs,date_sensitive=False,**kw)
        snapshot='results/tracked.json';extra='results/cad_a_manifest.json'
        fixture=dict(schema='alba-report-dag-v2',scope='test only',nodes=[
            node('a',[],[snapshot],extra_outputs=[extra],verified_inputs=[snapshot],always_run_reason='unresolved'),
            node('b',['a'],[],dependency_inputs=[extra,snapshot]),
            node('c',[],['config/c.json'])])
        g=ReportDAG(fixture)
        self.assertEqual(g.outputs[extra],'a')
        self.assertNotIn(snapshot,g.outputs)
        self.assertEqual(g.verified[snapshot],'a')
        self.assertEqual(g.unresolved_boundaries(),{})
        self.assertEqual(g.plan([],DATE,DATE,complete=True)['affected'],['a','b'])
        self.assertIn('changed:'+snapshot,g.plan([snapshot],DATE,DATE,complete=True)['reasons']['a'])
        self.assertIn('changed:'+extra,g.plan([extra],DATE,DATE,complete=True)['reasons']['a'])
        for bad in ('duplicate','overlap','missing_paths','wrong_path','implicit','no_gate','not_input'):
            x=copy.deepcopy(fixture);a,b,c=x['nodes']
            if bad=='duplicate':c['extra_outputs']=[extra]
            elif bad=='overlap':c['extra_outputs']=[snapshot]
            elif bad=='missing_paths':del b['dependency_inputs']
            elif bad=='wrong_path':b['dependency_inputs']=['results/cad_c.json']
            elif bad=='implicit':c['inputs'].append(snapshot)
            elif bad=='no_gate':del a['always_run_reason']
            elif bad=='not_input':a['inputs']=[]
            with self.subTest(bad=bad),self.assertRaises(ValueError):ReportDAG(x)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for p in g.scripts|set(g.outputs)|set(g.input_consumers):
                f=root/p;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(p)
            inventory=g.inventory(root)
            self.assertEqual(inventory['generated_output_owners'],g.outputs)
            self.assertEqual(inventory['tracked_verification_gates'],g.verified)
            self.assertIn(snapshot,inventory['files_sha256'])
            (root/extra).unlink()
            with self.assertRaises(ValueError):g.inventory(root)

    def test_plan_inventory_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            def git(*args):return subprocess.check_output(['git',*args],cwd=root,stderr=subprocess.DEVNULL).decode().strip()
            git('init');git('config','user.email','fixture@example.invalid');git('config','user.name','Fixture')
            (root/'file').write_text('one');git('add','.');git('commit','-m','one');head=git('rev-parse','HEAD')
            raw=GRAPH.read_bytes()
            with patch.dict('os.environ',{'GITHUB_RUN_ID':'101','GITHUB_RUN_ATTEMPT':'2','GITHUB_JOB':'screen','ALBA_PR_HEAD_SHA':head}):
                ctx=execution_context(root,raw,head)
                self.assertEqual(ctx['checkout_head_sha'],head)
                self.assertEqual(ctx['requested_base_sha'],head)
                self.assertEqual(ctx['graph_sha256'],digest_bytes(raw))
                plan=dict(ReportDAG(spec()).plan([],DATE,DATE,complete=True),execution_context=ctx)
                blob=json.dumps(plan,sort_keys=True).encode()
                inv=dict(schema='alba-report-dag-inventory-v1')
                bound=bind_inventory(blob,ctx,inv)
                self.assertEqual(bound['prior_plan_sha256'],digest_bytes(blob))
                self.assertEqual(bound['execution_context'],ctx)
                self.assertFalse(bound['cache_acceptance_authorized'])
                self.assertFalse(bound['dependency_closure_proven'])
                for field in ctx:
                    with self.subTest(field=field),self.assertRaisesRegex(ValueError,'context mismatch'):
                        bind_inventory(blob,dict(ctx,**{field:'different'}),inv)
                with self.assertRaises(ValueError):bind_inventory(json.dumps(dict(plan,execution_authorized=True)).encode(),ctx,inv)
                with self.assertRaises(ValueError):bind_inventory(json.dumps(dict(plan,inventory={})).encode(),ctx,inv)
                self.assertNotEqual(execution_context(root,raw+b' ',head),ctx)
                (root/'file').write_text('two');git('commit','-am','two')
                with self.assertRaises(ValueError):bind_inventory(blob,execution_context(root,raw,head),inv)

    def test_same_run_handoff_binding(self):
        producer=dict(graph_sha256='a'*64,checkout_head_sha='b'*40,requested_base_sha='c'*40,
                      github_run_id='101',github_run_attempt='2',github_job='prepare',pr_head_sha='d'*40)
        consumer=dict(producer,github_job='screen')
        plan=dict(ReportDAG(spec()).plan([],DATE,DATE,complete=True),execution_context=producer)
        raw=json.dumps(plan,sort_keys=True).encode()
        m=dict(schema='alba-same-run-handoff-v1',producer_context=producer,consumer_job='screen',
               plan_sha256=digest_bytes(raw),as_of_utc=DATE,immutable_source_sha256='e'*64,
               files=[dict(path='results/performance/dag-plan.json',size_bytes=len(raw),sha256=digest_bytes(raw))])
        inv=dict(schema='alba-report-dag-inventory-v1')
        def bind(manifest=m,ctx=consumer,plan_bytes=raw,digest=None):
            b=json.dumps(manifest,sort_keys=True).encode()
            return bind_inventory(plan_bytes,ctx,inv,handoff_bytes=b,handoff_sha256=digest or digest_bytes(b))
        good=bind();self.assertEqual(good['prior_plan_sha256'],digest_bytes(raw))
        self.assertEqual(good['execution_context'],consumer);self.assertEqual(good['same_run_handoff']['producer_context'],producer)
        self.assertFalse(good['cache_acceptance_authorized']);self.assertFalse(good['dependency_closure_proven'])
        with self.assertRaises(ValueError):bind_inventory(raw,consumer,inv)
        for k in consumer:
            with self.subTest(context=k),self.assertRaises(ValueError):bind(ctx=dict(consumer,**{k:'bad'}))
        for k in ('schema','consumer_job','plan_sha256','as_of_utc','immutable_source_sha256'):
            with self.subTest(manifest=k),self.assertRaises(ValueError):bind(dict(m,**{k:'bad'}))
        for files in ([],m['files']*2,[dict(m['files'][0],size_bytes=1)],[dict(m['files'][0],path='../bad')],
                      [dict(m['files'][0],path='cad/report.py')]):
            with self.subTest(files=files),self.assertRaises(ValueError):bind(dict(m,files=files))
        with self.assertRaises(ValueError):bind(digest='0'*64)
        with self.assertRaises(ValueError):bind(plan_bytes=raw+b' ')
        with self.assertRaises(ValueError):bind(dict(m,producer_context=dict(producer,github_job='other')))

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
