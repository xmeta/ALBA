import math
import unittest
from envelope import ROOT
from transmission_evidence_ledger import read_json
from monolithic_output_reference import replace_stock

class MonolithicOutputReferenceTests(unittest.TestCase):
    def test_report(self):
        load=lambda n:read_json(ROOT/'results'/n)
        r=load('cad_monolithic_output_reference.json')
        offset=load('cad_positive_offset_spur.json');web=load('cad_webbed_spur_reference.json')
        supported=load('cad_supported_spur_allocation.json');parent=load('cad_evidence_mass_tip.json')
        integrated=load('cad_integrated_link_allocations.json')
        oc={tuple(x['source_identity']):x for x in offset['cases']}
        wc={tuple(x['source_identity']):x for x in web['cases']}
        sc={tuple(x['source_identity']):x for x in supported['candidates']}
        pp={(x['case_id'],x['design_id']):x for x in parent['cases'] if x['scenario']=='G_tip_compact'}
        gs={(x['case_id'],x['design_id']):x for x in integrated['cases'] if x['architecture']=='cross' and x['design_id']!='control'}
        self.assertEqual((r['candidate_count'],r['stop_count'],r['linked_support_reference_count']),(864,165888,6912))
        self.assertEqual(len(r['candidates']),864)
        self.assertEqual({tuple(x['source_identity']) for x in r['candidates']},{(*k,mat) for k in wc for mat in ('steel_reference','aluminum_reference')})
        self.assertEqual(r['physical_gates'],'OPEN');self.assertFalse(r['hardware_motion_authorized']);self.assertFalse(r['mass_reference_is_exclusion'])
        self.assertEqual(r['actual_qualified_ids'],[])
        names={'rotor_extension':2810.,'additional_fore_adapter_extension':2810.,'fore_bridge':2810.,'positive_fore_extension':2810.,'spur_wheel_blank':7850.}
        materials={'steel_reference':(7850.,210000.,.30),'aluminum_reference':(2810.,70000.,.33)}
        by={}
        for x in r['candidates']:
            k=tuple(x['source_identity']);mat=k[-1];rho,E,nu=materials[mat];p=oc[(*k[:-1],22.)];w=wc[k[:-1]];g=w['geometry']
            self.assertEqual(x['baseline_offset_id'],p['id']);self.assertEqual(x['parent_web_id'],w['id']);self.assertEqual(x['material'],mat)
            self.assertEqual(x['upper_mass_com_I'],p['upper_mass_com_I'])
            change={a['name']:a for a in x['changed_rows']};self.assertEqual(len(change),5);self.assertEqual(set(change),set(names))
            M=X=I=delta=stock=0.
            for a in p['mass_ledger']:
                if a['owner']!='fore':continue
                scale=rho/names[a['name']] if a['name'] in names else 1.
                mass=a['mass_kg']*scale;inertia=a['I_com_kgm2']*scale
                M+=mass;X+=mass*a['x_m'];I+=inertia+mass*(a['x_m']**2+a.get('y_m',0.)**2)
                if a['name'] in names:
                    z=change[a['name']];delta+=mass-a['mass_kg'];stock+=mass
                    self.assertEqual(z['old_density_kg_m3'],names[a['name']])
                    self.assertEqual(z['old_mass_kg'],a['mass_kg']);self.assertEqual(z['old_I_com_kgm2'],a['I_com_kgm2'])
                    self.assertAlmostEqual(z['new_mass_kg'],mass,places=12)
                    self.assertAlmostEqual(z['new_I_com_kgm2'],inertia,places=12)
            C=X/M;Ic=I-M*C*C
            for v,e in zip(x['fore_mass_com_I'],(M,C,Ic)):self.assertAlmostEqual(v,e,places=12)
            z=x['metrics'];self.assertAlmostEqual(z['output_stock_mass_kg'],stock,places=12)
            self.assertAlmostEqual(z['updated_fore_allocation_kg'],M,places=12)
            self.assertAlmostEqual(x['net_material_mass_change_kg'],delta,places=12)
            self.assertEqual(len(x['linked_support_sensitivities']),8)
            self.assertEqual({tuple(a['source_identity']) for a in x['linked_support_sensitivities']},{(*k[:-1],gap,OD,f) for gap in (22.,30.) for OD in (32.,36.) for f in (.25,.75)})
            for a in x['linked_support_sensitivities']:
                b=sc[tuple(a['source_identity'])]
                self.assertEqual(a['parent_candidate_id'],b['id'])
                self.assertAlmostEqual(a['arithmetic_partial_mass_kg'],b['metrics']['moving_allocation_kg']+delta,places=12)
            geo=x['geometry'];terminal=gs[k[:2]]['geometry']['terminal_new'];ri=terminal['ri'];ro=terminal['ro'];b=k[4]
            self.assertEqual((geo['ri_mm'],geo['ro_mm']),(ri,ro));self.assertEqual(geo['terminal_interval_mm'],[terminal['z0'],33.])
            self.assertEqual(geo['bridge_interval_mm'],[33.,39.]);self.assertEqual(geo['extension_interval_mm'],[39.,48+b/2])
            self.assertEqual(geo['wheel_interval_mm'],[48-b/2,48+b/2])
            A=math.pi*(ro**2-ri**2);J=math.pi*(ro**4-ri**4)/2
            self.assertAlmostEqual(geo['area_mm2'],A);self.assertAlmostEqual(geo['polar_section_mm4'],J)
            self.assertAlmostEqual(geo['terminal_to_bridge_face_mm2'],A);self.assertAlmostEqual(geo['bridge_to_extension_face_mm2'],A)
            self.assertAlmostEqual(geo['wheel_to_extension_radial_interface_mm2'],2*math.pi*ro*b)
            T=[]
            for st in pp[k[:2]]['stops']:
                v=st['bounds']['absolute_speed_box_rad_s'];a=st['bounds']['absolute_acceleration_box_rad_s2'];mt=st['payload_kg']+.15
                D=M*C+mt*.2
                T.append((Ic+M*C*C+mt*.2**2)*a[1]+.24*D*math.hypot(a[0],v[0]**2)+9.81*D+1)
            torque=max(T)
            self.assertEqual(x['stop_count'],192)
            self.assertAlmostEqual(z['transmitted_output_torque_triangle_Nm'],torque,places=10)
            self.assertAlmostEqual(x['stop_mesh_witness']['transmitted_output_torque_triangle_Nm'],torque,places=10)
            self.assertEqual(len(x['stop_results_sha256']),64)
            s=x['section_reference'];self.assertEqual(s['material_density_kg_m3'],rho);self.assertEqual(s['assumed_E_MPa'],E);self.assertEqual(s['assumed_poisson_ratio'],nu)
            K=E/(2*(1+nu))*J/(1000*(33-terminal['z0']+48+b/2-39))
            self.assertAlmostEqual(s['tube_segments_only_torsional_stiffness_Nm_rad'],K)
            self.assertAlmostEqual(s['tube_segments_only_twist_deg'],180/math.pi*torque/K)
            F=1000*torque/(g['wheel']['pitch_radius_mm']*math.cos(math.pi/9));stress=[]
            for sec,at in zip(s['sections'],(terminal['z0'],39.)):
                self.assertEqual(sec['section_z_mm'],at)
                bend=2*F*(48-at)*ro/J;shear=1000*torque*ro/J
                self.assertAlmostEqual(sec['nominal_outer_fiber_bending_MPa'],bend)
                self.assertAlmostEqual(sec['nominal_outer_fiber_torsional_shear_MPa'],shear)
                vm=math.sqrt(bend**2+3*shear**2);stress.append(vm)
                self.assertAlmostEqual(sec['nominal_combined_von_mises_MPa'],vm)
            self.assertAlmostEqual(z['nominal_max_section_von_mises_MPa'],max(stress))
            rp=g['pinion']['pitch_radius_mm'];rw=g['wheel']['pitch_radius_mm'];R=rp*rw*math.sin(math.pi/9)/(rp+rw)
            pressure=math.sqrt(F/(math.pi*b*R*((1-.3**2)/210000+(1-nu**2)/E)))
            self.assertAlmostEqual(z['mixed_material_pitch_point_hertz_pressure_MPa'],pressure)
            self.assertAlmostEqual(z['tube_segments_only_torsional_stiffness_Nm_rad'],K)
            self.assertFalse(x['actual_qualified']);self.assertIsNone(x['actual_joint_capacity']);self.assertIsNone(x['actual_installed_mass_kg'])
            self.assertIsNone(s['actual_tooth_capacity']);self.assertIsNone(geo['actual_manufacturable_union'])
            by[k]=x
        for k in wc:
            a=by[(*k,'steel_reference')];b=by[(*k,'aluminum_reference')]
            self.assertGreater(a['metrics']['output_stock_mass_kg'],b['metrics']['output_stock_mass_kg'])
            self.assertGreater(a['metrics']['tube_segments_only_torsional_stiffness_Nm_rad'],b['metrics']['tube_segments_only_torsional_stiffness_Nm_rad'])
        fixed={
            'steel_reference':((.292045971808,1.571468020279),(.457248563074,1.742797968486),(18.899417302047,18.964644860115),(5.642678019,11.867588116),(221667.257713,335823.503567),(480.326483482,1095.438936556)),
            'aluminum_reference':((.104541296915,.562525495157),(.269743888181,.733855443364),(18.882751181706,18.906168181357),(5.633565053,11.856824321),(72222.414794,109416.179107),(342.009354314,780.325776805)),
        }
        for mat,ext in fixed.items():
            cohort=[x for k,x in by.items() if k[-1]==mat]
            for key,(lo,hi) in zip(('output_stock_mass_kg','updated_fore_allocation_kg','transmitted_output_torque_triangle_Nm','nominal_max_section_von_mises_MPa','tube_segments_only_torsional_stiffness_Nm_rad','mixed_material_pitch_point_hertz_pressure_MPa'),ext):
                v=[x['metrics'][key] for x in cohort]
                self.assertAlmostEqual(min(v),lo,places=5)
                self.assertAlmostEqual(max(v),hi,places=5)
        for mat,p in zip(materials,r['profiles']):
            cases=[x for k,x in by.items() if k[-1]==mat];obj=p['profile']['objectives'];rank=p['ranking']
            self.assertEqual(rank['eligible_count'],432);self.assertFalse(rank['release_authority'])
            def dom(a,b):
                diff=[(a['metrics'][f]-b['metrics'][f])*(1 if d=='min' else -1) for f,d in obj.items()]
                return max(diff)<=0 and min(diff)<0
            witnesses={a['id']:sorted(b['id'] for b in cases if dom(b,a)) for a in cases}
            self.assertEqual(rank['conditional_front_ids'],sorted(k for k,v in witnesses.items() if not v))
            self.assertEqual(rank['dominated_by'],{k:v for k,v in witnesses.items() if v})

if __name__=='__main__':unittest.main()
