import math
import unittest
from lightweight_subset import pocket_properties,subtract
from itertools import product
from envelope import ROOT
from transmission_evidence_ledger import read_json

class LightTests(unittest.TestCase):
    def test_pocket(self):
        p=dict(local_xy_mm=[200,224,5,17],corner_radius_mm=2.,through_thickness_mm=6.)
        a=pocket_properties(p)
        self.assertAlmostEqual(a['mass_kg'],(288-16+4*math.pi)*6*2810e-9)
        self.assertEqual(a['x_m'],.212);self.assertEqual(a['y_m'],.011)
        self.assertAlmostEqual(a['I_com_kgm2'],2.8181206301e-7,places=16)
    def test_report(self):
        r=read_json(ROOT/'results/cad_lightweight_subset.json')
        e=read_json(ROOT/'results/cad_focus_equal_task.json')
        self.assertEqual((r['case_count'],r['normal_cycle_count'],r['stop_condition_count']),(64,4608,12288))
        self.assertEqual(r['actual_qualified_ids'],[])
        groups={}
        self.assertEqual(len({(x['parent_case_id'],x['variant']) for x in r['cases']}),64)
        for x in r['cases']:groups.setdefault(x['parent_case_id'],{})[x['variant']]=x
        eq={x['case_id']:x for x in e['cases']};audit={x['case_id']:x for x in read_json(ROOT/'results/cad_focus_mass_audit.json')['cases']}
        flags={'control':(False,False,False),'pockets':(True,False,False),'shaft':(False,True,False),'web':(False,False,True),'pockets_shaft':(True,True,False),'pockets_web':(True,False,True),'annuli':(False,True,True),'combined':(True,True,True)}
        self.assertEqual(set(groups),set(e['partial_model_front_ids']))
        for cid,g in groups.items():
            self.assertEqual(set(g),set(flags))
            c=g['control'];a=g['annuli'];b=g['pockets'];d=g['combined']
            self.assertAlmostEqual(c['total_allocated_mass_kg']-b['total_allocated_mass_kg'],.014258487025674288)
            self.assertAlmostEqual(d['geometry']['removed_mass_kg'],a['geometry']['removed_mass_kg']+b['geometry']['removed_mass_kg'])
            self.assertEqual(a['geometry']['shaft_bore_radius_mm'],7.);self.assertEqual(a['geometry']['web_thickness_mm'],1.5)
            self.assertLess(a['geometry']['shaft_bending_I_ratio'],1.);self.assertLessEqual(a['geometry']['cut_ratio'],1.+1e-10)
            old=audit[cid];is_small=c['bearing']=='61903-2RS1';ro,h,L=(8.5,18.,37.5) if is_small else (10.,19.,41.5)
            shaft_mass=math.pi*13*L*7850e-9;web_mass=math.pi*(31**2-h*h)*2810e-9
            for name,x in g.items():
                pocket,shaft,web=flags[name];z=x['geometry'];self.assertEqual(z['variant_flags'],dict(pockets=pocket,shaft=shaft,web=web))
                self.assertAlmostEqual(z['removed_mass_kg'],pocket*.014258487025674288+shaft*shaft_mass+web*web_mass)
                self.assertAlmostEqual(z['shaft_bending_I_ratio'],(ro**4-(7 if shaft else 6)**4)/(ro**4-6**4))
                self.assertAlmostEqual(z['cut_minimum_moment_mm3'],2*math.pi*h*h*(1.5 if web else 2.5))
                self.assertEqual(len(z['active_pocket_subtractions']),3 if pocket else 0)
                rows=z['revised_mass_ledger'];self.assertEqual(len(rows),len(old['mass_ledger']))
                self.assertEqual({(v['owner'],v['name']) for v in rows},{(v['owner'],v['name']) for v in old['mass_ledger']})
                for owner,key in [('upper','upper_mass_com_I'),('fore','fore_mass_com_I')]:
                    rr=[v for v in rows if v['owner']==owner];M,C,I=x[key]
                    self.assertAlmostEqual(sum(v['mass_kg'] for v in rr),M)
                    self.assertAlmostEqual(sum(v['mass_kg']*v['x_m'] for v in rr),M*C)
                    self.assertAlmostEqual(sum(v['I_com_kgm2']+v['mass_kg']*(v['x_m']**2+v.get('y_m',0)**2) for v in rr),I+M*C*C)
                self.assertEqual({(v['payload_kg'],v['setting_kg'],v['move'],v['drag_Nm']) for v in x['cycles']},set(product((3.,5.),(0.,3.,5.),('corotation','counterrotation','shoulder_only','forearm_only'),(0.,.25,1.))))
                rays={(a,b) for a,b in product((-1.,-.5,0.,.5,1.),repeat=2) if max(abs(a),abs(b))==1}
                self.assertEqual({(v['payload_kg'],v['setting_kg'],tuple(v['pose']),tuple(v['ray'])) for v in x['conditions']},set(product((3.,5.),(0.,3.,5.),((0.,0.),(30.,-30.)),rays)))
                self.assertTrue(x['normal_peak_all']);self.assertTrue(x['matched_normal_rms_all']);self.assertFalse(x['all_normal_rms']);self.assertTrue(x['stop_model_all'])
                self.assertEqual(sum(v['rated_torque_rms_reference_met'] for v in x['cycles']),66)
                self.assertTrue(all(v['bounds']['sufficient_model_inequalities_met'] for v in x['conditions']))
                for v in z['bridge_section_screens']:
                    self.assertEqual(v['active'],v['pockets']==pocket)
                    if v['pockets']:self.assertEqual(v['I_z_mm4'],23440 if v['part']=='upper_bridge' else 28000)
                for v in x['target_budget_sensitivity']:
                    self.assertAlmostEqual(v['allocated_mass_kg'],sum(y['mass_kg'] for y in v['member_rows']))
                    self.assertIsNone(v['actual_removable_mass_kg'])
                self.assertAlmostEqual(c['total_allocated_mass_kg']-x['total_allocated_mass_kg'],x['geometry']['removed_mass_kg'])
                self.assertEqual(len(x['cycles']),72);self.assertEqual(len(x['conditions']),192)
                self.assertFalse(x['actual_qualified']);self.assertIsNone(x['actual_cost_JPY'])
            for s in d['geometry']['bridge_section_screens']:
                if s['pockets']:self.assertEqual(s['area_mm2'],120.)

if __name__=='__main__':unittest.main()
