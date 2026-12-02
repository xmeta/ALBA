import math
import unittest
from itertools import product
from envelope import ROOT
from transmission_evidence_ledger import read_json
from topology_mass_budget import classify,partition,budget

class TopologyMassBudgetTests(unittest.TestCase):
    def test_report(self):
        r=read_json(ROOT/'results/cad_topology_mass_budget.json')
        p=read_json(ROOT/'results/cad_evidence_mass_tip.json')
        self.assertEqual((r['case_count'],r['budget_count']),(72,1512))
        self.assertEqual(r['physical_gates'],'OPEN');self.assertFalse(r['hardware_motion_authorized'])
        self.assertEqual(r['actual_qualified_ids'],[]);self.assertEqual(r['target_kg'],.55)
        parents={(x['case_id'],x['design_id'],x['scenario']):x for x in p['cases']}
        self.assertEqual(len(r['cases']),72)
        self.assertEqual({(x['case_id'],x['design_id'],x['scenario']) for x in r['cases']},set(parents))
        scopes={
            'remote_transmission_only':{'remote_belt','elbow_remote_output'},
            'integrated_elbow_drive_support':{'remote_belt','elbow_remote_output','elbow_support'},
            'integrated_elbow_module':{'remote_belt','elbow_remote_output','elbow_support','elbow_upper_attachment','elbow_fore_attachment'},
            'shoulder_attachment_carrier':{'shoulder_attachment','legacy_carrier'},
            'service_integration':{'upper_services','fore_services'},
            'elbow_module_and_services':{'remote_belt','elbow_remote_output','elbow_support','elbow_upper_attachment','elbow_fore_attachment','upper_services','fore_services'},
            'elbow_module_shoulder_and_services':{'remote_belt','elbow_remote_output','elbow_support','elbow_upper_attachment','elbow_fore_attachment','shoulder_attachment','legacy_carrier','upper_services','fore_services'},
        }
        self.assertEqual({k:set(v) for k,v in r['scope_definitions'].items()},scopes)
        reserves=(0.,.025,.05);self.assertEqual(r['reserves_kg'],list(reserves))
        for x in r['cases']:
            old=parents[x['case_id'],x['design_id'],x['scenario']]
            rows={(q['owner'],q['name']):q for q in old['mass_ledger']}
            self.assertFalse(x['actual_qualified']);self.assertIsNone(x['actual_complete_BOM'])
            self.assertEqual(len(x['groups']),11)
            groups={q['group']:q for q in x['groups']}
            self.assertEqual(len(groups),11)
            ids=[tuple(k) for g in groups.values() for k in g['row_ids']]
            self.assertEqual(len(ids),len(rows));self.assertEqual(set(ids),set(rows))
            for name,g in groups.items():
                rr=[rows[tuple(k)] for k in g['row_ids']]
                self.assertFalse(g['actual_function_complete']);self.assertIsNone(g['actual_mass_kg'])
                self.assertAlmostEqual(g['mass_kg'],sum(q['mass_kg'] for q in rr),places=12)
                for owner in ('upper','fore'):
                    v=[q for q in rr if q['owner']==owner];m=g['owner_moments'][owner]
                    for k,value in (('mass_kg',sum(q['mass_kg'] for q in v)),('first_moment_kgm',sum(q['mass_kg']*q['x_m'] for q in v)),('lateral_first_moment_kgm',sum(q['mass_kg']*q.get('y_m',0.) for q in v)),('origin_inertia_kgm2',sum(q['I_com_kgm2']+q['mass_kg']*(q['x_m']**2+q.get('y_m',0.)**2) for q in v))):
                        self.assertAlmostEqual(m[k],value,places=12)
            for name,kg in (('legacy_carrier',.05),('upper_services',.035),('fore_services',.04),('remote_belt',rows['upper','remote belt incl. wrap translation']['mass_kg'])):
                self.assertAlmostEqual(groups[name]['mass_kg'],kg,places=12)
                self.assertEqual(len(groups[name]['row_ids']),1)
            self.assertAlmostEqual(groups['tool_attachment']['mass_kg'],.025742382227 if x['scenario']=='G_tip_compact' else .036582769885 if x['scenario']=='G_tip_long' else .035,places=10)
            # Exact output module names and independent annular rim mass.
            self.assertEqual({tuple(k) for k in groups['elbow_remote_output']['row_ids']},{('fore',n) for n in ('rim','web','flange_negative','flange_positive','rotor_extension','additional_fore_adapter_extension')})
            self.assertAlmostEqual(rows['fore','rim']['mass_kg'],math.pi*(34.5**2-31**2)*26.5*2810e-9,places=12)
            total=old['reconciliation']['moving_link_allocation_kg']
            self.assertAlmostEqual(x['moving_link_allocation_kg'],total,places=12)
            bs={(b['scope'],b['unallocated_mass_reserve_kg']):b for b in x['scope_budgets']}
            self.assertEqual(len(x['scope_budgets']),21);self.assertEqual(set(bs),set(product(scopes,reserves)))
            for (s,reserve),b in bs.items():
                editable=sum(groups[k]['mass_kg'] for k in scopes[s])
                fixed=total-editable;limit=.55-reserve-fixed
                self.assertEqual(set(b['replacement_group_ids']),scopes[s])
                for field,value in (('current_scope_allocation_kg',editable),('unchanged_allocation_kg',fixed),('residual_budget_signed_kg',limit),('required_net_reduction_kg',total-.55+reserve),('required_scope_reduction_fraction',(total-.55+reserve)/editable)):
                    self.assertAlmostEqual(b[field],value,places=12)
                self.assertEqual(b['zero_replacement_still_exceeds_target'],limit<0)
                if limit<0:self.assertIsNone(b['maximum_total_replacement_mass_kg'])
                else:self.assertAlmostEqual(b['maximum_total_replacement_mass_kg'],limit,places=12)
                self.assertTrue(b['all_scope_functions_must_be_replaced']);self.assertIsNone(b['actual_topology_feasible']);self.assertIsNone(b['actual_replacement_mass_kg'])
                self.assertFalse(b['actual_qualified'])
                if s=='service_integration':self.assertTrue(b['zero_replacement_still_exceeds_target'])
        self.assertEqual(len(r['scope_summary']),21)
        fixed={
            'remote_transmission_only':(-54.785013,-8.829724,72),
            'integrated_elbow_drive_support':(56.714365,80.493705,0),
            'integrated_elbow_module':(229.685580,245.515430,0),
            'shoulder_attachment_carrier':(-104.091911,-53.543191,72),
            'service_integration':(-175.799577,-119.776977,72),
            'elbow_module_and_services':(304.685580,320.515430,0),
            'elbow_module_shoulder_and_services':(450.908829,462.233634,0),
        }
        for s in r['scope_summary']:
            lo,hi,n=fixed[s['scope']];reserve=s['unallocated_mass_reserve_kg']
            self.assertAlmostEqual(s['min_signed_budget_kg'],lo/1000-reserve,places=8)
            self.assertAlmostEqual(s['max_signed_budget_kg'],hi/1000-reserve,places=8)
            self.assertEqual(s['impossible_even_zero_replacement_count'],n)
            rr=[(x,b) for x in r['cases'] for b in x['scope_budgets'] if b['scope']==s['scope'] and b['unallocated_mass_reserve_kg']==s['unallocated_mass_reserve_kg']]
            self.assertEqual(len(rr),72);self.assertEqual(s['case_count'],72)
            self.assertEqual(s['impossible_even_zero_replacement_count'],sum(b['zero_replacement_still_exceeds_target'] for x,b in rr))
            self.assertEqual(s['min_signed_budget_kg'],min(b['residual_budget_signed_kg'] for x,b in rr))
            hi=max(b['residual_budget_signed_kg'] for x,b in rr)
            self.assertEqual(s['max_signed_budget_kg'],hi)
            self.assertEqual(s['best_budget_case_ids'],[[x[k] for k in ('case_id','design_id','scenario')] for x,b in rr if b['residual_budget_signed_kg']==hi])
        sample=next(iter(parents.values()))['mass_ledger']
        with self.assertRaises(ValueError):partition(sample+[sample[0]])
        with self.assertRaises(ValueError):classify(dict(owner='fore',name='unknown'))
        with self.assertRaises(ValueError):partition([dict(q,mass_kg=float('nan')) if i==0 else q for i,q in enumerate(sample)])
        with self.assertRaises(ValueError):budget(partition(sample),'unknown',.55,0.)

if __name__=='__main__':unittest.main()
