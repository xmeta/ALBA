import math
import unittest
from itertools import product
from envelope import ROOT
from transmission_evidence_ledger import read_json
from distal_stock_lightening import transform

class DistalLighteningTests(unittest.TestCase):
    def test_report(self):
        r=read_json(ROOT/'results/cad_distal_stock_lightening.json')
        p=read_json(ROOT/'results/cad_integrated_link_allocations.json')
        own=read_json(ROOT/'results/cad_shoulder_ownership.json')
        self.assertEqual((r['case_count'],r['normal_cycle_count'],r['stop_condition_count'],r['shoulder_demand_count']),(60,4320,11520,300))
        self.assertEqual(r['physical_gates'],'OPEN');self.assertFalse(r['hardware_motion_authorized'])
        self.assertEqual(r['actual_qualified_ids'],[]);self.assertEqual(r['target_moving_link_kg'],.55)
        parents={(x['case_id'],x['design_id']):x for x in p['cases'] if x['architecture']=='cross' and x['design_id']!='control'}
        self.assertEqual(len(parents),12)
        ownby={(x['case_id'],x['design_id']):x for x in own['cases'] if x['architecture']=='cross' and x['reconciliation']['mode']=='additive_retained'}
        variants=('control','root_pockets','distal_pockets','distal_slots','combined')
        self.assertEqual(len(r['cases']),60)
        self.assertEqual({(x['case_id'],x['design_id'],x['variant']) for x in r['cases']},{(*k,v) for k,v in product(parents,variants)})
        root=2*(26*16-(4-math.pi)*4)*4*2810e-9
        distal=(2*(24*12-(4-math.pi)*4)+(14*20-(4-math.pi)*4))*6*2810e-9
        slots=2*4*10*6.5*2810e-9
        savings={'control':0.,'root_pockets':root,'distal_pockets':distal,'distal_slots':slots,'combined':root+distal+slots}
        counts={'control':0,'root_pockets':2,'distal_pockets':3,'distal_slots':2,'combined':7}
        for x in r['cases']:
            key=(x['case_id'],x['design_id']);v=x['variant'];old=parents[key];g=x['geometry'];rec=x['reconciliation']
            self.assertFalse(x['actual_qualified']);self.assertIsNone(x['actual_full_cost_JPY'])
            self.assertTrue(g['parent_outer_envelopes_unchanged']);self.assertIsNone(g['actual_structural_capacity'])
            self.assertAlmostEqual(g['removed_mass_kg'],savings[v],places=12)
            self.assertEqual(len(g['removed_rows']),counts[v])
            for name,I in (('shoulder_bridge',7.841809120e-6),('upper_bridge',4.329883475e-4),('fore_bridge',5.304588470e-6)):
                rr=[q for q in g['removed_rows'] if q['parent']==name]
                if rr:
                    origin=sum(q['I_com_kgm2']+q['mass_kg']*(q['x_m']**2+q['y_m']**2) for q in rr)
                    self.assertAlmostEqual(origin,I,places=12)
            self.assertAlmostEqual(rec['moving_link_allocation_kg'],old['total_allocated_mass_kg']-savings[v])
            self.assertAlmostEqual(x['target_gap_kg'],rec['moving_link_allocation_kg']-.55)
            self.assertEqual(x['target_met'],rec['moving_link_allocation_kg']<=.55)
            self.assertFalse(x['target_met'])
            before={(a['owner'],a['name']):a for a in old['mass_ledger']}
            after={(a['owner'],a['name']):a for a in x['mass_ledger']}
            self.assertEqual(len(after),len(x['mass_ledger']));self.assertEqual(set(before),set(after))
            for k,a in before.items():
                b=after[k];removed=[q for q in g['removed_rows'] if (q['owner'],q['parent'])==k]
                if not removed:self.assertEqual(a,b);continue
                self.assertEqual(a['box_mm'],b['box_mm'])
                M=a['mass_kg']-sum(q['mass_kg'] for q in removed)
                X=(a['mass_kg']*a['x_m']-sum(q['mass_kg']*q['x_m'] for q in removed))/M
                Y=(a['mass_kg']*a.get('y_m',0.)-sum(q['mass_kg']*q['y_m'] for q in removed))/M
                origin=lambda q:q['I_com_kgm2']+q['mass_kg']*(q['x_m']**2+q.get('y_m',0.)**2)
                J=origin(a)-sum(origin(q) for q in removed)-M*(X*X+Y*Y)
                for value,expected in zip((b['mass_kg'],b['x_m'],b['y_m'],b['I_com_kgm2']),(M,X,Y,J)):self.assertAlmostEqual(value,expected,places=12)
                for q in removed:
                    box=q['box_mm'];outer=a['box_mm']
                    for i in (0,2,4):self.assertTrue(outer[i]<=box[i]<box[i+1]<=outer[i+1])
            sections={s['parent']:s for s in g['sections']};self.assertEqual(len(sections),5)
            self.assertAlmostEqual(sections['shoulder_bridge']['area_ratio'],20/52 if v in ('root_pockets','combined') else 1.)
            self.assertAlmostEqual(sections['upper_bridge']['area_ratio'],20/44 if v in ('distal_pockets','combined') else 1.)
            width=before['fore','fore_bridge']['box_mm'][3]-before['fore','fore_bridge']['box_mm'][2]
            self.assertAlmostEqual(sections['fore_bridge']['area_ratio'],(width-20)/width if v in ('distal_pockets','combined') else 1.)
            for sign in (-1,1):
                s=sections['upper_post_'+str(sign)]
                self.assertAlmostEqual(s['area_ratio'],.5 if v in ('distal_slots','combined') else 1.)
                self.assertAlmostEqual(s['I_y_ratio'],.875 if v in ('distal_slots','combined') else 1.)
            self.assertEqual(len(x['cycles']),72);self.assertEqual(len(x['stops']),192);self.assertEqual(len(x['shoulder_demands']),5)
            self.assertEqual(x['normal_peak_all'],all(y['model_sampled_peak_guard_at_min_bus'] for y in x['cycles']))
            self.assertEqual(x['matched_normal_rms_all'],all(y['rated_torque_rms_reference_met'] for y in x['cycles'] if y['setting_kg']==y['payload_kg']))
            self.assertEqual(x['stop_model_all'],all(y['bounds']['sufficient_model_inequalities_met'] for y in x['stops']))
            if v=='control':
                baseline=ownby[key]
                self.assertEqual(x['cycles'],baseline['cycles']);self.assertEqual(x['stops'],baseline['stops'])
                self.assertEqual(x['shoulder_demands'],baseline['shoulder_demands'])
            self.assertEqual(x['largest_ten_allocations'],sorted(x['mass_ledger'],key=lambda y:-y['mass_kg'])[:10])
        for v in variants:
            group=[x for x in r['cases'] if x['variant']==v]
            self.assertEqual(sum(q['model_sampled_peak_guard_at_min_bus'] for x in group for q in x['cycles']),864)
            self.assertEqual(sum(q['rated_torque_rms_reference_met'] for x in group for q in x['cycles']),792)
            self.assertEqual(sum(q['rated_torque_rms_reference_met'] for x in group for q in x['cycles'] if q['setting_kg']==q['payload_kg']),288)
            self.assertEqual(sum(q['bounds']['sufficient_model_inequalities_met'] for x in group for q in x['stops']),2304)
        for bad in ('unknown',None):
            with self.assertRaises(ValueError):transform(next(iter(parents.values())),bad)

if __name__=='__main__':unittest.main()
