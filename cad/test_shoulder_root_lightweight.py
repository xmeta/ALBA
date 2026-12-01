import math
import unittest
from shoulder_root_lightweight import geometry,root_load
from envelope import ROOT,load_model
from dataclasses import replace
from itertools import product
from transmission_evidence_ledger import read_json

class RootLightTests(unittest.TestCase):
    def test_geometry(self):
        r,g=geometry('combined')
        self.assertAlmostEqual(g['tube_face_intersection_mm2'],42.072488,places=5)
        self.assertEqual(g['bridge_post_face_mm2'],72.)
        self.assertEqual(g['post_slot_section_area_mm2'],72.)
        self.assertAlmostEqual(g['removed_mass_kg'],(58*52*2+2*8*18*2+2*4*18*13)*2810e-9)
    def test_newton_euler(self):
        m=load_model(ROOT/'config/nominal.toml');u=m.arm;p=5.;mt=p+u.tool_mass
        # Independent signed COM acceleration and moment summation:
        # mass at each COM, plus centroidal angular inertia; tool+payload
        # are point mass at the fore end. No drive or balancing terms.
        def direct(q,w,a):
            e=[(math.cos(x),math.sin(x)) for x in q]
            v=[(-math.sin(x),math.cos(x)) for x in q]
            cross=lambda x,y:x[0]*y[1]-x[1]*y[0]
            bodies=((u.m1,u.I1,u.c1,0.,0),(u.m2,u.I2,u.L1,u.c2,1),(mt,0.,u.L1,u.L2,1))
            force=[0.,0.];moment=0.
            for mass,I,l1,l2,axis in bodies:
                pos=[l1*e[0][j]+l2*e[1][j] for j in (0,1)]
                acc=[l1*(a[0]*v[0][j]-w[0]**2*e[0][j])+l2*(a[1]*v[1][j]-w[1]**2*e[1][j]) for j in (0,1)]
                f=[mass*acc[0],mass*(acc[1]+9.81)]
                force=[x+y for x,y in zip(force,f)]
                moment+=cross(pos,f)+I*a[axis]
            return math.hypot(*force),moment
        r=root_load(m,p,[0.,0.],[0.,0.])
        _,moment=direct((0.,0.),(0.,0.),(0.,0.))
        self.assertAlmostEqual(r['gross_whole_assembly_moment_about_shoulder_triangle_Nm'],moment)
        self.assertGreater(moment,r['gross_first_absolute_generalized_torque_triangle_Nm'])
        # Horizontal same-direction acceleration, exact equality at rest.
        r=root_load(m,p,[0.,0.],[3.,3.])
        _,moment=direct((0.,0.),(0.,0.),(3.,3.))
        self.assertAlmostEqual(r['gross_whole_assembly_moment_about_shoulder_triangle_Nm'],moment)
        for q in product((0.,.5,-1.2,math.pi),repeat=2):
            for w,a in (((3.,3.),(4.,4.)),((3.,-3.),(4.,-4.)),((3.,-2.),(-4.,5.)),((0.,0.),(0.,0.))):
                b=root_load(m,p,list(map(abs,w)),list(map(abs,a)))
                F,Q=direct(q,w,a)
                self.assertLessEqual(F,b['planar_moving_mass_force_triangle_N']+1e-10)
                self.assertLessEqual(abs(Q),b['gross_whole_assembly_moment_about_shoulder_triangle_Nm']+1e-10)
        for V,a in (([-1.,0.],[0.,0.]),([float('nan'),0.],[0.,0.]),([True,0.],[0.,0.])):
            with self.assertRaises(ValueError):root_load(m,p,V,a)

    def test_report(self):
        r=read_json(ROOT/'results/cad_shoulder_root_lightweight.json')
        self.assertEqual((r['case_count'],r['normal_cycle_count'],r['stop_condition_count']),(32,2304,6144))
        groups={}
        self.assertEqual(len(r['cases']),32)
        self.assertEqual(len({(x['architecture'],x['case_id'],x['variant']) for x in r['cases']}),32)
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
                self.assertEqual(x['geometry']['post_slot_section_I_x_mm4'],(4 if slot else 8)*18**3/12)
                self.assertEqual({(v['payload_kg'],v['setting_kg'],v['move'],v['drag_Nm']) for v in x['cycles']},set(product((3.,5.),(0.,3.,5.),('corotation','counterrotation','shoulder_only','forearm_only'),(0.,.25,1.))))
                rays={(a,b) for a,b in product((-1.,-.5,0.,.5,1.),repeat=2) if max(abs(a),abs(b))==1}
                self.assertEqual({(v['payload_kg'],v['setting_kg'],tuple(v['pose']),tuple(v['ray'])) for v in x['stops']},set(product((3.,5.),(0.,3.,5.),((0.,0.),(30.,-30.)),rays)))
                M,c,I=x['upper_mass_com_I'];m2,c2,I2=x['fore_mass_com_I']
                loads=[(z['payload_kg'],z['bounds']['absolute_speed_box_rad_s'],z['bounds']['absolute_acceleration_box_rad_s2'],z['root_load']) for z in x['stops']]
                self.assertEqual({z['payload_kg'] for z in x['normal_root_loads']},{3.,5.})
                for z in x['normal_root_loads']:
                    p=z['payload_kg'];T=.5 if p==3 else .65
                    loads.append((p,[1.875*math.pi/3/T]*2,[10/math.sqrt(3)*math.pi/3/T**2]*2,z))
                for p,V,a,b in loads:
                    mt=p+.15
                    S=M*c+(m2+mt)*.24;D=m2*c2+mt*.2
                    F=(M+m2+mt)*9.81+S*math.hypot(a[0],V[0]**2)+D*math.hypot(a[1],V[1]**2)
                    Q=(I+M*c*c+(m2+mt)*.24**2)*a[0]+.24*D*math.hypot(a[1],V[1]**2)+9.81*S
                    Q2=(I2+m2*c2*c2+mt*.2**2)*a[1]+.24*D*math.hypot(a[0],V[0]**2)+9.81*D
                    self.assertAlmostEqual(b['planar_moving_mass_force_triangle_N'],F)
                    self.assertAlmostEqual(b['gross_first_absolute_generalized_torque_triangle_Nm'],Q)
                    self.assertAlmostEqual(b['gross_second_absolute_generalized_torque_triangle_Nm'],Q2)
                    self.assertAlmostEqual(b['gross_whole_assembly_moment_about_shoulder_triangle_Nm'],Q+Q2)
                    h=b['hypothetical_full_assembly_transfer'];N=F/2+(Q+Q2+.051*F)*1000/34
                    self.assertAlmostEqual(h['cut_moment_triangle_Nm'],Q+Q2+.051*F)
                    self.assertAlmostEqual(h['conditional_plug_axial_force_N'],N)
                    self.assertAlmostEqual(h['conditional_mean_bond_shear_MPa'],N/(2*math.pi*8.8*40))
                    self.assertAlmostEqual(h['conditional_plug_axial_normal_MPa'],N/(math.pi*(8.8**2-6**2)))
                    self.assertIsNone(b['actual_complete_shoulder_load']);self.assertIsNone(b['actual_root_wrench'])

if __name__=='__main__':unittest.main()
