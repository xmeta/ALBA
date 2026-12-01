import math
import copy
import unittest
from itertools import product,combinations
# Import the subject first so dependencies cannot mask missing path setup.
from cross_roller_handoff import belt_references,tension_trade,validate_initial_tension_reference
from envelope import ROOT,load_model
from transmission_evidence_ledger import read_json

class CrossRollerTests(unittest.TestCase):
    def test_belt_reference(self):
        m=load_model(ROOT/'config/nominal.toml')
        r=belt_references(m,read_json(ROOT/'bom/belt_mass_reference.json'),read_json(ROOT/'config/domestic_belt_candidates.json'))
        self.assertEqual(len(r),3)
        ref=read_json(ROOT/'bom/belt_mass_reference.json');validate_initial_tension_reference(ref)
        for key,val in [('actual_installation_tension_N',300),('G_speed_correction',[]),('width_mm',True),('scope','running tension')]:
            bad=copy.deepcopy(ref);bad['initial_tension_reference'][key]=val
            with self.assertRaises(ValueError):validate_initial_tension_reference(bad)
        for x in r:self.assertAlmostEqual(x['nominal_size_reference_mass_kg'],{'S5M':.0595,'G':.06125,'EX':.05075}[x['family']])
    def test_open_interval(self):
        m=load_model(ROOT/'config/nominal.toml')
        cat=dict(d=20.,dp=29.,C0_N=3100.)
        data=[dict(bounds=dict(combined_remote_bound_Nm=20.,combined_force_bound_N=200.))]
        r=tension_trade(m,data,cat,0.,-19.5)
        self.assertEqual(len(r['rows']),48)
        for x in r['rows']:
            lo=20/(.220/math.pi)+x['strict_span_reserve_N'];hi=975.
            ratio=x['strict_ratio_reference']
            if ratio is not None:hi=min(hi,(3100/ratio-200*(1+62/29)-.44*x['assumed_axial_N'])/2)
            self.assertAlmostEqual(x['open_lower_N'],lo);self.assertAlmostEqual(x['open_upper_N'],hi)
            self.assertEqual(x['nonempty'],lo<hi)
            if lo<hi:
                P=x['illustrative_midpoint_N'];self.assertTrue(lo<P<hi)
                if ratio is not None:self.assertGreater(x['midpoint_worst_support']['reference_C0_over_screen'],ratio)
            else:self.assertIsNone(x['midpoint_worst_support'])

    def test_boundary_and_invalid(self):
        m=load_model(ROOT/'config/nominal.toml');cat=dict(d=20.,dp=29.,C0_N=40.)
        # Q=F=0, slack=10, k=2 -> upper=10, exact empty interval.
        rows=tension_trade(m,[dict(bounds=dict(combined_remote_bound_Nm=0.,combined_force_bound_N=0.))],cat,0.,-19.5)['rows']
        x=next(x for x in rows if x['strict_span_reserve_N']==10 and x['assumed_axial_N']==0 and x['strict_ratio_reference']==2)
        self.assertEqual(x['open_lower_N'],x['open_upper_N']);self.assertFalse(x['nonempty']);self.assertIsNone(x['feasible_lower_boundary_reference'])
        for value in (-1.,float('nan'),float('inf'),True):
            with self.assertRaises(ValueError):tension_trade(m,[dict(bounds=dict(combined_remote_bound_Nm=value,combined_force_bound_N=0.))],cat,0.,-19.5)

    def test_report(self):
        r=read_json(ROOT/'results/cad_cross_roller_handoff.json')
        self.assertEqual(len(r['cases']),12);self.assertEqual(len(r['paired_controls']),8)
        ids={x['design_key']['candidate_id'] for x in r['cases']}
        self.assertEqual(len(ids),2)
        self.assertEqual({(x['design_key']['bearing'],x['design_key']['ring_z_mm'],x['design_key']['candidate_id']) for x in r['cases']},set(product(('RE 2008','RE 2508','RE 3010'),(0,5),ids)))
        self.assertEqual(r['initial_tension_reference']['ranges_N'],{'S5M':[164,220],'G':[247,330],'EX':[247,330]})
        light=read_json(ROOT/'results/cad_lightweight_subset.json')
        self.assertEqual({x['case_id'] for x in r['paired_controls']},{x['parent_case_id'] for x in light['cases'] if x['variant']=='control'})
        self.assertEqual(len({c['case_id'] for c in r['cases']}),12)
        totals={k:0 for k in (None,2.,3.,5.)}
        expected={('RE 2008',0):(722.308139,5828.963369,1557.274480),('RE 2008',5):(724.348407,5828.963369,1957.078940),('RE 2508',0):(752.050371,7439.029604,1527.655033),('RE 2508',5):(755.388509,7439.029604,1868.578755),('RE 3010',0):(871.582095,7547.676350,1491.630766),('RE 3010',5):(875.224968,7547.676350,1757.824416)}
        for c in r['cases']:
            key=c['design_key'];mass,K,force=expected[key['bearing'],key['ring_z_mm']]
            self.assertAlmostEqual(c['total_allocated_mass_kg']*1000,mass,places=5)
            self.assertAlmostEqual(c['geometry']['minimum_cut_K_mm3'],K,places=5)
            self.assertAlmostEqual(c['max_equivalent_radial_screen_N'],force,places=5)
            self.assertEqual({(x['payload_kg'],x['setting_kg'],x['move'],x['drag_Nm']) for x in c['cycles']},set(product((3.,5.),(0.,3.,5.),('corotation','counterrotation','shoulder_only','forearm_only'),(0.,.25,1.))))
            rays={(a,b) for a,b in product((-1.,-.5,0.,.5,1.),repeat=2) if max(abs(a),abs(b))==1}
            self.assertEqual({(x['payload_kg'],x['setting_kg'],tuple(x['pose']),tuple(x['ray'])) for x in c['conditions']},set(product((3.,5.),(0.,3.,5.),((0.,0.),(30.,-30.)),rays)))
            self.assertTrue(c['normal_peak_all']);self.assertTrue(c['matched_normal_rms_all']);self.assertFalse(c['all_normal_rms']);self.assertTrue(c['stop_model_all'])
            self.assertEqual(sum(x['rated_torque_rms_reference_met'] for x in c['cycles']),66)
            self.assertEqual(len(c['cycles']),72);self.assertEqual(len(c['conditions']),192)
            self.assertIsNone(c['full_machine_cost_JPY']);self.assertFalse(c['actual_qualified'])
            rows=c['mass_ledger'];self.assertEqual(len({(x['owner'],x['name']) for x in rows}),len(rows))
            self.assertAlmostEqual(sum(x['mass_kg'] for x in rows),c['total_allocated_mass_kg'])
            for owner,key in [('upper','upper_mass_com_I'),('fore','fore_mass_com_I')]:
                M,C,I=c[key];rr=[x for x in rows if x['owner']==owner]
                self.assertAlmostEqual(sum(x['mass_kg'] for x in rr),M)
                self.assertAlmostEqual(sum(x['mass_kg']*x['x_m'] for x in rr),M*C)
                self.assertAlmostEqual(sum(x['I_com_kgm2']+x['mass_kg']*(x['x_m']**2+x.get('y_m',0)**2) for x in rr),I+M*C*C)
            cat=c['catalogue'];z=c['design_key']['ring_z_mm'];root=c['geometry']['root_z_mm'];P=c['illustrative_midpoint_N']
            for x in c['conditions']:
                if P is None:self.assertIsNone(x['support']);continue
                F=x['bounds']['combined_force_bound_N'];s=x['support'];R=2*P
                M=R*abs(z)+F*abs(31-z);eq=R+F+2*M/cat['dp']
                self.assertAlmostEqual(s['equivalent_radial_screen_N'],eq);self.assertAlmostEqual(s['reference_C0_over_screen'],cat['C0_N']/eq)
                ro=cat['d']/2
                self.assertAlmostEqual(s['unnotched_root_bending_MPa'],(R*abs(root)+F*abs(31-root))/(math.pi*(ro**4-(ro-3)**4)/(4*ro)))
            self.assertEqual(c['stop_model_all'],all(x['bounds']['sufficient_model_inequalities_met'] for x in c['conditions']))
            self.assertAlmostEqual(c['minimum_midpoint_C0_reference_ratio'],cat['C0_N']/force,places=6)
            tr=c['tension_trade'];Q=max(x['bounds']['combined_remote_bound_Nm'] for x in c['conditions']);F=max(x['bounds']['combined_force_bound_N'] for x in c['conditions'])
            self.assertAlmostEqual(tr['required_mean_boundary_N'],Q/(.220/math.pi))
            self.assertEqual(len(tr['rows']),48)
            self.assertEqual({(x['strict_span_reserve_N'],x['assumed_axial_N'],x['strict_ratio_reference']) for x in tr['rows']},set(product((10.,25.,50.,100.),(0.,50.,100.),(None,2.,3.,5.))))
            for x in tr['rows']:
                lo=Q/(.220/math.pi)+x['strict_span_reserve_N'];ratio=x['strict_ratio_reference'];axial=x['assumed_axial_N']
                hi=975. if ratio is None else min(975.,(cat['C0_N']/ratio-F*(1+2*abs(31-z)/cat['dp'])-.44*axial)/(2+4*abs(z)/cat['dp']))
                self.assertAlmostEqual(x['open_lower_N'],lo);self.assertAlmostEqual(x['open_upper_N'],hi);self.assertAlmostEqual(x['width_N'],max(0,hi-lo))
                self.assertEqual(x['nonempty'],lo<hi)
                totals[ratio]+=x['nonempty']
                self.assertAlmostEqual(x['demand_at_excluded_lower_boundary']['equivalent_radial_screen_N'],2*lo+F+2*(2*lo*abs(z)+F*abs(31-z))/cat['dp']+.44*axial)
                self.assertEqual(x['feasible_lower_boundary_reference'],x['demand_at_excluded_lower_boundary'] if lo<hi else None)
                if lo<hi:
                    P=x['illustrative_midpoint_N'];self.assertAlmostEqual(P,(lo+hi)/2)
                    self.assertAlmostEqual(x['midpoint_worst_support']['equivalent_radial_screen_N'],2*P+F+2*(2*P*abs(z)+F*abs(31-z))/cat['dp']+.44*axial)
                    self.assertGreater(x['midpoint_worst_low_span_N'],x['strict_span_reserve_N'])
                    self.assertGreater(x['midpoint_reaction_margin_N'],50.)
                    if ratio is not None:self.assertGreater(x['midpoint_worst_support']['reference_C0_over_screen'],ratio)
                else:self.assertIsNone(x['illustrative_midpoint_N']);self.assertIsNone(x['midpoint_worst_support'])
            self.assertIsNone(tr['actual_running_mean_relation'])
            stations=c['annular_stations'];overlap=[];cross=[]
            for a,b in combinations(stations,2):
                dr=min(a['ro'],b['ro'])-max(a['ri'],b['ri']);dz=min(a['z1'],b['z1'])-max(a['z0'],b['z0'])
                if dr>0 and dz>0:overlap.append(frozenset((a['name'],b['name'])))
                if dr>=0 and dz>=0 and {a['owner'],b['owner']}=={'upper','fore'}:cross.append(frozenset((a['name'],b['name'])))
            self.assertEqual(set(overlap),{frozenset(x) for x in c['geometry']['overlap_pairs']})
            self.assertEqual(set(cross),{frozenset(x) for x in c['geometry']['cross_owner_contacts']})
            self.assertIsNone(c['external_screen']['actual_clearance'])
        self.assertEqual(totals,{None:144,2.:144,3.:116,5.:48})
        self.assertEqual(r['actual_qualified_ids'],[])

if __name__=='__main__':unittest.main()
