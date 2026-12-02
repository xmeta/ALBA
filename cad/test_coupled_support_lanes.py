import math
import unittest
from itertools import product
from envelope import ROOT,load_model
from transmission_evidence_ledger import read_json

class CoupledSupportTests(unittest.TestCase):
    def test_report(self):
        r=read_json(ROOT/'results/cad_coupled_support_lanes.json')
        self.assertEqual((r['stock_count'],r['demand_count'],r['layout_count'],r['screen_count']),(72,2880,216,432))
        self.assertEqual(r['physical_gates'],'OPEN');self.assertEqual(r['actual_qualified_ids'],[])
        self.assertFalse(r['hardware_motion_authorized'])
        keys={(l,o,s,z,a,b) for l,o,(s,z),a,b in product((-140.,-125.),(24.,26.,32.),(('61808-2RS1',-90.),('61908-2RS1',-92.),('61908-2RS1',-94.)),(6.,7.),(15.,17.))}
        stocks={tuple(x['stock_key']):x for x in r['stocks']}
        self.assertEqual(len(r['stocks']),72);self.assertEqual(set(stocks),keys)
        root=read_json(ROOT/'results/cad_shoulder_root_lightweight.json')
        parents={(p['architecture'],p['case_id']):p for p in root['cases'] if p['variant']=='combined'}
        for k,c in stocks.items():
            l,o,sku,z,a,b=k;lo=l-o;span=12-lo
            self.assertFalse(c['actual_qualified'])
            self.assertEqual(len(c['demands']),40)
            self.assertEqual({(d['architecture'],d['case_id'],d['primary_reaction_reference_N']) for d in c['demands']},{(*p,P) for p in parents for P in (300.,600.,900.,1200.,1500.)})
            start=-96.5 if z==-90 else z-7
            shaft=math.pi*(8.5**2-a*a)*(28.5-lo)*7850e-9
            sleeve=math.pi*((400-b*b)*(4-start)+175*15)*2810e-9
            self.assertAlmostEqual(c['summary']['rotating_stock_kg'],shaft+sleeve)
            I1=math.pi*(8.5**4-a**4)*(28.5-lo)*7850e-15/2
            I2=math.pi*((20**4-b**4)*(4-start)+(20**4-15**4)*15)*2810e-15/2
            self.assertAlmostEqual(c['summary']['J1_polar_inertia_kgm2'],I1,places=12)
            self.assertAlmostEqual(c['summary']['J2_polar_inertia_kgm2'],I2,places=12)
            for d in c['demands']:
                p=parents[d['architecture'],d['case_id']]
                loads=p['normal_root_loads']+[x['root_load'] for x in p['stops']]
                F=max(x['planar_moving_mass_force_triangle_N'] for x in loads)
                P=d['primary_reaction_reference_N']
                T=(o*P+(25-lo)*F)/span
                R=(12-l)*P/span+13*F/span
                self.assertAlmostEqual(d['nested_transfer_triangle_N'],T)
                for x,y in zip(d['J1']['radial_reaction_triangle_N'],(R,T)):self.assertAlmostEqual(x,y)
                reactions=[sum(abs(other-q)*f/(-36.75-z) for q,f in ((-65.,P),(0.,800.),(12.,T))) for other in (-36.75,z)]
                for x,y in zip(d['J2_radial_reactions_N'],reactions):self.assertAlmostEqual(x,y)
                self.assertAlmostEqual(d['J2_reference_ratio'],(3650 if sku=='61808-2RS1' else 10000)/max(reactions))
                Q1=max(x['gross_first_absolute_generalized_torque_triangle_Nm'] for x in loads)
                Q2=max(x['gross_second_absolute_generalized_torque_triangle_Nm'] for x in loads)
                J1=math.pi*(8.5**4-a**4)/2
                Jlong=math.pi*(20**4-b**4)/2
                Jend=math.pi*(20**4-15**4)/2
                self.assertAlmostEqual(d['J1']['full_length_pure_torsion_rotation_rad'],1000*Q1*(28.5-lo)/(77000*J1))
                self.assertAlmostEqual(d['J2_full_torque_twist_rad'],1000*Q2*((4-start)/Jlong+15/Jend)/26000)
        self.assertEqual([sum(min(d['J1']['minimum_C0_radial_reference_ratio'],d['J2_reference_ratio'])>t for c in r['stocks'] for d in c['demands']) for t in (1,2,3)],[2880,1920,1152])
        self.assertEqual(r['debit_pass_counts'],[216,96,96,0])
        self.assertEqual(r['front_counts'],[168,96,96,0])
        self.assertEqual(len(r['layouts']),216)
        self.assertEqual({(tuple(x['stock_key']),x['fore_z_mm']) for x in r['layouts']},{(k,f) for k in keys for f in (31.,31.5,32.)})
        model=load_model(ROOT/'config/nominal.toml')
        for x in r['layouts']:
            c=stocks[tuple(x['stock_key'])];l,o,sku,z,a,b=x['stock_key']
            self.assertEqual(len(x['screens']),2)
            self.assertEqual({s['candidate_id'] for s in x['screens']},{'G-J1-530','G-J1-545'})
            for s in x['screens']:
                self.assertEqual((len(s['drive']),len(s['shaft']),len(c['attachment_boxes'])),(85,162,27))
                self.assertAlmostEqual(s['J1_local_gap_mm'],o-20.)
                self.assertAlmostEqual(s['J2_local_gap_mm'],-81.5-z-(3.5 if sku=='61808-2RS1' else 6))
                groups={'drive':[(v['pair'],v['lower_bound_mm']) for v in s['drive']],
                        'shaft':[(v['pair'],v['lower_mm']) for v in s['shaft'] if v['relation']=='SEPARATION_REQUIRED'],
                        'box':[(v['pair'],v['lower_mm']) for v in c['attachment_boxes'] if v['relation']=='SEPARATION_REQUIRED']}
                for g,items in groups.items():
                    low=min(v for _,v in items)
                    self.assertAlmostEqual(s['clearance_groups'][g]['lower_mm'],low)
                    self.assertEqual(s['clearance_groups'][g]['limiting_pairs'],[k for k,v in items if math.isclose(v,low,rel_tol=0,abs_tol=1e-9)])
                gap=min(v for items in groups.values() for _,v in items)
                self.assertAlmostEqual(s['minimum_external_gap_mm'],gap)
                self.assertEqual(s['represented_screen_met'],gap>=4. and not any(v['positive_volume_overlap'] for v in c['internal_pairs']) and s['geometry']['small_teeth_in_mesh']>=model.belts.minimum_teeth_in_mesh and s['geometry']['pitch_circle_gap_mm']>=1000*model.geometry.primary_pitch_circle_clearance_min)
            gap=min(s['minimum_external_gap_mm'] for s in x['screens'])
            self.assertEqual(x['represented_screen_met'],all(s['represented_screen_met'] for s in x['screens']))
            expected_gap=4. if o==24. else {31.:4.019456871920112,31.5:4.405227978802666,32.:4.414087480216972}[x['fore_z_mm']]
            self.assertAlmostEqual(gap,expected_gap,places=8)
            self.assertEqual(x['debit_pass'],[True,o>24. and x['fore_z_mm']>31.,o>24. and x['fore_z_mm']>31.,False])
            high=[d for d in c['demands'] if d['primary_reaction_reference_N']==1500.]
            mass=c['summary']['rotating_stock_kg']+c['summary']['bearing_kg']+c['summary']['local_seats_kg']
            expected_metrics=[mass,-min(d['J1']['minimum_C0_radial_reference_ratio'] for d in high),-min(d['J2_reference_ratio'] for d in high),
                max(d['J1_primary_deflection_mm'] for d in high),max(d['J1_terminal_deflection_mm'] for d in high),
                max(d['J1']['full_length_pure_torsion_rotation_rad'] for d in high),max(d['J2_full_torque_twist_rad'] for d in high),
                max(s['footprint']['xy_bounding_area_mm2'] for s in x['screens']),-gap,-min(s['J1_local_gap_mm'] for s in x['screens']),-min(s['J2_local_gap_mm'] for s in x['screens']),x['fore_z_mm']]
            self.assertEqual(x['metrics'],expected_metrics)
            self.assertEqual(x['debit_pass'],[x['represented_screen_met'] and gap-d>=4 for d in (0,.02,.1,.5)])
            self.assertFalse(x['actual_qualified'])
        for i in range(4):
            eligible=[x for x in r['layouts'] if x['debit_pass'][i]]
            self.assertEqual(r['debit_pass_counts'][i],len(eligible))
            for x in r['layouts']:
                expected=x['debit_pass'][i] and not any(all(a<=b for a,b in zip(y['metrics'],x['metrics'])) and any(a<b for a,b in zip(y['metrics'],x['metrics'])) for y in eligible)
                self.assertEqual(x['front_by_debit'][i],expected)
            self.assertEqual(r['front_counts'][i],sum(x['front_by_debit'][i] for x in r['layouts']))
        baseline=[x for x in r['layouts'] if x['stock_key'][:2]==[-125.,24.] and x['fore_z_mm']==31.]
        self.assertEqual(len(baseline),12)
        for x in baseline:self.assertEqual(x['debit_pass'],[True,False,False,False])

if __name__=='__main__':unittest.main()
