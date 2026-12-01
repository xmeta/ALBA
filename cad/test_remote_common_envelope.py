import math
import unittest
from remote_common_envelope import ROOT,report,manifest
from elbow_distal_loads import report as distal_report
from envelope import load_model
from evidence_contract import digest

class CommonTests(unittest.TestCase):
    def test_full_population(self):
        r=report(ROOT/'results');d=distal_report(ROOT/'results');m=load_model(ROOT/'config/nominal.toml')
        by={x['parent_case_id']:x for x in d['cases']}
        self.assertEqual(len(r['cases']),48)
        self.assertEqual({(x['parent_case_id'],x['payload_kg'],x['T_s']) for x in r['cases']},
                         {(x['parent_case_id'],b['payload_kg'],b['T_s']) for x in d['cases'] for b in x['benchmarks']})
        counts=dict(infeasible=0,below_reference=0,equal_reference=0,above_reference=0)
        for c in r['cases']:
            parent=by[c['parent_case_id']];p=c['payload_kg'];T=c['T_s']
            mass,x,I=parent['fore_mass_com_I'];mt=p+m.arm.tool_mass
            B=I+mass*x*x+mt*m.arm.L2**2;H=m.arm.L1*(mass*x+mt*m.arm.L2);G=9.81*(mass*x+mt*m.arm.L2)
            v=1.875*math.pi/3/T;a=10/math.sqrt(3)*math.pi/3/T**2
            self.assertEqual(len(c['scenarios']),54)
            self.assertEqual({(z['downstream_fraction'],z['relative_drag_Nm'],z['common_mode_N']) for z in c['scenarios']},
                            {(f,D,P) for f in (0.,.5,1.) for D in (0.,.25,1.) for P in (150.,250.,400.,600.,1000.,1100.)})
            for z in c['scenarios']:
                f,D,P=z['downstream_fraction'],z['relative_drag_Nm'],z['common_mode_N']
                J=f*.004;coupling=H*math.sqrt(a*a+v**4)
                expected={'corotation':(B+J+H)*a+G,'counterrotation':(B+J)*a+coupling+G+D,
                          'shoulder_only':coupling+G+D,'forearm_only':(B+J)*a+G+D}
                for n,val in expected.items():self.assertAlmostEqual(z['move_bounds_Nm'][n],val)
                maximum=max(expected.values());half=maximum*math.pi/.220
                self.assertEqual(z['limiting_moves'],['counterrotation'])
                self.assertAlmostEqual(z['max_conditional_bound_Nm'],maximum)
                self.assertAlmostEqual(z['min_hypothetical_span_N'],P-half)
                self.assertAlmostEqual(z['max_hypothetical_span_N'],P+half)
                taut=all(P>val*math.pi/.220 for val in expected.values())
                self.assertEqual(z['all_moves_positive_tension'],taut)
                self.assertEqual(z['conditional_belt_only_reaction_N'],2*P if taut else None)
                self.assertEqual(z['reference_margin_N'],2000-2*P if taut else None)
                key='infeasible' if not taut else 'below_reference' if P<1000 else 'equal_reference' if P==1000 else 'above_reference'
                counts[key]+=1;self.assertEqual(z['classification'],key)
                L=z['conditional_ideal_support_loads']
                self.assertEqual(L is not None,taut)
                if taut:
                    F=(mass+mt)*9.81+((mass+mt)*m.arm.L1+mass*x+mt*m.arm.L2)*math.sqrt(a*a+v**4)
                    s,root,ro=(10.,22.,8.5) if c['bearing']=='61903-2RS1' else (12.,24.,10.)
                    moment=(root*2*P+(30+root)*F)/1000
                    self.assertAlmostEqual(L['left_radial_triangle_bound_N'],P+(30-s)/(2*s)*F)
                    self.assertAlmostEqual(L['right_radial_triangle_bound_N'],P+(30+s)/(2*s)*F)
                    self.assertAlmostEqual(L['root_bending_triangle_bound_Nm'],moment)
                    self.assertAlmostEqual(L['unnotched_root_bending_triangle_bound_MPa'],moment*1000/(math.pi*(ro**4-6**4)/(4*ro)))
                K=parent['cut_minimum_moment_mm3']
                self.assertEqual(z['cut_connected'],K>0)
                if K:self.assertAlmostEqual(z['conditional_if_full_bound_torque_crosses_cut_MPa'],1000*maximum/K)
                else:self.assertIsNone(z['conditional_if_full_bound_torque_crosses_cut_MPa'])
                self.assertEqual([s['stop_time_s'] for s in z['hypothetical_controlled_stops']],[.1,.2,.5])
                prev=math.inf
                for stop in z['hypothetical_controlled_stops']:
                    A=v/stop['stop_time_s'];Q=(B+J)*A+H*math.sqrt(A*A+v**4)+G+D
                    self.assertAlmostEqual(stop['conditional_torque_box_Nm'],Q)
                    self.assertLessEqual(Q,prev);prev=Q
                    self.assertAlmostEqual(stop['abs_acceleration_bound_rad_s2'],A)
                    half=Q*math.pi/.220
                    self.assertAlmostEqual(stop['positive_endpoint']['span_a_N'],P+half)
                    self.assertAlmostEqual(stop['negative_endpoint']['span_a_N'],P-half)
                    self.assertEqual(stop['conditional_positive_tension'],P>half)
                    self.assertIsNone(stop['actual_stop_feasible'])
                    self.assertIsNone(stop['actual_fault_envelope'])
                self.assertIsNone(z['actual_proof_sufficient'])
        self.assertEqual(r['classification_counts'],counts)
        self.assertEqual(sum(counts.values()),2592)
        self.assertIsNone(r['actual_transmitted_envelope'])
        self.assertIsNone(r['actual_stop_fault_envelope'])
        self.assertFalse(r['command_guard_approved'])
        self.assertEqual(manifest(r)['canonical_report_sha256'],digest(r))

if __name__=='__main__':unittest.main()
