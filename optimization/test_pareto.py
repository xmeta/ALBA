import copy
import json
import tempfile
from pathlib import Path
from unittest.mock import patch
import unittest
from pareto import ISSUE_GROUPS, dominates, rank
from explore import ROOT, report
from evidence_contract import SOURCES, VERSION, stable_id, PINNED, load_evidence, canonical


class RankingTests(unittest.TestCase):
    def setUp(self):
        self.p=dict(id='fixture',objectives={'mass':'min','margin':'max'},screens=['proxy'])
    def c(self,id,mass,margin,screen=True):
        return dict(id=id,profile='fixture',metrics=dict(mass=mass,margin=margin),screens=dict(proxy=screen),physical_issue_groups={k:'OPEN' for k in ISSUE_GROUPS})
    def test_exact_mixed_dominance_and_ties(self):
        a,b,c,d,e=[self.c(*x) for x in [('a',1,2),('b',2,3),('c',2,1),('d',1,2),('e',1,1)]]
        r=rank(self.p,[a,b,c,d,e]);self.assertEqual(r['conditional_front_ids'],['a','b','d'])
        self.assertEqual(r['dominated_by'],{'c':['a','b','d','e'],'e':['a','d']})
        self.assertFalse(dominates(a['metrics'],d['metrics'],self.p['objectives']))
        self.assertEqual(r['axis_extreme_ids'],{'mass':'a','margin':'b'})
        self.assertEqual(r,rank(self.p,[e,d,c,b,a]))
    def test_fail_open_and_missing_distinct(self):
        a=self.c('a',1,1);b=self.c('b',0,100);b['physical_issue_groups']['2']='FAIL'
        c=self.c('c',0,100,False);d=self.c('d',0,100,None);e=self.c('e',0,None)
        r=rank(self.p,[a,b,c,d,e]);self.assertEqual(r['conditional_front_ids'],['a'])
        self.assertEqual({x['id']:x['reasons'] for x in r['excluded']},{'b':['physical_fail:2'],'c':['screen_fail:proxy'],'d':['screen_unknown:proxy'],'e':['objective_missing:margin']})
        self.assertFalse(r['release_authority'])
        a['physical_issue_groups']={k:'PASS' for k in ISSUE_GROUPS};self.assertFalse(rank(self.p,[a])['release_authority'])
    def test_no_cost_imputation(self):
        p=copy.deepcopy(self.p);p['objectives']['cost']='min'
        self.assertEqual(rank(p,[self.c('a',1,1)])['conditional_front_ids'],[])
    def test_invalid_inputs_fail_closed(self):
        a=self.c('a',1,1)
        for bad in [self.c('b',float('nan'),1),self.c('b',True,1),{**a,'profile':'other'}, {**a,'physical_issue_groups':{}}, {**a,'screens':{'proxy':'PASS'}}]:
            with self.assertRaises(ValueError):rank(self.p,[bad])
        with self.assertRaises(ValueError):rank(self.p,[a,a])
        with self.assertRaises(ValueError):dominates(a['metrics'],a['metrics'],{'mass':'invalid'})
    def test_bitset_matches_scalar_oracle(self):
        import random
        rng=random.Random(1729)
        for n in (0,1,2,17,65,129,257):
            for directions in (('min','max'),('max','min'),('min','min'),('max','max')):
                p=copy.deepcopy(self.p)
                p['objectives']=dict(zip(('mass','margin'),directions))
                # Integers beyond float exactness, signed zero, adjacent
                # floats and ties must preserve Python comparison semantics.
                values=[-2**60,-2**60+1,-1.,-0.,0,1.,1.0000000000000002,2**53,2**53+1,2**60]
                cases=[self.c(f'candidate-{i:04d}',rng.choice(values),rng.choice(values)) for i in range(n)]
                expected={a['id']:sorted(b['id'] for b in cases if dominates(b['metrics'],a['metrics'],p['objectives'])) for a in cases}
                rng.shuffle(cases)
                got=rank(p,cases)
                self.assertEqual(got['conditional_front_ids'],sorted(k for k,v in expected.items() if not v))
                self.assertEqual(got['dominated_by'],{k:v for k,v in expected.items() if v})
                front=got['conditional_front_ids'];by={c['id']:c for c in cases}
                self.assertEqual(got['axis_extreme_ids'],{k:min(front,key=lambda i:((1 if d=='min' else -1)*by[i]['metrics'][k],i)) for k,d in p['objectives'].items()} if front else {})
                self.assertEqual(got,rank(p,list(reversed(cases))))
    def test_bitset_large_tied_groups(self):
        cases=[self.c(f'case-{i:04d}',i//32,100-i//32) for i in range(1728)]
        result=rank(self.p,cases)
        self.assertEqual(result['conditional_front_ids'],[f'case-{i:04d}' for i in range(32)])
        for i in range(32,1728):
            self.assertEqual(result['dominated_by'][f'case-{i:04d}'],[f'case-{j:04d}' for j in range(i//32*32)])
    def test_empty(self):
        r=rank(self.p,[]);self.assertEqual(r['conditional_front_ids'],[]);self.assertEqual(r['axis_extreme_ids'],{})


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.r=report(ROOT/'results')
    def test_cohort_coverage_and_unavailable_release(self):
        self.assertEqual(self.r['status'],'RESEARCH_PARETO_ONLY_OPEN')
        self.assertEqual(self.r['full_system_cost_performance_front_ids'],[])
        self.assertEqual(self.r['hardware_verified_front_ids'],[])
        self.assertEqual([(g['ranking']['candidate_count'],g['ranking']['eligible_count'],len(g['ranking']['conditional_front_ids'])) for g in self.r['profiles']],[(15,15,3),(21,8,8),(24,0,0),(20,4,1)])
        for g in self.r['profiles']:
            for c in g['candidates']:
                self.assertIsNone(c['metrics']['complete_cost_JPY']);self.assertIsNone(c['metrics']['assembled_TCP_rms_m']);self.assertTrue(all(v=='OPEN' for v in c['physical_issue_groups'].values()))
    def test_mass_not_global_rejection(self):
        g=self.r['profiles'][1];c=next(c for c in g['candidates'] if c['source_case']==dict(bearing='61903-2RS1',spacing_mm=20,shaft_id_mm=12))
        self.assertAlmostEqual(c['metrics']['subtotal_kg'],.22461508203383126)
        self.assertIn(c['id'],g['ranking']['conditional_front_ids'])
        self.assertGreater(c['metrics']['subtotal_kg'],.188554)
        self.assertEqual(self.r['profiles'][3]['ranking']['conditional_front_ids'],[stable_id('moment',dict(bearing='RE 3010',ring_z_mm=0.,forearm_z_mm=30.))])
    def test_unknown_gap_not_collision(self):
        g=self.r['profiles'][2]
        self.assertTrue(any(c['screens']['local_proxy_gap'] is None for c in g['candidates']))
        self.assertTrue(any(c['screens']['local_proxy_gap'] is False for c in g['candidates']))
        self.assertEqual(sum('supplemental_source' in c for c in g['candidates']),1)
    def test_all_fronts_independent_pair_check(self):
        for g in self.r['profiles']:
            r=g['ranking'];p=g['profile'];excluded={c['id'] for c in r['excluded']};eligible=[c for c in g['candidates'] if c['id'] not in excluded]
            def dom(a,b):
                x=[(a['metrics'][k]-b['metrics'][k])*(1 if d=='min' else -1) for k,d in p['objectives'].items()]
                return max(x)<=0 and min(x)<0
            expected=sorted(c['id'] for c in eligible if not any(dom(b,c) for b in eligible))
            self.assertEqual(expected,r['conditional_front_ids'])
            for c in eligible:
                if c['id'] not in expected:self.assertTrue(any(dom(b,c) for b in eligible if b['id'] in expected))

class ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = {k:json.loads((ROOT/'results'/v).read_text()) for k,v in SOURCES.items()}
        cls.expected = report(ROOT/'results')

    def evaluate(self, edit):
        d=copy.deepcopy(self.base); edit(d)
        with tempfile.TemporaryDirectory() as tmp:
            for k,v in SOURCES.items(): (Path(tmp)/v).write_text(json.dumps(d[k],allow_nan=False))
            return report(Path(tmp))

    def test_protocol_deletion_and_guard_reject(self):
        def review_counterexample(d):
            c=d['system']['cases'][0]; b=c['benchmarks'][1]
            b['moves']={'counterrotation':b['moves']['counterrotation']}; c['benchmarks']=[b]
        def move_deleted(d): del d['system']['cases'][0]['benchmarks'][0]['moves']['forearm_only']
        def unknown_guard(d): d['system']['cases'][0]['benchmarks'][0]['moves']['corotation']['passes_existing_peak_model']=None
        def voltage_changed(d): d['system']['guard_configuration']['bus_voltage_V']=41.
        def payload_changed(d): d['system']['cases'][0]['benchmarks'][0]['payload_kg']=2.
        def mismatch_changed(d): d['system']['nominal_balance_mismatch'][1]=d['system']['nominal_balance_mismatch'][0]
        for edit in (review_counterexample,move_deleted,unknown_guard,voltage_changed,payload_changed,mismatch_changed):
            with self.subTest(edit=edit.__name__),self.assertRaises(ValueError): self.evaluate(edit)

    def test_all_profile_case_keys_fail_closed(self):
        for kind in SOURCES:
            with self.subTest(kind=kind),self.assertRaises(ValueError):
                self.evaluate(lambda d: d[kind]['cases'].__setitem__(1,copy.deepcopy(d[kind]['cases'][0])))

    def test_conditions_and_supplement_reject(self):
        def threshold(d): d['cantilever']['assumed_radial_ratio_threshold']=1.5
        def proof(d): d['moment']['cases'][0]['radial_force_screen_N']-=10
        def fork_reference(d): d['fork']['reference']['shaft_id_mm']=14
        def wrong_supplement(d): d['moment']['adaptive_fork']['candidate']['reach_mm']=60.
        def changed_certificate(d): d['moment']['adaptive_fork']['pairs'][0]['lower_mm']+=1
        def false_flag(d): d['cantilever']['cases'][0]['exploratory_filters']['radial_ratio']=True
        def missing_value(d): del d['cantilever']['cases'][0]['subtotal_kg']
        for edit in (threshold,proof,fork_reference,wrong_supplement,changed_certificate,false_flag,missing_value):
            with self.subTest(edit=edit.__name__),self.assertRaises(ValueError): self.evaluate(edit)

    def test_stable_ids_and_roundoff(self):
        def reorder(d):
            for x in d.values(): x['cases'].reverse()
            d['system']['cases'][0]['benchmarks'][0]['moves']['corotation']['bus_peak_W']+=1e-10
        self.assertEqual(self.evaluate(reorder),self.expected)
        ids=set()
        for kind,g in zip(SOURCES,self.expected['profiles']):
            self.assertIn('UNDETERMINED',g['profile']['engineering_significance'])
            for c in g['candidates']:
                self.assertEqual(c['id'],stable_id(kind,c['source_case']))
                self.assertEqual(c['source_schema_version'],VERSION)
                self.assertEqual(c['source_sha256'],PINNED[kind]);self.assertNotIn(c['id'],ids);ids.add(c['id'])
        self.assertEqual(len(ids),80)

    def test_pinned_reference_and_config_reject(self):
        with patch.dict(PINNED,{'system':'0'*64}):
            with self.assertRaisesRegex(ValueError,'digest changed'): load_evidence(ROOT/'results')
        with patch('evidence_contract.CONFIG_SHA256','0'*64):
            with self.assertRaisesRegex(ValueError,'nominal config changed'): load_evidence(ROOT/'results')

    def test_duplicate_json_properties_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            for k,v in SOURCES.items(): (Path(tmp)/v).write_text(json.dumps(self.base[k]))
            p=Path(tmp)/SOURCES['system'];p.write_text(p.read_text().replace('"case_count": 15','"case_count": 15, "case_count": 15',1))
            with self.assertRaisesRegex(ValueError,'duplicate JSON property'):report(Path(tmp))

if __name__=='__main__':unittest.main()
