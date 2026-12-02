import copy
import itertools
import math
import unittest
from envelope import ROOT
from transmission_evidence_ledger import read_json
from motor_catalogue_reference import observations,reference,ro_rows

class MotorCatalogueReferenceTests(unittest.TestCase):
    def test_observations_and_ratios(self):
        s=read_json(ROOT/'bom/motor_catalogue_observations.json')
        obs=observations(s)
        expected={'ri70':(.2704,.94,2.68),'ro80-lite':(.265,1.3,4.),'ri100':(.5,1.76,4.95),
            'ro100-lite':(.525,4.,12.),'ro100-standard':(.710,4.,12.),'ri115-ph':(1.108,5.5,16.),
            'ilm85x26':(.670,2.9,9.37),'ilm-e85x23':(.6298,2.58,8.31),'ilm115x50':(2.180,9.51,31.4)}
        self.assertEqual({k:tuple(x[f] for f in ('kit_mass_kg','rated_torque_Nm','peak_torque_Nm')) for k,x in obs.items()},expected)
        self.assertEqual(obs['ro80-lite']['rotor_inertia_kgm2'],1600e-7)
        self.assertEqual(obs['ro100-lite']['rotor_inertia_kgm2'],5290e-7)
        self.assertEqual(obs['ro100-standard']['rotor_inertia_kgm2'],8700e-7)
        self.assertAlmostEqual(obs['ilm115x50']['rotor_inertia_kgm2'],7.9e-4)
        self.assertIsNone(obs['ilm115x50']['rated_speed_rpm'])
        self.assertEqual(obs['ilm115x50']['no_load_speed_rpm'],620)
        for k,rpm,J in (('ilm85x26',1560,.000106),('ilm-e85x23',1606,.000108)):
            self.assertIsNone(obs[k]['rated_speed_rpm']);self.assertEqual(obs[k]['no_load_speed_rpm'],rpm)
            self.assertAlmostEqual(obs[k]['rotor_inertia_kgm2'],J)
        self.assertEqual(len(s['observation_history']),2)
        for k in ('ro80-lite','ro100-lite','ro100-standard'):
            x=obs[k]
            for owner in ('upper','fore') if k=='ro100-standard' else ('upper',):
                rows=ro_rows(x,owner)
                self.assertAlmostEqual(sum(r['mass_kg'] for r in rows),x['kit_mass_kg']+.02)
                rotor=next(r for r in rows if r['name']=='catalogue_RO_rotor')
                self.assertEqual((rotor['owner'],rotor['x_m'],rotor['mass_kg'],rotor['I_com_kgm2']),('fore',0.,x['rotor_mass_kg'],x['rotor_inertia_kgm2']))
                res=[r for r in rows if r['name']=='catalogue_RO_unallocated_residual']
                self.assertEqual(len(res),1 if k=='ro100-standard' else 0)
                if res:
                    self.assertEqual(res[0]['owner'],owner);self.assertAlmostEqual(res[0]['mass_kg'],.03)
        with self.assertRaises(ValueError):ro_rows(obs['ro100-lite'],'fore')
        for field,bad in (('kit_mass_kg',True),('peak_torque_Nm',float('nan')),('rated_voltage_V',36),('actual_installed_motor_capacity',0)):
            b=copy.deepcopy(s);b['observations'][0][field]=bad
            with self.assertRaises(ValueError):observations(b)
        fixture=dict(peak_output_torque_Nm=[1.,18.],matched_output_rms_Nm=[1.,4.],
            stop_output_torque_triangle_Nm=[1.,20.],peak_output_speed_rad_s=[1.,8.],stop_output_speed_triangle_rad_s=[1.,9.])
        q=reference(fixture,obs['ro100-lite'])
        self.assertFalse(q['sampled_peak_within_published_scalar_peak']);self.assertTrue(q['matched_rms_within_published_scalar_rated'])
        self.assertFalse(q['stop_triangle_within_published_scalar_peak'])
        for v in q['ratio_sensitivities']:
            eta=v['assumed_transmission_efficiency']
            self.assertAlmostEqual(v['normal_scalar_ratio_reference'],18/(12*eta))
            self.assertAlmostEqual(v['including_stop_triangle_ratio_reference'],20/(12*eta))
            self.assertAlmostEqual(v['rated_speed_normal_ratio_reference'],2000*2*math.pi/(60*8))
            self.assertAlmostEqual(v['no_load_speed_stop_ratio_reference'],2550*2*math.pi/(60*9))
            self.assertIsNone(v['actual_feasible_ratio_interval'])

    def test_report(self):
        load=lambda n:read_json(ROOT/'results'/n)
        r=load('cad_motor_catalogue_reference.json');d=load('cad_direct_drive_reference.json');p=load('cad_evidence_mass_tip.json')
        src=read_json(ROOT/'bom/motor_catalogue_observations.json');obs=observations(src)
        self.assertEqual((r['proxy_comparison_count'],r['recomputed_case_count'],r['cycle_count'],r['stop_count']),(1296,48,3456,9216))
        self.assertEqual(r['physical_gates'],'OPEN');self.assertFalse(r['hardware_motion_authorized']);self.assertFalse(r['mass_reference_is_exclusion'])
        self.assertEqual(r['actual_qualified_ids'],[]);self.assertEqual(r['complete_system_front_ids'],[])
        self.assertEqual(r['observations'],src['observations'])
        dc={x['id']:x for x in d['cases'] if x['kind']=='relative'}
        parents={(x['case_id'],x['design_id']):x for x in p['cases'] if x['scenario']=='G_tip_compact'}
        self.assertEqual({(x['source_case_id'],x['motor_id']) for x in r['proxy_comparisons']},set(itertools.product(dc,obs)))
        self.assertEqual(len(r['proxy_comparisons']),1296)
        def verify(q,v,o):
            peak=v['peak_output_torque_Nm'][1];rms=v['matched_output_rms_Nm'][1];stop=v['stop_output_torque_triangle_Nm'][1]
            self.assertEqual(q['normal_peak_output_Nm'],peak);self.assertEqual(q['matched_output_rms_Nm'],rms);self.assertEqual(q['stop_output_triangle_Nm'],stop)
            for key,n,den in (('published_peak_to_sampled_peak_ratio',o['peak_torque_Nm'],peak),('published_rated_to_matched_rms_ratio',o['rated_torque_Nm'],rms),('published_peak_to_stop_triangle_ratio',o['peak_torque_Nm'],stop)):
                self.assertAlmostEqual(q[key],n/den,places=12)
            self.assertEqual(q['sampled_peak_within_published_scalar_peak'],peak<=o['peak_torque_Nm'])
            self.assertEqual(q['matched_rms_within_published_scalar_rated'],rms<=o['rated_torque_Nm'])
            self.assertEqual(q['stop_triangle_within_published_scalar_peak'],stop<=o['peak_torque_Nm'])
            self.assertAlmostEqual(q['normal_output_speed_rpm'],v['peak_output_speed_rad_s'][1]*30/math.pi)
            self.assertAlmostEqual(q['stop_output_speed_triangle_rpm'],v['stop_output_speed_triangle_rad_s'][1]*30/math.pi)
            self.assertEqual([z['assumed_transmission_efficiency'] for z in q['ratio_sensitivities']],[.85,.95])
            for z in q['ratio_sensitivities']:
                eta=z['assumed_transmission_efficiency']
                n=max(1.,peak/o['peak_torque_Nm']/eta,rms/o['rated_torque_Nm']/eta)
                self.assertAlmostEqual(z['normal_scalar_ratio_reference'],n)
                self.assertAlmostEqual(z['including_stop_triangle_ratio_reference'],max(n,stop/o['peak_torque_Nm']/eta))
                for field,value,speed in (('rated_speed_normal_ratio_reference',o['rated_speed_rpm'],q['normal_output_speed_rpm']),('no_load_speed_stop_ratio_reference',o['no_load_speed_rpm'],q['stop_output_speed_triangle_rpm'])):
                    if value is None:self.assertIsNone(z[field])
                    else:self.assertAlmostEqual(z[field],value/speed)
                self.assertIsNone(z['actual_feasible_ratio_interval'])
            self.assertFalse(q['actual_drive_qualified']);self.assertIsNone(q['actual_stop_capacity']);self.assertIsNone(q['actual_thermal_capacity'])
        for x in r['proxy_comparisons']:
            c=dc[x['source_case_id']];o=obs[x['motor_id']];g=c['package']
            verify(x,c['metrics'],o)
            self.assertAlmostEqual(x['catalogue_kit_minus_proxy_active_mass_kg'],o['kit_mass_kg']-g['active_package_mass_kg'])
            self.assertAlmostEqual(x['catalogue_od_minus_proxy_od_mm'],o['outer_diameter_mm']-2*g['outer_radius_mm'])
            self.assertEqual(x['sampled_peak_within_published_scalar_peak'],x['motor_id']=='ilm115x50')
            self.assertEqual(x['stop_triangle_within_published_scalar_peak'],x['motor_id']=='ilm115x50')
        removed={('upper','remote belt incl. wrap translation'),('fore','rim'),('fore','web'),('fore','flange_negative'),('fore','flange_positive')}
        identities={(x['source_identity'][0],x['source_identity'][1],x['motor_id'],x['residual_owner_hypothesis']) for x in r['cases']}
        self.assertEqual(identities,{(*k,m,o) for k in parents for m,o in (('ro80-lite','upper'),('ro100-lite','upper'),('ro100-standard','upper'),('ro100-standard','fore'))})
        self.assertEqual(len(r['cases']),48)
        for x in r['cases']:
            k=tuple(x['source_identity'][:2]);p=parents[k];o=obs[x['motor_id']]
            before={(a['owner'],a['name']):a for a in p['mass_ledger']}
            after={(a['owner'],a['name']):a for a in x['mass_ledger']}
            self.assertEqual(len(after),len(x['mass_ledger']))
            self.assertEqual(set(map(tuple,x['replaced_row_ids'])),removed)
            self.assertFalse(removed&set(after))
            for a in set(before)-removed:self.assertEqual(before[a],after[a])
            added=set(after)-set(before)
            self.assertEqual(len(added),5 if x['motor_id']=='ro100-standard' else 4)
            self.assertAlmostEqual(x['moving_allocation_kg'],p['reconciliation']['moving_link_allocation_kg']-sum(before[a]['mass_kg'] for a in removed)+o['kit_mass_kg']+.02,places=12)
            self.assertEqual(after['fore','catalogue_RO_rotor']['I_com_kgm2'],o['rotor_inertia_kgm2'])
            for owner,field in (('upper','upper_mass_com_I'),('fore','fore_mass_com_I')):
                rows=[a for a in after.values() if a['owner']==owner];M=sum(a['mass_kg'] for a in rows)
                C=sum(a['mass_kg']*a['x_m'] for a in rows)/M
                I=sum(a['I_com_kgm2']+a['mass_kg']*(a['x_m']**2+a.get('y_m',0.)**2) for a in rows)-M*C*C
                for a,b in zip(x[field],(M,C,I)):self.assertAlmostEqual(a,b,places=12)
            self.assertEqual((len(x['cycles']),len(x['stops'])),(72,192))
            v=x['metrics'];cy=x['cycles'];st=x['stops'];matched=[a for a in cy if a['payload_kg']==a['setting_kg']]
            for f,rr,k in (('peak_output_torque_Nm',cy,'output_peak_torque_Nm'),('matched_output_rms_Nm',matched,'output_rms_torque_Nm'),('peak_output_speed_rad_s',cy,'output_peak_speed_rad_s'),('stop_output_torque_triangle_Nm',st,'output_torque_triangle_Nm'),('stop_output_speed_triangle_rad_s',st,'output_speed_triangle_rad_s')):
                self.assertEqual(v[f],[max(a[k][i] for a in rr) for i in (0,1)])
            verify(x['reference'],v,o)
            self.assertFalse(x['reference']['sampled_peak_within_published_scalar_peak'])
            self.assertFalse(x['actual_qualified']);self.assertIsNone(x['actual_complete_BOM'])
        profile=r['profiles'][0];self.assertEqual(profile['ranking']['eligible_count'],48);self.assertFalse(profile['ranking']['release_authority'])
        metrics={x['id']:(x['moving_allocation_kg'],1/x['reference']['published_peak_to_sampled_peak_ratio'],1/x['reference']['published_rated_to_matched_rms_ratio'],1/x['reference']['published_peak_to_stop_triangle_ratio']) for x in r['cases']}
        # Avoid inverse-ratio rounding when reconstructing exact ranking.
        for x in r['cases']:
            q=x['reference'];o=obs[x['motor_id']]
            metrics[x['id']]=(x['moving_allocation_kg'],q['normal_peak_output_Nm']/o['peak_torque_Nm'],q['matched_output_rms_Nm']/o['rated_torque_Nm'],q['stop_output_triangle_Nm']/o['peak_torque_Nm'])
        def dom(a,b):return all(x<=y for x,y in zip(a,b)) and any(x<y for x,y in zip(a,b))
        self.assertEqual(profile['ranking']['conditional_front_ids'],sorted(k for k,v in metrics.items() if not any(dom(a,v) for a in metrics.values())))

if __name__=='__main__':unittest.main()
