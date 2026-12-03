"""Regression against the generated source-bound mechanism report."""
import hashlib
import json
import math
import unittest
from assembly_geometry import ROOT
from assembly_mechanism_mounts import brake_demand
from assembly_pair_transition import matched_pairs
from evidence_contract import digest


class MechanismTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=json.loads((ROOT/'results/cad_assembly_packages.json').read_text(encoding='utf8'))
        cls.s=cls.r['mechanism_studies']
        cls.root=ROOT/'results/cad_assembly_packages/mechanism_studies'

    def test_population(self):
        c=self.s['comparison']
        self.assertEqual((c['baseline_count'],c['new_design_count'],c['candidate_count'],c['observation_count']),(853,12,865,841))
        self.assertEqual(len(c['installed_ranking']['unresolved_ids']),865)
        self.assertEqual(c['installed_ranking']['proven_nondominated_ids'],[])
        self.assertEqual(len(c['studies']),12)
        for f in ('belt','spur','cable','ilm'):
            for r in self.s[f]['layouts']:
                s=c['studies'][r['candidate_id']]
                self.assertEqual(s['source_digest'],digest(r))
                self.assertEqual(s['observations'],[])
                self.assertTrue(all(v is None for v in s['actual_objective_intervals'].values()))
                self.assertTrue(s['dominance_reconsideration']['all_14_physical_gates_pass_required'])
                self.assertEqual(len(r['physical_tests']),14)
                self.assertTrue(all(g['status']=='OPEN' and g['candidate_id']==r['candidate_id'] for g in r['physical_tests']))
                self.assertIsNone(r['actual_complete_cost_JPY'])
                self.assertFalse(r['hardware_motion_authorized'])
                self.assertFalse(r['procurement_authorized'])
                for q in r.get('RFQs',r.get('procurement_delta',[])):
                    self.assertEqual(set(q['lots']),{'1','10','100'})
                    self.assertFalse(q['sent'])

    def pair_contract(self,r):
        c=r['matched_clearance']; n=c['pose_count']
        self.assertGreaterEqual(n,25)
        self.assertEqual(len(c['poses_deg']),n)
        self.assertEqual(len(set(map(tuple,c['poses_deg']))),n)
        for p in c['pairs']:
            self.assertIsNone(p['actual_interference'])
            for side in ('before','after'):
                if p[side] is not None:
                    self.assertEqual(sum(p[side]['counts'].values()),n)
                    self.assertTrue(all(q in c['poses_deg'] for q in p[side]['witnesses'].values()))
        self.assertEqual(sum(p['classification']=='matched' for p in c['pairs']),c['common_pair_count'])
        self.assertEqual(sum(p['classification']=='added' for p in c['pairs']),c['added_pair_count'])

    def cad(self,r,folder):
        self.assertEqual(r['geometry']['candidate_id'],r['candidate_id'])
        for m in r['CAD'].values():
            self.assertEqual(hashlib.sha256((folder/m['path']).read_bytes()).hexdigest(),m['sha256'])
        self.assertEqual(set(r['mesh']),{c['id'] for c in r['geometry']['components']})

    def test_belt(self):
        r,=self.s['belt']['layouts']
        self.cad(r,self.root/'belt/spring_clamp'); self.pair_contract(r)
        self.assertEqual(r['matched_clearance']['common_unclassified_positive_before'],0)
        self.assertEqual(r['matched_clearance']['common_unclassified_positive_after'],0)
        self.assertEqual(r['matched_clearance']['added_unclassified_positive'],0)
        self.assertAlmostEqual(sum(p['mass_kg'] for p in r['mass_ledger']),r['stock_only_common_metrics']['moving_allocation_kg'])
        self.assertEqual(r['common_comparison_detail']['matched_cycle_count'],24)
        self.assertEqual(r['common_comparison_detail']['stop_count'],192)
        self.assertEqual(len(r['brake_demands']),2)
        self.assertGreater(r['brake_demands'][-1]['friction_sensitivity'][0]['clamp_force_N'],
                           r['brake_demands'][-1]['friction_sensitivity'][-1]['clamp_force_N'])

    def test_spur(self):
        self.assertEqual(len(self.s['spur']['layouts']),8)
        for r in self.s['spur']['layouts']:
            self.cad(r,self.root/'spur'/r['folder']/str(int(r['post_x_mm'])))
            self.pair_contract(r); c=r['matched_clearance']
            self.assertGreater(c['changed_intent_pair_count'],0)
            self.assertNotIn(['reaction_strut_-1','reaction_wing_-1'],c['after_explicit_contacts'])
            self.assertLess(c['common_unclassified_positive_after'],c['common_unclassified_positive_before'])
            self.assertEqual(c['added_unclassified_positive'],0)
            self.assertEqual(len(r['cases']),2)
            for a in r['cases']:
                self.assertEqual(a['common_comparison_detail']['matched_cycle_count'],24)
                self.assertEqual(a['common_comparison_detail']['stop_count'],192)
                self.assertAlmostEqual(sum(p['mass_kg'] for p in a['mass_ledger']),a['stock_only_common_metrics']['moving_allocation_kg'])
                self.assertEqual(len(a['beam_sensitivity']),2)
                self.assertIsNone(a['actual_mount_capacity'])

    def test_ilm(self):
        self.assertEqual(len(self.s['ilm']['layouts']),2)
        for r in self.s['ilm']['layouts']:
            folder=self.root/'ilm'/('R'+str(int(r['flange_radius_mm'])))
            self.cad(r,folder); self.pair_contract(r)
            self.assertEqual(len(r['pose_CAD']),9)
            for a in r['pose_CAD']:
                for m in a['files'].values():
                    self.assertEqual(hashlib.sha256((folder/m['path']).read_bytes()).hexdigest(),m['sha256'])
            self.assertEqual(sorted(a['rotor_fraction_assumption'] for a in r['cases']),[.2,.25])
            for a in r['cases']:
                self.assertEqual(a['common_comparison_detail']['matched_cycle_count'],24)
                self.assertEqual(a['common_comparison_detail']['stop_count'],192)
                self.assertAlmostEqual(sum(p['mass_kg'] for p in a['mass_ledger']),a['after_common']['moving_allocation_kg'])
                self.assertEqual(len(a['contact_sensitivity']['thermal']),9)
                self.assertIsNone(a['contact_sensitivity']['actual_fastener_capacity'])

    def test_invalid(self):
        for bad in (-1.,math.inf,math.nan,True):
            with self.assertRaises(ValueError): brake_demand(bad,22.,30.,.2)
        with self.assertRaises(ValueError): brake_demand(10.,30.,22.,.2)
        with self.assertRaises(ValueError): brake_demand(10.,22.,30.,0.)
        g=self.s['belt']['layouts'][0]['geometry']
        with self.assertRaises(ValueError): matched_pairs(g,g,['missing'])


if __name__=='__main__': unittest.main()
