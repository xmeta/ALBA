import itertools
import math
import unittest
from envelope import ROOT
from transmission_evidence_ledger import read_json
from positive_offset_spur import swept_box
from spur_supported_packaging import pair,pair_box

class PositiveOffsetSpurTests(unittest.TestCase):
    def test_sweep(self):
        a=swept_box('a',[48.,188.,6.,24.,24.,42.])
        self.assertAlmostEqual(a['ri_mm'],math.hypot(48,6))
        self.assertAlmostEqual(a['ro_mm'],math.hypot(188,24))
        b=swept_box('b',[-20.,48.,-20.,20.,33.,39.])
        self.assertEqual(b['ri_mm'],0.)
        self.assertAlmostEqual(b['ro_mm'],52.)

    def test_report(self):
        load=lambda n:read_json(ROOT/'results'/n)
        r=load('cad_positive_offset_spur.json');web=load('cad_webbed_spur_reference.json')
        pack=load('cad_spur_supported_packaging.json');integrated=load('cad_integrated_link_allocations.json')
        src=read_json(ROOT/'bom/motor_catalogue_observations.json')
        obs={o['id']:o for o in src['observations']}
        old={tuple(x['source_identity']):x for x in web['cases']}
        parents={(x['case_id'],x['design_id']):x for x in integrated['cases'] if x['architecture']=='cross' and x['design_id']!='control'}
        pp={tuple(x['source_identity']):x for x in pack['cases']}
        self.assertEqual((r['geometry_count'],r['candidate_count'],r['cycle_count'],r['stop_count']),(288,864,62208,165888))
        self.assertEqual(len(r['layouts']),288);self.assertEqual(len(r['cases']),864)
        self.assertEqual(r['physical_gates'],'OPEN');self.assertFalse(r['hardware_motion_authorized'])
        self.assertFalse(r['mass_reference_is_exclusion']);self.assertEqual(r['actual_qualified_ids'],[])
        layouts={tuple(x['source_identity']):x for x in r['layouts']}
        self.assertEqual(set(layouts),{(*k,gap) for k in pp for gap in (22.,30.)})
        self.assertEqual({tuple(x['source_identity']) for x in r['cases']},{(*k,gap) for k in old for gap in (22.,30.)})
        clear=0
        for k,l in layouts.items():
            p=l['placement'];e=l['extension'];s=l['shaft_stock'];q=l['screen']
            parent=parents[k[:2]];terminal=parent['geometry']['terminal_new'];b=k[-2];gap=k[-1]
            prior=next(x for x in pp[k[:-1]]['layouts'] if (x['placement']['gear_center_z_mm'],x['placement']['motor_side'],x['placement']['motor_gap_mm'])==(48.,1,gap))
            self.assertEqual(p,prior['placement']);self.assertEqual(prior['screen']['rotor_extension_axial_overlap_mm'],0)
            self.assertTrue(prior['screen']['no_negative_represented_envelope_pairs'])
            a=e['envelope'];ri=terminal['ri'];ro=terminal['ro'];start=parent['geometry']['fore_bridge']['box_mm'][5];end=48+b/2
            self.assertEqual((a['ri_mm'],a['ro_mm'],a['z_mm']),(ri,ro,[start,end]))
            self.assertEqual(a['xy'],[0.,0.]);self.assertEqual(e['length_mm'],end-start)
            self.assertEqual(e['upstream_terminal_face_z_mm'],33.)
            self.assertEqual(e['bridge_far_face_z_mm'],39.)
            self.assertEqual(e['wheel_axial_engagement_mm'],b)
            area=math.pi*(ro**2-ri**2);J=math.pi*(ro**4-ri**4)/2
            self.assertAlmostEqual(e['mass_kg'],area*(end-start)*2810e-9,places=12)
            self.assertAlmostEqual(e['polar_inertia_kgm2'],J*(end-start)*2810e-15,places=12)
            self.assertAlmostEqual(e['ideal_extension_torsional_stiffness_Nm_rad'],26e9*J*1e-9/(end-start))
            self.assertEqual(s['length_mm'],b+gap);self.assertEqual(s['radius_mm'],6.)
            self.assertAlmostEqual(s['mass_kg'],36*math.pi*(b+gap)*7850e-9,places=12)
            self.assertAlmostEqual(s['polar_inertia_kgm2'],18*s['mass_kg']*1e-6,places=12)
            self.assertEqual(q['nominal_wheel_axial_engagement_mm'],b)
            self.assertEqual(q['nominal_face_path'],['rotor_extension','fore_bridge','positive_fore_extension','wheel_tip_stock'])
            pairs={tuple(x['pair']):x['gap_mm'] for x in q['extension_checks']}
            self.assertEqual(len(pairs),len(q['extension_checks']))
            self.assertEqual(pairs[('positive_fore_extension','fore_bridge')],0.)
            self.assertEqual(pairs[('positive_fore_extension','wheel_tip_stock')],0.)
            self.assertEqual(q['extension_negative_pairs'],[x for x in q['extension_checks'] if x['gap_mm']<-1e-9])
            self.assertEqual(q['nonnegative_represented_envelopes'],q['base_screen']['no_negative_represented_envelope_pairs'] and not q['extension_negative_pairs'])
            clear+=q['nonnegative_represented_envelopes']
            self.assertIsNone(q['actual_connected_torque_path']);self.assertIsNone(q['actual_full_clearance'])
            self.assertIsNone(e['actual_capacity']);self.assertIsNone(s['actual_rotor_coupling'])
        self.assertEqual(r['local_nonnegative_with_nominal_engagement_count'],clear)
        by={}
        for x in r['cases']:
            k=tuple(x['source_identity']);c=old[k[:-1]];l=layouts[tuple(x['layout_identity'])]
            self.assertEqual(tuple(x['layout_identity']),(*k[:-2],k[-1]))
            self.assertEqual(x['parent_candidate_id'],c['id'])
            e=l['extension'];s=l['shaft_stock'];g=c['geometry']
            before={(a['owner'],a['name']):a for a in c['mass_ledger']}
            after={(a['owner'],a['name']):a for a in x['mass_ledger']}
            self.assertEqual(len(after),len(x['mass_ledger']))
            self.assertEqual(set(after)-set(before),{('fore','positive_fore_extension'),('upper','spur_supported_shaft_stock')})
            for a in before:self.assertEqual(before[a],after[a])
            self.assertAlmostEqual(after['fore','positive_fore_extension']['mass_kg'],e['mass_kg'],places=12)
            self.assertAlmostEqual(after['upper','spur_supported_shaft_stock']['mass_kg'],s['mass_kg'],places=12)
            self.assertAlmostEqual(after['upper','spur_supported_shaft_stock']['I_com_kgm2'],s['polar_inertia_kgm2'],places=12)
            self.assertAlmostEqual(after['fore','positive_fore_extension']['I_com_kgm2'],e['polar_inertia_kgm2'],places=12)
            self.assertAlmostEqual(x['spin_polar_inertia_kgm2'],g['spin_polar_inertia_kgm2']+s['polar_inertia_kgm2'],places=12)
            for owner,field in (('upper','upper_mass_com_I'),('fore','fore_mass_com_I')):
                rr=[a for a in after.values() if a['owner']==owner]
                M=sum(a['mass_kg'] for a in rr);X=sum(a['mass_kg']*a['x_m'] for a in rr)/M
                I=sum(a['I_com_kgm2']+a['mass_kg']*(a['x_m']**2+a.get('y_m',0.)**2) for a in rr)-M*X*X
                for v,w in zip(x[field],(M,X,I)):self.assertAlmostEqual(v,w,places=12)
            z=x['metrics'];self.assertAlmostEqual(z['moving_allocation_kg'],c['metrics']['moving_allocation_kg']+e['mass_kg']+s['mass_kg'],places=12)
            self.assertEqual((x['cycle_count'],x['stop_count']),(72,192))
            d=x['comparison_detail']
            self.assertEqual((d['matched_cycle_count'],d['stop_count']),(24,192))
            v=x['support_reference'];mesh=x['mesh_reference'];N=g['ratio'];b=g['wheel']['face_width_mm'];T=mesh['output_torque_triangle_Nm']
            F=1000*T/(g['wheel']['pitch_radius_mm']*math.cos(math.pi/9))
            self.assertAlmostEqual(v['transverse_force_N'],F);self.assertAlmostEqual(v['transmitted_pinion_torque_Nm'],T/N)
            a=b/2+6;L=k[-1]-12
            self.assertAlmostEqual(v['near_signed_reaction_N'],F*(1+a/L))
            self.assertAlmostEqual(v['far_signed_reaction_N'],-F*a/L)
            self.assertAlmostEqual(z['ideal_shaft_deflection_mm'],64*F*a*a*(a+L)/(3*210000*math.pi*12**4))
            self.assertEqual(z['ideal_extension_torsional_stiffness_Nm_rad'],e['ideal_extension_torsional_stiffness_Nm_rad'])
            self.assertEqual(x['scalar_reference_met'],all(z[f]<=1 for f in ('motor_peak_utilization','matched_motor_rms_utilization','motor_stop_triangle_utilization')))
            for h in ('cycle_results_sha256','stop_results_sha256'):
                self.assertEqual(len(x[h]),64);self.assertTrue(all(ch in '0123456789abcdef' for ch in x[h]))
            self.assertIsNone(x['actual_support_mass_kg']);self.assertIsNone(x['actual_installed_mass_kg']);self.assertFalse(x['actual_qualified'])
            by[x['id']]=x
        self.assertEqual(len(by),864)
        self.assertEqual(clear,288)
        self.assertEqual(sum(x['scalar_reference_met'] for x in by.values()),432)
        for name,lo,hi in (
            ('moving_allocation_kg',1.009089818296,2.584874699981),
            ('max_matched_positive_net_mechanical_work_J',10.767605881575,12.893247177975),
            ('max_matched_net_mechanical_power_W',48.039590455526,62.467651890849),
            ('max_stop_moving_force_triangle_N',104.458936863167,125.913269032880),
            ('max_stop_whole_moment_triangle_Nm',41.447118170392,46.029239681039),
            ('near_support_reaction_N',402.329005375,1406.734487889),
            ('ideal_shaft_deflection_mm',.000643714470,.003665563742),
        ):
            vals=[x['metrics'][name] for x in by.values()]
            self.assertAlmostEqual(min(vals),lo,places=7)
            self.assertAlmostEqual(max(vals),hi,places=7)
        for k,count in (('motor_peak_utilization',576),('matched_motor_rms_utilization',720),('motor_stop_triangle_utilization',432)):
            self.assertEqual(sum(x['metrics'][k]<=1 for x in by.values()),count)
        p=r['profiles'][0];rank=p['ranking'];obj=p['profile']['objectives']
        self.assertEqual(rank['eligible_count'],864);self.assertFalse(rank['release_authority'])
        def dom(a,b):
            d=[(a['metrics'][k]-b['metrics'][k])*(1 if v=='min' else -1) for k,v in obj.items()]
            return max(d)<=0 and min(d)<0
        w={a['id']:sorted(b['id'] for b in by.values() if dom(b,a)) for a in by.values()}
        self.assertEqual(rank['conditional_front_ids'],sorted(k for k,v in w.items() if not v))
        self.assertEqual(rank['dominated_by'],{k:v for k,v in w.items() if v})

if __name__=='__main__':unittest.main()
