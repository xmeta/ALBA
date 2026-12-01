import math
import unittest
from elbow_torque_interfaces import ROOT,report,manifest,contact_properties,cut_minimum
from evidence_contract import digest

class TorqueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.r=report(ROOT/'results')

    def test_contact_oracles(self):
        a=dict(name='a',ri=2.,ro=4.,z0=0.,z1=1.)
        b=dict(name='b',ri=3.,ro=5.,z0=1.,z1=2.)
        x=contact_properties(a,b)
        self.assertAlmostEqual(x['area_mm2'],7*math.pi)
        self.assertAlmostEqual(x['radial_first_moment_mm3'],2*math.pi/3*37)
        y=contact_properties(a,dict(name='c',ri=4.,ro=5.,z0=0.,z1=1.))
        self.assertAlmostEqual(y['area_mm2'],8*math.pi)
        self.assertAlmostEqual(y['radial_first_moment_mm3'],32*math.pi)
        with self.assertRaises(ValueError):contact_properties(a,dict(name='d',ri=4.,ro=5.,z0=1.,z1=2.))

    def test_parallel_and_disconnected_cut(self):
        edge=lambda a,b,j:dict(pair=[a,b],radial_first_moment_mm3=j)
        edges=[edge('s','a',2),edge('a','t',4),edge('s','b',3),edge('b','t',1)]
        c=cut_minimum({'s','t','a','b'},edges,'s','t')
        self.assertEqual(c['cut_count'],4)
        self.assertEqual(c['minimum_moment_sum_mm3'],3)
        self.assertEqual(c['limiting_cuts'][0]['source_side'],['b','s'])
        self.assertEqual(c['necessary_peak_traction_lower_bound_MPa'][0]['traction_MPa'],10000/3)
        x=cut_minimum({'s','a','t'},[edge('s','a',1)],'s','t')
        self.assertEqual(x['minimum_moment_sum_mm3'],0)
        self.assertIsNone(x['necessary_peak_traction_lower_bound_MPa'][0]['traction_MPa'])

    def test_candidates(self):
        self.assertEqual(len(self.r['cases']),24)
        self.assertEqual(len({x['parent_case_id'] for x in self.r['cases']}),24)
        for c in self.r['cases']:
            self.assertEqual(c['physical_gates'],'OPEN')
            self.assertEqual(c['cut_count'],2**(len(c['nodes'])-2))
            self.assertEqual(c['source'],'rim')
            self.assertTrue(all(set(e['pair'])<=set(c['nodes']) for e in c['edges']))
            disconnected=c['bearing']=='61903-2RS1' and c['web_mode']=='negative'
            self.assertEqual(c['minimum_moment_sum_mm3']==0,disconnected)
            if disconnected:continue
            by={frozenset(e['pair']):e for e in c['edges']}
            mode=c['web_mode'];g=c['side_gap_mm']
            if mode!='centered':
                e=by[frozenset(('web','flange_'+mode))]
                self.assertAlmostEqual(e['radial_first_moment_mm3'],2*math.pi*31**2*(.5+g))
                # This single edge separates the web/adapter/hub assembly
                # from rim and flanges. It need not be the minimum cut.
                self.assertLessEqual(c['minimum_moment_sum_mm3'],e['radial_first_moment_mm3']+1e-8)
            for x in c['necessary_peak_traction_lower_bound_MPa']:
                self.assertAlmostEqual(x['traction_MPa']*c['minimum_moment_sum_mm3'],x['torque_Nm']*1000)
        self.assertEqual(sum(x['parent_local_pass'] for x in self.r['cases']),6)
        self.assertEqual(manifest(self.r)['canonical_report_sha256'],digest(self.r))

    def test_reject_invalid_graph(self):
        e=lambda p:dict(pair=p,radial_first_moment_mm3=1.)
        for edges in ([e(['a','b']),e(['b','a'])],[e(['a','b','a'])],[e(['a','a'])],[e(['a','c'])]):
            with self.assertRaises(ValueError):cut_minimum({'a','b'},edges,'a','b')
        with self.assertRaises(ValueError):cut_minimum(['a','b','b'],[],'a','b')
        with self.assertRaises(ValueError):cut_minimum(['a',2],[],'a',2)

    def test_independent_min_cut(self):
        for c in self.r['cases']:
            b=c['bearing'];mode=c['web_mode'];g=c['side_gap_mm'];local=c['adapter_mode']=='local_counterbore'
            h=18 if b=='61903-2RS1' else 19
            sink='adapter_body' if local else 'adapter'
            if mode=='negative' and h==18:
                K=0.;edges=set()
            elif mode=='negative':
                K=2*math.pi*h*h
                edges={frozenset(('web','hub'))}
            elif mode=='positive' and g==0.:
                K=math.pi*31**2
                edges={frozenset(('web','flange_positive'))}
            else:
                K=2*math.pi*h*h*2.5
                if mode=='centered':edges={frozenset(('web','hub'))}
                else:
                    edges={frozenset(('web',sink))}
                    if h==19:
                        edges.add(frozenset(('web','hub')))
                        if local:edges.add(frozenset(('web','adapter_relief')))
            self.assertAlmostEqual(c['minimum_moment_sum_mm3'],K,places=8)
            # All limiting cuts must have the independent crossing set.
            for cut in c['limiting_cuts']:
                self.assertEqual({frozenset(p) for p in cut['crossing_pairs']},edges)
            self.assertEqual([x['torque_Nm'] for x in c['necessary_peak_traction_lower_bound_MPa']],[10.,30.,40.,60.])
            for x in c['necessary_peak_traction_lower_bound_MPa']:
                if K:self.assertAlmostEqual(x['traction_MPa'],1000*x['torque_Nm']/K)
                else:self.assertIsNone(x['traction_MPa'])

if __name__=='__main__':unittest.main()
