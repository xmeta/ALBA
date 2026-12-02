import itertools
import math
import unittest
from envelope import ROOT
from transmission_evidence_ledger import read_json
from webbed_spur_reference import wheel_stock,mesh_reference,axial_reference

class WebbedSpurReferenceTests(unittest.TestCase):
    def test_report(self):
        load=lambda n:read_json(ROOT/'results'/n)
        r=load('cad_webbed_spur_reference.json');p=load('cad_spur_elbow_reference.json')
        obs={x['id']:x for x in read_json(ROOT/'bom/motor_catalogue_observations.json')['observations']}
        old={x['id']:x for x in p['cases']}
        self.assertEqual((r['candidate_count'],r['new_case_count'],r['new_cycle_count'],r['new_stop_count']),(432,288,20736,55296))
        self.assertEqual(len(r['cases']),432)
        self.assertEqual({(x['parent_case_id'],x['wheel_stock']['web_thickness_mm']) for x in r['cases']},
            {(k,w) for k,v in old.items() for w in (2.,4.,v['geometry']['wheel']['face_width_mm'])})
        self.assertEqual(r['physical_gates'],'OPEN');self.assertFalse(r['hardware_motion_authorized'])
        self.assertFalse(r['mass_reference_is_exclusion']);self.assertEqual(r['actual_qualified_ids'],[]);self.assertEqual(r['complete_system_front_ids'],[])
        G=210e9/2.6;alpha=math.pi/9
        groups={}
        for x in r['cases']:
            c=old[x['parent_case_id']];g=c['geometry'];self.assertEqual(g,x['geometry'])
            wheel=g['wheel'];pin=g['pinion'];s=x['wheel_stock'];t=s['web_thickness_mm'];b=wheel['face_width_mm']
            a=wheel['bore_radius_mm'];z=wheel['outer_radius_mm'];root=wheel['root_radius_reference_mm']
            h=a+2;r0=root-3
            self.assertEqual(len(s['annuli']),3)
            self.assertAlmostEqual(s['radial_web_span_mm'],r0-h)
            self.assertAlmostEqual(s['web_span_to_thickness'],(r0-h)/t)
            self.assertIsNone(s['actual_fillet_and_tool_access'])
            for field in ('cycle_results_sha256','stop_results_sha256'):
                self.assertRegex(x[field],r'^[0-9a-f]{64}
            for row,(ri,ro,th) in zip(s['annuli'],((a,h,b),(h,r0,t),(r0,z,b))):
                self.assertEqual((row['ri_mm'],row['ro_mm'],row['thickness_mm']),(ri,ro,th))
                M=math.pi*(ro**2-ri**2)*th*7850e-9
                self.assertAlmostEqual(row['mass_kg'],M,places=12)
                self.assertAlmostEqual(row['polar_inertia_kgm2'],M*(ri**2+ro**2)/2e6,places=12)
            # Independent subtraction of removed mid-annulus slabs.
            dm=math.pi*(r0**2-h**2)*(b-t)*7850e-9
            dJ=dm*(r0**2+h**2)/2e6
            self.assertAlmostEqual(s['mass_kg'],wheel['blank_mass_kg']-dm,places=12)
            self.assertAlmostEqual(s['removed_stock_mass_kg'],dm,places=12)
            self.assertAlmostEqual(s['polar_inertia_kgm2'],wheel['blank_polar_inertia_kgm2']-dJ,places=12)
            C=1e9/(4*math.pi*G)*((1/a**2-1/z**2)/b+(1/h**2-1/r0**2)*(1/t-1/b))
            self.assertAlmostEqual(1/s['ideal_axisymmetric_wheel_stiffness_Nm_rad'],C,places=15)
            self.assertIsNone(s['actual_wheel_stiffness'])
            before={(r['owner'],r['name']):r for r in c['mass_ledger']};after={(r['owner'],r['name']):r for r in x['mass_ledger']}
            self.assertEqual(set(before),set(after));self.assertEqual(len(after),len(x['mass_ledger']))
            target=('fore','spur_wheel_blank')
            for k in set(before)-{target}:self.assertEqual(before[k],after[k])
            self.assertAlmostEqual(after[target]['mass_kg'],s['mass_kg'],places=12)
            self.assertAlmostEqual(after[target]['I_com_kgm2'],s['polar_inertia_kgm2'],places=12)
            for owner,field in (('upper','upper_mass_com_I'),('fore','fore_mass_com_I')):
                rr=[q for q in after.values() if q['owner']==owner];M=sum(q['mass_kg'] for q in rr);X=sum(q['mass_kg']*q['x_m'] for q in rr)/M
                I=sum(q['I_com_kgm2']+q['mass_kg']*(q['x_m']**2+q.get('y_m',0.)**2) for q in rr)-M*X*X
                for v,e in zip(x[field],(M,X,I)):self.assertAlmostEqual(v,e,places=12)
            m=x['metrics'];self.assertAlmostEqual(m['moving_allocation_kg'],c['metrics']['moving_allocation_kg']-dm,places=12)
            self.assertEqual(x['reused_control'],b==t);self.assertEqual((x['cycle_count'],x['stop_count']),(72,192))
            if b==t:
                for k in ('motor_peak_utilization','matched_motor_rms_utilization','motor_stop_triangle_utilization','shoulder_stop_triangle_Nm','matched_positive_mechanical_input_work_J'):
                    self.assertAlmostEqual(m[k],c['metrics'][k],places=12)
            o=obs[c['motor_id']]
            self.assertEqual(m['motor_peak_utilization'],x['normal_peak_witness']['motor_peak_shaft_Nm']/o['peak_torque_Nm'])
            self.assertEqual(m['matched_motor_rms_utilization'],x['matched_rms_witness']['motor_rms_shaft_Nm']/o['rated_torque_Nm'])
            self.assertEqual(m['motor_stop_triangle_utilization'],x['stop_motor_witness']['motor_shaft_triangle_Nm']/o['peak_torque_Nm'])
            q=x['mesh_reference'];T=x['stop_mesh_witness']['transmitted_output_torque_triangle_Nm']
            self.assertEqual(q['output_torque_triangle_Nm'],T)
            rp=pin['pitch_radius_mm'];rw=wheel['pitch_radius_mm'];Ft=1000*T/rw;Fn=Ft/math.cos(alpha)
            self.assertAlmostEqual(q['transverse_tangential_force_N'],Ft)
            self.assertAlmostEqual(q['transverse_separating_force_N'],Ft*math.tan(alpha))
            self.assertAlmostEqual(q['normal_force_N'],Fn)
            lengths=[math.sqrt(v['outer_radius_mm']**2-(v['pitch_radius_mm']*math.cos(alpha))**2) for v in (pin,wheel)]
            eps=(sum(lengths)-(rp+rw)*math.sin(alpha))/(math.pi*1.5*math.cos(alpha))
            self.assertAlmostEqual(q['standard_contact_ratio_reference'],eps)
            self.assertTrue(q['ideal_unshifted_no_base_circle_interference_reference'])
            for k,v in (('pinion',pin),('wheel',wheel)):
                self.assertAlmostEqual(q[k+'_lewis_nominal_bending_MPa'],Ft/(math.pi*1.5*b*(.154-.912/v['teeth'])))
            # Hertz pressure in equivalent closed form.
            rho=rp*rw*math.sin(alpha)/(rp+rw);E=210000/(2*(1-.3**2))
            self.assertAlmostEqual(q['pitch_point_hertz_pressure_MPa'],math.sqrt(Fn*E/(math.pi*b*rho)))
            self.assertAlmostEqual(q['pitch_point_contact_half_width_mm'],2*Fn/(math.pi*b*q['pitch_point_hertz_pressure_MPa']))
            for v,L in zip(q['shaft_sensitivities'],(10.,20.)):
                self.assertEqual(v['assumed_overhang_mm'],L)
                self.assertAlmostEqual(v['nominal_bending_MPa'],32*Fn*L/(math.pi*12**3))
                self.assertAlmostEqual(v['nominal_torsional_shear_MPa'],16*Ft*rp/(math.pi*12**3))
                self.assertAlmostEqual(v['ideal_tip_deflection_mm'],64*Fn*L**3/(3*210000*math.pi*12**4))
            ax=x['axial_reference'];self.assertAlmostEqual(ax['projected_radial_overlap_mm'],g['motor_outer_diameter_mm']/2-13.5)
            self.assertEqual(ax['gear_axial_interval_mm'],[-b/2,b/2])
            self.assertAlmostEqual(ax['motor_axial_interval_mm'][1],-b/2-2)
            self.assertAlmostEqual(ax['combined_axial_span_mm'],b+2+g['motor_axial_reference_mm'])
            self.assertIsNone(ax['actual_assembly_clearance']);self.assertIsNone(q['actual_tooth_capacity'])
            self.assertFalse(x['actual_qualified']);self.assertIsNone(x['actual_complete_BOM']);self.assertIsNone(x['actual_complete_cost_JPY'])
            groups.setdefault(x['parent_case_id'],[]).append(x)
        for k,rr in groups.items():
            rr.sort(key=lambda x:x['wheel_stock']['web_thickness_mm'])
            for a,b in zip(rr,rr[1:]):
                self.assertLess(a['metrics']['moving_allocation_kg'],b['metrics']['moving_allocation_kg'])
                self.assertLess(a['metrics']['ideal_axisymmetric_wheel_stiffness_Nm_rad'],b['metrics']['ideal_axisymmetric_wheel_stiffness_Nm_rad'])
        cases=r['cases']
        self.assertEqual([sum(x['metrics'][k]<=1 for x in cases) for k in ('motor_peak_utilization','matched_motor_rms_utilization','motor_stop_triangle_utilization')],[288,360,216])
        self.assertEqual(sum(all(x['metrics'][k]<=1 for k in ('motor_peak_utilization','matched_motor_rms_utilization','motor_stop_triangle_utilization')) for x in cases),216)
        fixed=(
            ([x['metrics']['moving_allocation_kg'] for x in cases],.974034827910,2.535921696394),
            ([x['normal_peak_witness']['motor_peak_shaft_Nm'] for x in cases],3.350783670,8.384714564),
            ([x['matched_rms_witness']['motor_rms_shaft_Nm'] for x in cases],.588690042,1.477017628),
            ([x['stop_motor_witness']['motor_shaft_triangle_Nm'] for x in cases],4.007369499,9.980052595),
            ([x['metrics']['shoulder_stop_triangle_Nm'] for x in cases],41.352095147,45.921142928),
            ([x['metrics']['matched_positive_mechanical_input_work_J'] for x in cases],10.726975466,12.843249523),
            ([x['mesh_reference']['output_torque_triangle_Nm'] for x in cases],18.883209913,18.947082137),
        )
        for vals,lo,hi in fixed:
            self.assertAlmostEqual(min(vals),lo,places=7)
            self.assertAlmostEqual(max(vals),hi,places=7)
        self.assertAlmostEqual(max(x['wheel_stock']['removed_stock_mass_kg'] for x in cases),.870307499937,places=10)
        self.assertAlmostEqual(min(x['wheel_stock']['radial_web_span_mm'] for x in cases),.125,places=10)
        profile=r['profiles'][0];rank=profile['ranking'];obj=profile['profile']['objectives']
        self.assertEqual(rank['eligible_count'],432);self.assertFalse(rank['release_authority'])
        cases=r['cases']
        def dom(a,b):
            dif=[(a['metrics'][k]-b['metrics'][k])*(1 if v=='min' else -1) for k,v in obj.items()]
            return max(dif)<=0 and min(dif)<0
        w={a['id']:sorted(b['id'] for b in cases if dom(b,a)) for a in cases}
        self.assertEqual(rank['conditional_front_ids'],sorted(k for k,v in w.items() if not v))
        self.assertEqual(rank['dominated_by'],{k:v for k,v in w.items() if v})

if __name__=='__main__':unittest.main()
)
            for row,(ri,ro,th) in zip(s['annuli'],((a,h,b),(h,r0,t),(r0,z,b))):
                self.assertEqual((row['ri_mm'],row['ro_mm'],row['thickness_mm']),(ri,ro,th))
                M=math.pi*(ro**2-ri**2)*th*7850e-9
                self.assertAlmostEqual(row['mass_kg'],M,places=12)
                self.assertAlmostEqual(row['polar_inertia_kgm2'],M*(ri**2+ro**2)/2e6,places=12)
            # Independent subtraction of removed mid-annulus slabs.
            dm=math.pi*(r0**2-h**2)*(b-t)*7850e-9
            dJ=dm*(r0**2+h**2)/2e6
            self.assertAlmostEqual(s['mass_kg'],wheel['blank_mass_kg']-dm,places=12)
            self.assertAlmostEqual(s['removed_stock_mass_kg'],dm,places=12)
            self.assertAlmostEqual(s['polar_inertia_kgm2'],wheel['blank_polar_inertia_kgm2']-dJ,places=12)
            C=1e9/(4*math.pi*G)*((1/a**2-1/z**2)/b+(1/h**2-1/r0**2)*(1/t-1/b))
            self.assertAlmostEqual(1/s['ideal_axisymmetric_wheel_stiffness_Nm_rad'],C,places=15)
            self.assertIsNone(s['actual_wheel_stiffness'])
            before={(r['owner'],r['name']):r for r in c['mass_ledger']};after={(r['owner'],r['name']):r for r in x['mass_ledger']}
            self.assertEqual(set(before),set(after));self.assertEqual(len(after),len(x['mass_ledger']))
            target=('fore','spur_wheel_blank')
            for k in set(before)-{target}:self.assertEqual(before[k],after[k])
            self.assertAlmostEqual(after[target]['mass_kg'],s['mass_kg'],places=12)
            self.assertAlmostEqual(after[target]['I_com_kgm2'],s['polar_inertia_kgm2'],places=12)
            for owner,field in (('upper','upper_mass_com_I'),('fore','fore_mass_com_I')):
                rr=[q for q in after.values() if q['owner']==owner];M=sum(q['mass_kg'] for q in rr);X=sum(q['mass_kg']*q['x_m'] for q in rr)/M
                I=sum(q['I_com_kgm2']+q['mass_kg']*(q['x_m']**2+q.get('y_m',0.)**2) for q in rr)-M*X*X
                for v,e in zip(x[field],(M,X,I)):self.assertAlmostEqual(v,e,places=12)
            m=x['metrics'];self.assertAlmostEqual(m['moving_allocation_kg'],c['metrics']['moving_allocation_kg']-dm,places=12)
            self.assertEqual(x['reused_control'],b==t);self.assertEqual((x['cycle_count'],x['stop_count']),(72,192))
            if b==t:
                for k in ('motor_peak_utilization','matched_motor_rms_utilization','motor_stop_triangle_utilization','shoulder_stop_triangle_Nm','matched_positive_mechanical_input_work_J'):
                    self.assertAlmostEqual(m[k],c['metrics'][k],places=12)
            o=obs[c['motor_id']]
            self.assertEqual(m['motor_peak_utilization'],x['normal_peak_witness']['motor_peak_shaft_Nm']/o['peak_torque_Nm'])
            self.assertEqual(m['matched_motor_rms_utilization'],x['matched_rms_witness']['motor_rms_shaft_Nm']/o['rated_torque_Nm'])
            self.assertEqual(m['motor_stop_triangle_utilization'],x['stop_motor_witness']['motor_shaft_triangle_Nm']/o['peak_torque_Nm'])
            q=x['mesh_reference'];T=x['stop_mesh_witness']['transmitted_output_torque_triangle_Nm']
            self.assertEqual(q['output_torque_triangle_Nm'],T)
            rp=pin['pitch_radius_mm'];rw=wheel['pitch_radius_mm'];Ft=1000*T/rw;Fn=Ft/math.cos(alpha)
            self.assertAlmostEqual(q['transverse_tangential_force_N'],Ft)
            self.assertAlmostEqual(q['transverse_separating_force_N'],Ft*math.tan(alpha))
            self.assertAlmostEqual(q['normal_force_N'],Fn)
            lengths=[math.sqrt(v['outer_radius_mm']**2-(v['pitch_radius_mm']*math.cos(alpha))**2) for v in (pin,wheel)]
            eps=(sum(lengths)-(rp+rw)*math.sin(alpha))/(math.pi*1.5*math.cos(alpha))
            self.assertAlmostEqual(q['standard_contact_ratio_reference'],eps)
            self.assertTrue(q['ideal_unshifted_no_base_circle_interference_reference'])
            for k,v in (('pinion',pin),('wheel',wheel)):
                self.assertAlmostEqual(q[k+'_lewis_nominal_bending_MPa'],Ft/(math.pi*1.5*b*(.154-.912/v['teeth'])))
            # Hertz pressure in equivalent closed form.
            rho=rp*rw*math.sin(alpha)/(rp+rw);E=210000/(2*(1-.3**2))
            self.assertAlmostEqual(q['pitch_point_hertz_pressure_MPa'],math.sqrt(Fn*E/(math.pi*b*rho)))
            self.assertAlmostEqual(q['pitch_point_contact_half_width_mm'],2*Fn/(math.pi*b*q['pitch_point_hertz_pressure_MPa']))
            for v,L in zip(q['shaft_sensitivities'],(10.,20.)):
                self.assertEqual(v['assumed_overhang_mm'],L)
                self.assertAlmostEqual(v['nominal_bending_MPa'],32*Fn*L/(math.pi*12**3))
                self.assertAlmostEqual(v['nominal_torsional_shear_MPa'],16*Ft*rp/(math.pi*12**3))
                self.assertAlmostEqual(v['ideal_tip_deflection_mm'],64*Fn*L**3/(3*210000*math.pi*12**4))
            ax=x['axial_reference'];self.assertAlmostEqual(ax['projected_radial_overlap_mm'],g['motor_outer_diameter_mm']/2-13.5)
            self.assertEqual(ax['gear_axial_interval_mm'],[-b/2,b/2])
            self.assertAlmostEqual(ax['motor_axial_interval_mm'][1],-b/2-2)
            self.assertAlmostEqual(ax['combined_axial_span_mm'],b+2+g['motor_axial_reference_mm'])
            self.assertIsNone(ax['actual_assembly_clearance']);self.assertIsNone(q['actual_tooth_capacity'])
            self.assertFalse(x['actual_qualified']);self.assertIsNone(x['actual_complete_BOM']);self.assertIsNone(x['actual_complete_cost_JPY'])
            groups.setdefault(x['parent_case_id'],[]).append(x)
        for k,rr in groups.items():
            rr.sort(key=lambda x:x['wheel_stock']['web_thickness_mm'])
            for a,b in zip(rr,rr[1:]):
                self.assertLess(a['metrics']['moving_allocation_kg'],b['metrics']['moving_allocation_kg'])
                self.assertLess(a['metrics']['ideal_axisymmetric_wheel_stiffness_Nm_rad'],b['metrics']['ideal_axisymmetric_wheel_stiffness_Nm_rad'])
        profile=r['profiles'][0];rank=profile['ranking'];obj=profile['profile']['objectives']
        self.assertEqual(rank['eligible_count'],432);self.assertFalse(rank['release_authority'])
        cases=r['cases']
        def dom(a,b):
            dif=[(a['metrics'][k]-b['metrics'][k])*(1 if v=='min' else -1) for k,v in obj.items()]
            return max(dif)<=0 and min(dif)<0
        w={a['id']:sorted(b['id'] for b in cases if dom(b,a)) for a in cases}
        self.assertEqual(rank['conditional_front_ids'],sorted(k for k,v in w.items() if not v))
        self.assertEqual(rank['dominated_by'],{k:v for k,v in w.items() if v})

if __name__=='__main__':unittest.main()
