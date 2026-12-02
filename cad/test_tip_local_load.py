import math
import unittest
from envelope import ROOT,load_model
from transmission_evidence_ledger import read_json
from tip_local_load import moments,wrench,joint
from evidence_mass_tip import tip_stock

class TipLocalLoadTests(unittest.TestCase):
    def test_analytic_wrench(self):
        m=load_model(ROOT/'config/nominal.toml')
        props=moments([],3.,.15,'distal_face')
        self.assertAlmostEqual(props['mass_kg'],3.15)
        self.assertAlmostEqual(props['cut_first_moment_kgm'],3.15*.012)
        self.assertAlmostEqual(props['cut_angular_acceleration_coefficient_kgm2'],3.15*.2*.012)
        w=wrench(m,props,[0.,0.],[0.,0.])
        self.assertAlmostEqual(w['force_triangle_N'],3.15*9.81)
        self.assertAlmostEqual(w['cut_moment_triangle_Nm'],3.15*.012*9.81)
        for V,a in (([0.],[0.,0.]),([0.,0.],[0.,-1.]),([True,0.],[0.,0.]),([float('nan'),0.],[0.,0.])):
            with self.assertRaises(ValueError):wrench(m,props,V,a)
        with self.assertRaises(ValueError):moments([],3.,.15,'unknown')

    def test_report(self):
        r=read_json(ROOT/'results/cad_tip_local_load.json')
        parent=read_json(ROOT/'results/cad_evidence_mass_tip.json')
        self.assertEqual((r['case_count'],r['normal_condition_count'],r['stop_condition_count'],r['scope_evaluation_count']),(24,48,4608,9312))
        self.assertEqual(r['physical_gates'],'OPEN');self.assertFalse(r['hardware_motion_authorized'])
        self.assertEqual(r['actual_qualified_ids'],[])
        self.assertEqual((r['cut_x_mm'],r['couple_spacing_mm']),(188.,30.))
        parents={(x['case_id'],x['design_id'],x['scenario']):x for x in parent['cases'] if x['tip_geometry'] is not None}
        self.assertEqual(len(r['cases']),24)
        self.assertEqual({(x['case_id'],x['design_id'],x['scenario']) for x in r['cases']},set(parents))
        for x in r['cases']:
            old=parents[x['case_id'],x['design_id'],x['scenario']]
            self.assertFalse(x['actual_qualified'])
            t,L,b=(4.,20.,6.5) if x['scenario']=='G_tip_compact' else (6.,30.,5.5)
            self.assertEqual(x['tip_geometry'],old['tip_geometry'])
            rows,_=tip_stock(t,L,b,33.)
            # Independent plate and pad mass moments; whole-stock reference
            # independently reconstructed by #87 reviewer.
            plate=12*48*t*2810e-9;pad=2*6*18*(18-t)*2810e-9
            md=plate+pad;sd=plate*.194+pad*.191
            jd=plate*(.194**2+(12**2+48**2)/12e6)+pad*(.191**2+.015**2+(6**2+18**2)/12e6)
            mw,cw,jw=(.025742382227,.187401922786,.000911463757205) if L==20. else (.036582769885,.183070924778,.001239351211030)
            sw=mw*cw
            self.assertEqual(len(x['normal']),2);self.assertEqual(len(x['stops']),192)
            for normal,(p,T) in zip(x['normal'],((3.,.5),(5.,.65))):
                self.assertEqual((normal['payload_kg'],normal['duration_s']),(p,T))
                self.assertEqual(normal['speed_box_rad_s'],[1.875*math.pi/3/T]*2)
                self.assertEqual(normal['acceleration_box_rad_s2'],[10/math.sqrt(3)*math.pi/3/T**2]*2)
            for s,q in zip(x['stops'],old['stops']):
                for k in ('payload_kg','setting_kg','pose','ray'):self.assertEqual(s[k],q[k])
                self.assertEqual(s['speed_box_rad_s'],q['bounds']['absolute_speed_box_rad_s'])
                self.assertEqual(s['acceleration_box_rad_s2'],q['bounds']['absolute_acceleration_box_rad_s2'])
            for s in x['normal']+x['stops']:
                p=s['payload_kg']+.15;V=s['speed_box_rad_s'];a=s['acceleration_box_rad_s2']
                base=9.81+.24*math.hypot(a[0],V[0]**2)
                h=math.hypot(a[1],V[1]**2)
                self.assertEqual(len(s['scopes']),2)
                for i,(q,(M,S,J)) in enumerate(zip(s['scopes'],((md,sd,jd),(mw,sw,jw)))):
                    M+=p;S+=p*.2;J+=p*.2**2
                    props=q['properties'];w=q['wrench'];j=q['conditional_joint']
                    self.assertEqual(props['scope'],('distal_face','whole_stock_bookkeeping')[i])
                    self.assertEqual(len(props['material_names']),(5,11)[i])
                    self.assertEqual(set(props['material_names']),{v['name'] for v in rows if i or v['name'].startswith(('tip_bridge','tip_pad_'))})
                    for k,v in (('mass_kg',M),('first_moment_kgm',S),('origin_inertia_kgm2',J),('cut_first_moment_kgm',S-.188*M),('cut_angular_acceleration_coefficient_kgm2',J-.188*S),('lateral_first_moment_kgm',0.)):
                        self.assertAlmostEqual(props[k],v,places=10)
                    F=M*base+S*h;Q=abs(S-.188*M)*base+abs(J-.188*S)*a[1]
                    self.assertAlmostEqual(w['force_triangle_N'],F,places=7)
                    self.assertAlmostEqual(w['cut_moment_triangle_Nm'],Q,places=7)
                    N=F/2+Q/.03;T=F/2;A=math.pi*(7.8**2-b**2);I=math.pi*(7.8**4-b**4)/4
                    for k,v in (('conditional_plug_axial_force_N',N),('conditional_plug_transverse_force_N',T),('uniform_axial_bond_shear_MPa',N/(2*math.pi*7.8*L)),('plug_axial_normal_MPa',N/A),('uniform_transverse_plug_shear_MPa',T/A),('point_force_hollow_start_bending_MPa',T*(L-5)*7.8/I),('point_force_solid_root_bending_MPa',T*L*7.8/(math.pi*7.8**4/4)),('plug_solid_root_axial_normal_MPa',N/(math.pi*7.8**2))):
                        self.assertAlmostEqual(j[k],v,places=7)
                    self.assertIsNone(j['actual_capacity']);self.assertIsNone(w['actual_signed_wrench'])
            for i,scope in enumerate(('distal_face','whole_stock_bookkeeping')):
                rr=[s['scopes'][i] for s in x['normal']+x['stops']]
                e=x['extrema'][scope]
                fixed={
                    ('G_tip_compact','distal_face'):(91.262321773,1.060846442,80.992708938,.082630705,1.386809035,3.547003105),
                    ('G_tip_long','distal_face'):(91.297919663,1.061121114,81.019663617,.055105470,.843065051,4.067480101),
                    ('G_tip_compact','whole_stock_bookkeeping'):(91.448905570,1.059548978,81.042752058,.082681760,1.387665906,3.554254874),
                    ('G_tip_long','whole_stock_bookkeeping'):(91.635183991,1.056854214,81.046065807,.055123427,.843339784,4.082505810),
                }[x['scenario'],scope]
                for k,v in zip(('max_force_N','max_cut_moment_Nm','max_conditional_axial_force_N','max_uniform_bond_shear_MPa','max_axial_normal_MPa','max_point_force_hollow_bending_MPa'),fixed):
                    self.assertAlmostEqual(e[k],v,places=7)
                for key,group,k in (('max_force_N','wrench','force_triangle_N'),('max_cut_moment_Nm','wrench','cut_moment_triangle_Nm'),('max_conditional_axial_force_N','conditional_joint','conditional_plug_axial_force_N'),('max_uniform_bond_shear_MPa','conditional_joint','uniform_axial_bond_shear_MPa'),('max_axial_normal_MPa','conditional_joint','plug_axial_normal_MPa'),('max_point_force_hollow_bending_MPa','conditional_joint','point_force_hollow_start_bending_MPa')):
                    self.assertEqual(e[key],max(v[group][k] for v in rr))

if __name__=='__main__':unittest.main()
