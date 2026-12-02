import math
import unittest
from envelope import ROOT,load_model
from transmission_evidence_ledger import read_json
from integrated_pareto import report,profile_result,candidate,COMMON,FULL,UNKNOWN

class IntegratedParetoTests(unittest.TestCase):
    def test_no_mass_cutoff_and_missing_evidence(self):
        def c(k,m,q,f):
            return candidate('fixture',(k,),dict(moving_allocation_kg=m,distal_torque_triangle_Nm=q,distal_force_triangle_N=f),{},'fixture')
        rows=[c('light',.6,20.,100.),c('heavy',.8,18.,90.),c('dominated',.7,21.,101.),c('tie',.6,20.,100.)]
        r=profile_result('test',COMMON,(),'',rows)['ranking']
        self.assertEqual(r['conditional_front_ids'],sorted(x['id'] for x in (rows[0],rows[1],rows[3])))
        self.assertEqual(r['eligible_count'],4)
        mixed=rows+[c('below_reference',.5,22.,105.)]
        self.assertIn(mixed[-1]['id'],profile_result('test',COMMON,(),'',mixed)['ranking']['conditional_front_ids'])
        self.assertEqual(r['dominated_by'][rows[2]['id']],sorted(x['id'] for x in (rows[0],rows[3])))
        full=profile_result('full',FULL,('actual_qualified',),'',rows)['ranking']
        self.assertEqual(full['eligible_count'],0)
        self.assertEqual(full['conditional_front_ids'],[])
        self.assertEqual(len(full['excluded']),4)

    def test_report(self):
        m=load_model(ROOT/'config/nominal.toml')
        p=read_json(ROOT/'results/cad_evidence_mass_tip.json')
        t=read_json(ROOT/'results/cad_tendon_drive_concept.json')
        r=read_json(ROOT/'results/cad_integrated_pareto.json')
        self.assertEqual(r['candidate_count'],168);self.assertEqual(len(r['candidates']),168)
        self.assertFalse(r['mass_reference_is_exclusion'])
        self.assertEqual(r['mass_reference_kg'],.55)
        self.assertEqual(r['physical_gates'],'OPEN');self.assertFalse(r['hardware_motion_authorized'])
        self.assertEqual(r['actual_qualified_ids'],[]);self.assertEqual(r['hardware_verified_front_ids'],[])
        self.assertEqual(r['full_system_cost_performance_front_ids'],[])
        by={x['id']:x for x in r['candidates']};self.assertEqual(len(by),168)
        self.assertEqual(sum(x['kind']=='belt' for x in by.values()),72)
        self.assertEqual(sum(x['kind']=='cable' for x in by.values()),96)
        self.assertEqual([(x['profile']['id'],x['ranking']['candidate_count'],x['ranking']['eligible_count']) for x in r['profiles']],
            [('common_planar_reference',168,168),('belt_model_reference',72,72),('cable_elastic_reference',96,96),('cable_assumed_stress_reference',96,96),('full_system_evidence',168,0)])
        parents={(x['case_id'],x['design_id'],x['scenario']):x for x in p['cases']}
        cables={(x['case_id'],x['design_id'],x['diameter_mm'],x['shell_wall_mm']):x for x in t['cases']}
        for c in by.values():
            z=c['metrics'];key=tuple(c['source_identity'])
            self.assertFalse(c['actual_qualified']);self.assertTrue(all(v=='OPEN' for v in c['physical_issue_groups'].values()))
            self.assertTrue(all(z[k] is None for k in UNKNOWN))
            if c['kind']=='belt':
                x=parents[key]
                self.assertAlmostEqual(z['moving_allocation_kg'],x['reconciliation']['moving_link_allocation_kg'])
                matched=[v for v in x['cycles'] if v['payload_kg']==v['setting_kg']]
                self.assertEqual(z['normal_peak_motor_Nm'],max(max(v['motor_peak_abs_torque_Nm']) for v in x['cycles']))
                self.assertEqual(z['matched_rms_motor_Nm'],max(max(v['motor_rms_torque_Nm']) for v in matched))
                self.assertEqual(z['matched_mean_positive_power_W'],max(v['mean_positive_bus_power_W'] for v in matched))
            else:
                x=cables[key];q=x['conditional_load'];g=x['geometry']
                self.assertEqual(z['moving_allocation_kg'],x['updated_mass_kg'])
                self.assertEqual(z['distal_torque_triangle_Nm'],q['torque_triangle_Nm'])
                self.assertEqual(z['distal_force_triangle_N'],q['distal_force_triangle_N'])
                self.assertEqual(z['full_strand_stiffness_reference_Nm_rad'],g['reference_torsional_stiffness_full_length_Nm_rad'])
                self.assertEqual(z['metal_stress_reference_MPa'],q['high_span_metal_stress_MPa'])
                self.assertNotIn('normal_peak_motor_Nm',z)
        for g in r['profiles']:
            pr=g['profile'];rr=g['ranking']
            excluded={x['id'] for x in rr['excluded']}
            eligible=[by[k] for k in g['candidate_ids'] if k not in excluded]
            def dom(a,b):
                signs=[(a['metrics'][k]-b['metrics'][k])*(1 if d=='min' else -1) for k,d in pr['objectives'].items()]
                return max(signs)<=0 and min(signs)<0
            expected=sorted(a['id'] for a in eligible if not any(dom(b,a) for b in eligible))
            self.assertEqual(rr['conditional_front_ids'],expected)
            self.assertEqual(rr['dominated_by'],{a['id']:sorted(b['id'] for b in eligible if dom(b,a)) for a in eligible if any(dom(b,a) for b in eligible)})
            self.assertFalse(rr['release_authority'])
        with self.assertRaises(ValueError):report(m,p,dict(t,cases=t['cases'][:-1]))

if __name__=='__main__':unittest.main()
