import math
import unittest
from envelope import ROOT
from transmission_evidence_ledger import read_json

class HandoffIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h=read_json(ROOT/'results/cad_domestic_stock_handoff.json')
        cls.r=read_json(ROOT/'results/cad_low_overhang_interfaces.json')
        cls.ax=read_json(ROOT/'results/cad_domestic_axial_trade.json')
        cls.distal=read_json(ROOT/'results/cad_elbow_distal_loads.json')

    def test_full_handoff_oracles(self):
        self.assertEqual(len(self.h['cases']),324)
        self.assertEqual(len({x['case_id'] for x in self.h['cases']}),324)
        d={x['parent_case_id']:x for x in self.distal['cases']}
        count=0
        for x in self.h['cases']:
            k=x['design_key'];z=k['fore_z_mm'];ext=x['adapter_extension'];dm=ext['added_annular_stock_kg']
            old=d[k['parent_case_id']];mass,c,I=old['fore_mass_com_I'];M,X,J=x['fore_mass_com_I']
            self.assertAlmostEqual(M,mass+dm);self.assertAlmostEqual(M*X,mass*c)
            self.assertAlmostEqual(J+M*X*X,I+mass*c*c+ext['added_polar_inertia_about_elbow_kgm2'])
            self.assertEqual(x['stock_fit']['existing_stock_enclosed'],k['width_mm']!=33)
            self.assertEqual('EXISTING_ELBOW_STOCK_NOT_ENCLOSED' in x['preliminary_exclusion_reasons'],k['width_mm']==33)
            for b in x['benchmarks']:
                p,T=b['payload_kg'],b['T_s'];mt=p+.15
                v=1.875*math.pi/3/T;a=10/math.sqrt(3)*math.pi/3/T**2
                F=(M+mt)*9.81+((M+mt)*.24+M*X+mt*.2)*math.hypot(a,v*v)
                torque=(J+M*X*X+mt*.2**2)*a+.24*(M*X+mt*.2)*math.hypot(a,v*v)+9.81*(M*X+mt*.2)
                self.assertAlmostEqual(b['ideal_distal_force_box_bound_N'],F)
                self.assertAlmostEqual(b['ideal_distal_torque_box_bound_Nm'],torque)
                s,root,ro=(10,22,8.5) if x['bearing']=='61903-2RS1' else (12,24,10)
                for l in b['loads']:
                    R=l['independent_belt_reaction_hypothesis_N'];load=l['conditional_loads']
                    self.assertAlmostEqual(load['left_radial_triangle_bound_N'],R/2+(z-s)*F/(2*s))
                    self.assertAlmostEqual(load['right_radial_triangle_bound_N'],R/2+(z+s)*F/(2*s))
                    moment=(root*R+(z+root)*F)/1000
                    self.assertAlmostEqual(load['root_bending_triangle_bound_Nm'],moment)
                    self.assertAlmostEqual(load['unnotched_root_bending_triangle_bound_MPa'],moment*1000/(math.pi*(ro**4-6**4)/(4*ro)))
                    count+=1
        self.assertEqual(count,1296)
        self.assertEqual(self.h['existing_elbow_stock_enclosed_count'],216)

    def test_low_overhang_handoff(self):
        self.assertEqual(len(self.r['cases']),12)
        ids={x['case_id'] for x in self.h['cases']}
        for x in self.r['cases']:
            self.assertIn(x['case_id'],ids)
            self.assertEqual(x['design_key']['fore_z_mm'],31)
            a=x['dimensioned_stock']['extended_adapter'];b=x['dimensioned_stock']['shifted_bridge']['box_mm']
            self.assertEqual(a['z1'],b[4]);self.assertEqual(b[4:],[31,37])
            self.assertEqual(len(x['fore_tube_join_hypotheses']),2)
            self.assertTrue(all(y['bridge_tube_axial_overlap_mm']>0 for y in x['fore_tube_join_hypotheses']))
            rows=x['checks'];self.assertTrue(all(y['lower_bound_mm']>=0 for y in rows))
            self.assertTrue(any(y['relation']=='adapter_bridge_face_open' and y['lower_bound_mm']==0 for y in rows))
            self.assertFalse(x['actual_qualified'])
            self.assertIsNone(x['actual_shoulder_stack'])
        self.assertEqual(self.r['actual_qualified_ids'],[])

if __name__=='__main__':unittest.main()
