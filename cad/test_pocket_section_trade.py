import math
import unittest
from itertools import product
from envelope import ROOT
from transmission_evidence_ledger import read_json
from pocket_section_trade import transform

class PocketTradeTests(unittest.TestCase):
    def test_report(self):
        r=read_json(ROOT/'results/cad_pocket_section_trade.json')
        p=read_json(ROOT/'results/cad_integrated_link_allocations.json')
        prior=read_json(ROOT/'results/cad_distal_stock_lightening.json')
        self.assertEqual((r['parent_count'],r['geometry_count'],r['task_case_count']),(12,1440,60))
        self.assertEqual(r['physical_gates'],'OPEN');self.assertFalse(r['hardware_motion_authorized'])
        self.assertEqual(r['actual_qualified_ids'],[])
        parents={(x['case_id'],x['design_id']):x for x in p['cases'] if x['architecture']=='cross' and x['design_id']!='control'}
        self.assertEqual(len(r['cases']),12)
        self.assertEqual({(x['case_id'],x['design_id']) for x in r['cases']},set(parents))
        widths=list(product((0.,4.,8.,12.,16.),(0.,4.,8.,12.),(0.,4.,8.,12.,16.,20.)))
        floors=(.6,.7,.8,.9)
        expected_picks=[(0.,0.,0.),(8.,8.,16.),(4.,4.,12.),(4.,4.,8.),(0.,0.,4.)]
        old={(x['case_id'],x['design_id'],x['variant']):x for x in prior['cases']}
        corner=(4-math.pi)*4
        def removal(w,L,T,n):
            return n*(L*w-corner)*T*2810e-9 if w else 0.
        for x in r['cases']:
            key=(x['case_id'],x['design_id']);parent=parents[key]
            self.assertFalse(x['actual_qualified'])
            fw=next(v['box_mm'][3]-v['box_mm'][2] for v in parent['mass_ledger'] if v['name']=='fore_bridge')
            self.assertIn(fw,(41.,46.))
            opts={tuple(v['geometry']['widths_mm']):v for v in x['options']}
            self.assertEqual(len(x['options']),120);self.assertEqual(set(opts),set(widths))
            for w,v in opts.items():
                g=v['geometry'];a,b,c=w
                ratios=[1-2*a/52,1-2*b/44,1-c/fw,
                    1-2*(a**3/12+a*12**2)/(52**3/12),
                    1-2*(b**3/12+b*11**2)/(44**3/12),1-(c/fw)**3]
                ratio=min(ratios)
                mass=removal(a,26,4,2)+removal(b,24,6,2)+removal(c,14,6,1)
                self.assertAlmostEqual(g['removed_mass_kg'],mass,places=12)
                self.assertAlmostEqual(g['minimum_section_ratio'],ratio,places=12)
                self.assertEqual(g['passes_floor'],[ratio>=f for f in floors])
                self.assertAlmostEqual(v['reconciliation']['moving_link_allocation_kg'],parent['total_allocated_mass_kg']-mass)
                self.assertIsNone(g['actual_capacity'])
                self.assertEqual(len(g['removed_rows']),2*bool(a)+2*bool(b)+bool(c))
                sections={z['parent']:z for z in g['sections']}
                self.assertEqual(set(sections),{'shoulder_bridge','upper_bridge','fore_bridge'})
                for i,(name,W,T) in enumerate((('shoulder_bridge',52,4),('upper_bridge',44,6),('fore_bridge',fw,6))):
                    z=sections[name]
                    self.assertAlmostEqual(z['area_mm2'],W*T*ratios[i])
                    self.assertAlmostEqual(z['I_y_mm4'],W*T**3/12*ratios[i])
                    self.assertAlmostEqual(z['I_z_mm4'],T*W**3/12*ratios[i+3])
            self.assertEqual([sum(v['geometry']['passes_floor'][i] for v in opts.values()) for i in range(4)],[45,16,12,2])
            self.assertEqual([tuple(v['geometry']['widths_mm']) for v in x['selected']],expected_picks)
            self.assertEqual([v['label'] for v in x['selected']],['control','floor_0.6','floor_0.7','floor_0.8','floor_0.9'])
            for i,v in enumerate(x['selected']):
                g=v['geometry'];w=tuple(g['widths_mm'])
                self.assertEqual(g,opts[w]['geometry']);self.assertEqual(v['reconciliation'],opts[w]['reconciliation'])
                if i:
                    self.assertTrue(g['passes_floor'][i-1])
                    self.assertAlmostEqual(g['removed_mass_kg'],max(z['geometry']['removed_mass_kg'] for z in opts.values() if z['geometry']['passes_floor'][i-1]),places=12)
                self.assertEqual(len(v['cycles']),72);self.assertEqual(len(v['stops']),192);self.assertEqual(len(v['shoulder_demands']),5)
                self.assertEqual(v['normal_peak_all'],all(q['model_sampled_peak_guard_at_min_bus'] for q in v['cycles']))
                self.assertEqual(v['matched_normal_rms_all'],all(q['rated_torque_rms_reference_met'] for q in v['cycles'] if q['setting_kg']==q['payload_kg']))
                self.assertEqual(v['stop_model_all'],all(q['bounds']['sufficient_model_inequalities_met'] for q in v['stops']))
                self.assertFalse(v['actual_qualified'])
                self.assertAlmostEqual(v['target_gap_kg'],v['reconciliation']['moving_link_allocation_kg']-.55)
                self.assertGreater(v['target_gap_kg'],0.)
                if not i:
                    baseline=old[*key,'control']
                    for field in ('cycles','stops','normal_root_loads','shoulder_demands'):self.assertEqual(v[field],baseline[field])
        for i,ref in enumerate(((0.,0.,0.),(3.811546976e-6,2.868722546e-4,4.186165898e-6),(1.860951408e-6,1.408070294e-4,3.097493318e-6),(1.860951408e-6,1.408070294e-4,2.031017450e-6),(0.,0.,9.791850136e-7))):
            group=[x['selected'][i] for x in r['cases']]
            for v in group:
                for name,I in zip(('shoulder_bridge','upper_bridge','fore_bridge'),ref):
                    rr=[q for q in v['geometry']['removed_rows'] if q['parent']==name]
                    self.assertAlmostEqual(sum(q['I_com_kgm2']+q['mass_kg']*(q['x_m']**2+q['y_m']**2) for q in rr),I,places=12)
            self.assertEqual(sum(q['model_sampled_peak_guard_at_min_bus'] for x in group for q in x['cycles']),864)
            self.assertEqual(sum(q['rated_torque_rms_reference_met'] for x in group for q in x['cycles']),792)
            self.assertEqual(sum(q['rated_torque_rms_reference_met'] for x in group for q in x['cycles'] if q['setting_kg']==q['payload_kg']),288)
            self.assertEqual(sum(q['bounds']['sufficient_model_inequalities_met'] for x in group for q in x['stops']),2304)
        sample=next(iter(parents.values()))
        for bad in ((True,0,0),(2,0,0),(0,16,0),(0,0,24),(0,0)):
            with self.assertRaises(ValueError):transform(sample,bad)

if __name__=='__main__':unittest.main()
