import math
import unittest
from shoulder_root_lightweight import geometry
from envelope import ROOT
from transmission_evidence_ledger import read_json

class RootLightTests(unittest.TestCase):
    def test_geometry(self):
        r,g=geometry('combined')
        self.assertAlmostEqual(g['tube_face_intersection_mm2'],42.072488,places=5)
        self.assertEqual(g['bridge_post_face_mm2'],72.)
        self.assertEqual(g['post_slot_section_area_mm2'],72.)
        self.assertAlmostEqual(g['removed_mass_kg'],(58*52*2+2*8*18*2+2*4*18*13)*2810e-9)
    def test_report(self):
        r=read_json(ROOT/'results/cad_shoulder_root_lightweight.json')
        self.assertEqual((r['case_count'],r['normal_cycle_count'],r['stop_condition_count']),(32,2304,6144))
        groups={}
        for x in r['cases']:groups.setdefault((x['architecture'],x['case_id']),{})[x['variant']]=x
        self.assertEqual(len(groups),8);self.assertEqual(r['actual_qualified_ids'],[])
        for g in groups.values():
            self.assertEqual(set(g),{'control','thin_bridge','slot_posts','combined'})
            for name,x in g.items():
                thin=name in ('thin_bridge','combined');slot=name in ('slot_posts','combined')
                saving=(thin*(58*52*2+2*8*18*2)+slot*2*4*18*13)*2810e-9
                self.assertAlmostEqual(x['attachment_mass_kg'],g['control']['attachment_mass_kg']-saving)
                self.assertAlmostEqual(x['total_allocated_mass_kg'],g['control']['total_allocated_mass_kg']-saving)
                self.assertEqual(len(x['cycles']),72);self.assertEqual(len(x['stops']),192)
                self.assertFalse(x['actual_qualified']);self.assertIsNone(x['actual_full_cost_JPY'])
                self.assertEqual(x['geometry']['bridge_post_face_mm2'],18*(4 if thin else 6))
                self.assertTrue(all(not p['unresolved_after_1mm_debit'] for p in x['proxy_screens']))
                M,c,I=x['upper_mass_com_I'];m2,c2,_=x['fore_mass_com_I']
                for z in x['stops']:
                    V=z['bounds']['absolute_speed_box_rad_s'];a=z['bounds']['absolute_acceleration_box_rad_s2'];mt=z['payload_kg']+.15
                    S=M*c+(m2+mt)*.24;D=m2*c2+mt*.2
                    F=(M+m2+mt)*9.81+S*math.hypot(a[0],V[0]**2)+D*math.hypot(a[1],V[1]**2)
                    Q=(I+M*c*c+(m2+mt)*.24**2)*a[0]+.24*D*math.hypot(a[1],V[1]**2)+9.81*S
                    b=z['root_load'];self.assertAlmostEqual(b['planar_moving_mass_force_triangle_N'],F);self.assertAlmostEqual(b['gross_shoulder_torque_triangle_Nm'],Q)
                    self.assertAlmostEqual(b['conditional_mean_bond_shear_MPa'],(F/2+(Q+.051*F)*1000/34)/(2*math.pi*8.8*40))
                    self.assertIsNone(b['actual_complete_shoulder_load'])

if __name__=='__main__':unittest.main()
