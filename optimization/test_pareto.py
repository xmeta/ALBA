import copy
import unittest
from pareto import ISSUE_GROUPS, dominates, rank
from explore import ROOT, report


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
        g=self.r['profiles'][1];c=next(c for c in g['candidates'] if c['id']=='cantilever-09')
        self.assertAlmostEqual(c['metrics']['subtotal_kg'],.22461508203383126)
        self.assertIn(c['id'],g['ranking']['conditional_front_ids'])
        self.assertGreater(c['metrics']['subtotal_kg'],.188554)
        self.assertEqual(self.r['profiles'][3]['ranking']['conditional_front_ids'],['moment-08'])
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

if __name__=='__main__':unittest.main()
