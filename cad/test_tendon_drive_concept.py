import math
import unittest
from itertools import product
from envelope import ROOT,load_model
from transmission_evidence_ledger import read_json
from tendon_drive_concept import cable_geometry,screen

class TendonConceptTests(unittest.TestCase):
    def test_dimensions(self):
        m=load_model(ROOT/'config/nominal.toml')
        for d,w in product((2.,3.,4.,5.),(2.,3.)):
            rows,g=cable_geometry(m,d,w,20.5)
            R=110/math.pi
            A=.55*math.pi*d*d/4
            L=.24+2*R/1000*165*math.pi/180
            self.assertAlmostEqual(g['single_cable_nominal_length_m'],L,places=12)
            self.assertAlmostEqual(g['cable_mass_kg'],2*L*A*7850e-6,places=12)
            self.assertEqual(g['wrap_range_deg'],[15.,315.])
            self.assertAlmostEqual(g['winding_travel_each_direction_mm'],R*150*math.pi/180)
            self.assertAlmostEqual(g['reference_torsional_stiffness_straight_span_Nm_rad'],2*60e9*A*1e-6*(R/1000)**2/.24)
            self.assertAlmostEqual(g['reference_torsional_stiffness_full_length_Nm_rad'],2*60e9*A*1e-6*(R/1000)**2/L)
            floor=R-d/2;ri=floor-w
            volume=math.pi*((floor**2-ri**2)*28.5+(ri**2-20.5**2)*2.5+4*((R+d/2+1)**2-floor**2)*1.5)
            self.assertAlmostEqual(g['drum_stock_mass_kg'],volume*2810e-9,places=12)
            self.assertEqual(len(rows),8)
            self.assertEqual(len(g['drum_annuli']),6)
            self.assertEqual(len({q['name'] for q in rows}),8)
            for a,b in __import__('itertools').combinations(g['drum_annuli'],2):
                self.assertFalse(min(a['ro'],b['ro'])>max(a['ri'],b['ri']) and min(a['z1'],b['z1'])>max(a['z0'],b['z0']))
            self.assertIsNone(g['actual_base_inertia_kgm2'])
            self.assertFalse(g['actual_qualified'])
            q=screen(g,18.,100.)
            self.assertAlmostEqual(q['high_span_tension_N'],18/(R/1000)+25)
            self.assertAlmostEqual(q['low_span_tension_N'],25.)
        for d,w in ((True,2.),(2.5,2.),(5.,4.),(float('nan'),2.)):
            with self.assertRaises(ValueError):cable_geometry(m,d,w,20.5)

    def test_report(self):
        r=read_json(ROOT/'results/cad_tendon_drive_concept.json')
        p=read_json(ROOT/'results/cad_evidence_mass_tip.json')
        budgets=read_json(ROOT/'results/cad_topology_mass_budget.json')
        self.assertEqual((r['case_count'],r['motion_condition_count']),(96,18624))
        self.assertEqual(r['physical_gates'],'OPEN')
        self.assertFalse(r['hardware_motion_authorized']);self.assertEqual(r['actual_qualified_ids'],[])
        parents={(x['case_id'],x['design_id']):x for x in p['cases'] if x['scenario']=='G_tip_compact'}
        bs={(x['case_id'],x['design_id']):x for x in budgets['cases'] if x['scenario']=='G_tip_compact'}
        self.assertEqual(len(r['cases']),96)
        self.assertEqual({(x['case_id'],x['design_id'],x['diameter_mm'],x['shell_wall_mm']) for x in r['cases']},{(*k,d,w) for k in parents for d,w in product((2.,3.,4.,5.),(2.,3.))})
        removed={('upper','remote belt incl. wrap translation'),('fore','rim'),('fore','web'),('fore','flange_negative'),('fore','flange_positive')}
        for x in r['cases']:
            key=(x['case_id'],x['design_id']);old=parents[key]
            before={(q['owner'],q['name']):q for q in old['mass_ledger']}
            after={(q['owner'],q['name']):q for q in x['updated_mass_ledger']}
            self.assertEqual(len(after),len(x['updated_mass_ledger']))
            self.assertEqual(set(map(tuple,x['removed_row_ids'])),removed)
            for k in before.keys()-removed:self.assertEqual(before[k],after[k])
            self.assertTrue(all(k not in after for k in removed))
            added=[q for k,q in after.items() if k not in before]
            self.assertEqual(len(added),8)
            self.assertEqual({q['name'] for q in added},{'cable_drum_shell','cable_drum_web','cable_output_anchor_allocation','opposed_cable_pair','cable_guide_-1_lower','cable_guide_-1_upper','cable_guide_1_lower','cable_guide_1_upper'})
            self.assertAlmostEqual(x['removed_allocation_kg'],sum(before[k]['mass_kg'] for k in removed))
            self.assertAlmostEqual(x['replacement_allocation_kg'],sum(q['mass_kg'] for q in added))
            self.assertAlmostEqual(x['updated_mass_kg'],sum(q['mass_kg'] for q in after.values()))
            self.assertAlmostEqual(x['updated_mass_kg'],x['old_mass_kg']-x['removed_allocation_kg']+x['replacement_allocation_kg'])
            self.assertAlmostEqual(x['target_gap_kg'],x['updated_mass_kg']-.55)
            self.assertAlmostEqual(x['target_gap_with_50g_reserve_kg'],x['updated_mass_kg']-.50)
            self.assertGreater(x['target_gap_kg'],0.)
            b=next(v for v in bs[key]['scope_budgets'] if v['scope']=='remote_transmission_only' and v['unallocated_mass_reserve_kg']==.05)
            self.assertEqual(x['remote_scope_parent_budget_signed_kg'],b['residual_budget_signed_kg'])
            self.assertLess(b['residual_budget_signed_kg'],0.)
            for owner,k in (('upper','upper_mass_com_I'),('fore','fore_mass_com_I')):
                rr=[q for q in after.values() if q['owner']==owner]
                M=sum(q['mass_kg'] for q in rr);C=sum(q['mass_kg']*q['x_m'] for q in rr)/M
                J=sum(q['I_com_kgm2']+q['mass_kg']*(q['x_m']**2+q.get('y_m',0.)**2) for q in rr)-M*C*C
                for a,b in zip(x[k],(M,C,J)):self.assertAlmostEqual(a,b,places=12)
            # Independent worst-case reference over the same motion boxes.
            boxes=[]
            for p,T in ((3.,.5),(5.,.65)):
                v=1.875*math.pi/3/T;a=10/math.sqrt(3)*math.pi/3/T**2
                boxes.append((p,[v,v],[a,a]))
            boxes.extend((s['payload_kg'],s['bounds']['absolute_speed_box_rad_s'],s['bounds']['absolute_acceleration_box_rad_s2']) for s in old['stops'])
            Q=[];F=[]
            M,C,I=x['fore_mass_com_I'];e=old['reconciliation']['modeled_extra_inertia_kgm2'][1]
            for p,V,a in boxes:
                mt=p+.15;S=M*C+mt*.2;J=I+M*C*C+mt*.04
                h1=math.hypot(a[0],V[0]**2);h2=math.hypot(a[1],V[1]**2)
                Q.append((J+e)*a[1]+.24*S*h1+9.81*S+1)
                F.append((M+mt)*(9.81+.24*h1)+S*h2)
            q=x['conditional_load'];g=x['geometry'];R=110/math.pi/1000
            self.assertEqual(x['motion_condition_count'],194)
            self.assertAlmostEqual(q['torque_triangle_Nm'],max(Q),places=10)
            self.assertAlmostEqual(q['distal_force_triangle_N'],max(F),places=10)
            self.assertAlmostEqual(q['high_span_tension_N'],max(Q)/R+25)
            self.assertAlmostEqual(q['high_span_metal_stress_MPa'],(max(Q)/R+25)/g['effective_metal_area_mm2'])
            self.assertEqual(q['reference_stress_met'],q['high_span_metal_stress_MPa']<=400.)
            self.assertEqual(q['straight_span_reference_met'],g['reference_torsional_stiffness_straight_span_Nm_rad']>=5000.)
            self.assertFalse(q['full_length_reference_met'])
            self.assertIsNone(q['actual_capacity']);self.assertFalse(q['actual_drive_qualified'])
            self.assertIsNone(x['actual_complete_BOM']);self.assertFalse(x['actual_qualified'])

if __name__=='__main__':unittest.main()
