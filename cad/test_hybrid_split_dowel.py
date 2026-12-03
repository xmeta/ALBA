import math
import unittest
import numpy as np
from envelope import ROOT
from transmission_evidence_ledger import read_json
from hybrid_split_dowel import split_disk,demand

class HybridSplitDowelTests(unittest.TestCase):
    def test_split(self):
        # Independent Cartesian slices, split where the two circles cross.
        nodes,weights=np.polynomial.legendre.leggauss(128)
        for R in (20.5,23.):
            for r in (1.,1.5):
                xc=R-r*r/(2*R);A=J=0.
                for a,b,source in ((R-r,xc,'pin'),(xc,R,'carrier')):
                    u=(nodes+1)*math.pi/2
                    x=a+(b-a)*(1-np.cos(u))/2
                    dx=(b-a)*np.sin(u)*math.pi/4
                    y=np.sqrt(np.maximum(0.,r*r-(x-R)**2 if source=='pin' else R*R-x*x))
                    A+=float(np.sum(weights*2*y*dx))
                    J+=float(np.sum(weights*(2*x*x*y+2*y**3/3)*dx))
                s=split_disk(R,r)
                self.assertAlmostEqual(s['inner_area_mm2'],A,places=9)
                self.assertAlmostEqual(s['inner_origin_polar_mm4'],J,places=7)
                self.assertAlmostEqual(s['inner_area_mm2']+s['outer_area_mm2'],math.pi*r*r,places=12)
                self.assertAlmostEqual(s['inner_origin_polar_mm4']+s['outer_origin_polar_mm4'],math.pi*r*r*(R*R+r*r/2),places=10)
        for R,r in ((0.,1.),(1.,1.),(20.,0.),(20.,float('nan')),(True,.5)):
            with self.assertRaises(ValueError):split_disk(R,r)

    def test_report(self):
        load=lambda n:read_json(ROOT/'results'/n)
        r=load('cad_hybrid_split_dowel.json')
        web=load('cad_webbed_spur_reference.json');offset=load('cad_positive_offset_spur.json')
        supported=load('cad_supported_spur_allocation.json');mono=load('cad_monolithic_output_reference.json')
        parent=load('cad_evidence_mass_tip.json')
        wc={tuple(x['source_identity']):x for x in web['cases']}
        oc={tuple(x['source_identity']):x for x in offset['cases']}
        sc={tuple(x['source_identity']):x for x in supported['candidates']}
        mc={tuple(x['source_identity']):x for x in mono['candidates']}
        pp={(x['case_id'],x['design_id']):x for x in parent['cases'] if x['scenario']=='G_tip_compact'}
        self.assertEqual((r['candidate_count'],r['stop_count'],r['linked_support_reference_count']),(1728,331776,13824))
        self.assertEqual(len(r['candidates']),1728)
        self.assertEqual({tuple(x['source_identity']) for x in r['candidates']},{(*k,d,n) for k in wc for d in (2.,3.) for n in (4,6)})
        self.assertEqual(r['physical_gates'],'OPEN');self.assertFalse(r['hardware_motion_authorized']);self.assertFalse(r['mass_reference_is_exclusion'])
        self.assertEqual(r['actual_qualified_ids'],[])
        for x in r['candidates']:
            k=tuple(x['source_identity']);d,n=k[-2:];w=wc[k[:-2]];p=oc[(*k[:-2],22.)];g=w['geometry'];z=x['geometry']
            self.assertEqual(x['parent_web_id'],w['id']);self.assertEqual(x['baseline_offset_id'],p['id'])
            self.assertEqual(x['monolithic_reference_ids'],[mc[(*k[:-2],mat)]['id'] for mat in ('steel_reference','aluminum_reference')])
            self.assertEqual(x['upper_mass_com_I'],p['upper_mass_com_I'])
            R=g['wheel']['bore_radius_mm'];b=g['wheel']['face_width_mm'];rad=d/2
            self.assertEqual((z['dowel_diameter_mm'],z['dowel_count'],z['pitch_circle_radius_mm']),(d,n,R))
            self.assertEqual(z['axial_interval_mm'],[48-b/2,48+b/2])
            self.assertEqual(len(z['pin_centers_xy_mm']),n)
            for i,(a,c) in enumerate(z['pin_centers_xy_mm']):
                self.assertAlmostEqual(a,R*math.cos(2*math.pi*i/n));self.assertAlmostEqual(c,R*math.sin(2*math.pi*i/n))
            self.assertAlmostEqual(z['inner_carrier_radial_ligament_mm'],2.5-rad)
            self.assertAlmostEqual(z['outer_wheel_hub_radial_ligament_mm'],2-rad)
            self.assertAlmostEqual(z['circumferential_chord_ligament_mm'],2*R*math.sin(math.pi/n)-d)
            self.assertTrue(z['nominal_hole_volume_within_parent_stock'])
            self.assertIsNone(z['actual_axial_retention']);self.assertIsNone(z['actual_drill_access'])
            s=z['split_disk']
            # Analytic two-circle overlap area (carrier circle and dowel).
            A=R*R*math.acos(1-rad*rad/(2*R*R))+rad*rad*math.acos(rad/(2*R))-rad*math.sqrt(4*R*R-rad*rad)/2
            self.assertAlmostEqual(s['inner_area_mm2'],A,places=9)
            self.assertAlmostEqual(s['total_area_mm2'],math.pi*rad**2,places=12)
            self.assertAlmostEqual(s['total_origin_polar_mm4'],math.pi*rad**2*(R*R+rad**2/2),places=10)
            removed={a['name']:a for a in x['removed_stock']}
            self.assertEqual(set(removed),{'positive_fore_extension','spur_wheel_blank'})
            for name,side,rho in (('positive_fore_extension','inner',2810.),('spur_wheel_blank','outer',7850.)):
                a=removed[name]
                self.assertAlmostEqual(a['removed_mass_kg'],n*b*rho*s[side+'_area_mm2']*1e-9,places=12)
                self.assertAlmostEqual(a['removed_origin_inertia_kgm2'],n*b*rho*s[side+'_origin_polar_mm4']*1e-15,places=12)
            pin=x['added_pin_stock'];self.assertEqual((pin['owner'],pin['x_m'],pin['y_m']),('fore',0.,0.))
            self.assertAlmostEqual(pin['mass_kg'],n*b*7850*math.pi*rad**2*1e-9,places=12)
            self.assertAlmostEqual(pin['I_com_kgm2'],pin['mass_kg']*(R*R+rad**2/2)*1e-6,places=12)
            delta=n*b*(7850-2810)*A*1e-9
            dJ=n*b*(7850-2810)*s['inner_origin_polar_mm4']*1e-15
            mf,cf,If=p['fore_mass_com_I'];M=mf+delta;C=mf*cf/M;I=If+mf*cf**2+dJ-M*C*C
            for a,v in zip(x['fore_mass_com_I'],(M,C,I)):self.assertAlmostEqual(a,v,places=12)
            metrics=x['metrics'];self.assertAlmostEqual(metrics['updated_fore_allocation_kg'],M,places=12)
            self.assertAlmostEqual(metrics['added_net_dowel_mass_kg'],delta,places=12)
            self.assertEqual(metrics['minimum_radial_ligament_mm'],2-rad)
            vals=[]
            for st in pp[k[:2]]['stops']:
                v=st['bounds']['absolute_speed_box_rad_s'];a=st['bounds']['absolute_acceleration_box_rad_s2'];mt=st['payload_kg']+.15
                D=M*C+mt*.2
                vals.append((I+M*C*C+mt*.2**2)*a[1]+.24*D*math.hypot(a[0],v[0]**2)+9.81*D+1)
            T=max(vals)
            self.assertEqual(x['stop_count'],192)
            self.assertAlmostEqual(metrics['transmitted_output_torque_triangle_Nm'],T,places=10)
            self.assertAlmostEqual(x['stop_mesh_witness']['transmitted_output_torque_triangle_Nm'],T,places=10)
            loadref=x['dowel_load_reference'];self.assertEqual(loadref['friction_credit_Nm'],0.)
            self.assertEqual([a['scenario'] for a in loadref['scenarios']],['equal_share','single_pin'])
            for a,count in zip(loadref['scenarios'],(n,1)):
                F=1000*T/(R*count)
                self.assertEqual(a['assumed_engaged_pins'],count)
                self.assertAlmostEqual(a['tangential_force_per_engaged_pin_N'],F)
                self.assertAlmostEqual(a['nominal_longitudinal_shear_reference_MPa'],F/(d*b))
                self.assertAlmostEqual(a['nominal_projected_half_pin_bearing_reference_MPa'],2*F/(d*b))
            self.assertAlmostEqual(metrics['equal_share_projected_bearing_reference_MPa'],2*1000*T/(R*n*d*b))
            self.assertAlmostEqual(metrics['single_pin_projected_bearing_reference_MPa'],2*1000*T/(R*d*b))
            rp=g['pinion']['pitch_radius_mm'];rw=g['wheel']['pitch_radius_mm'];alpha=math.pi/9
            F=1000*T/(rw*math.cos(alpha));rho=rp*rw*math.sin(alpha)/(rp+rw)
            self.assertAlmostEqual(metrics['pitch_point_hertz_pressure_MPa'],math.sqrt(F*210000/(2*(1-.3**2)*math.pi*b*rho)))
            self.assertEqual(len(x['linked_support_sensitivities']),8)
            self.assertEqual({tuple(a['source_identity']) for a in x['linked_support_sensitivities']},{(*k[:-2],gap,OD,f) for gap in (22.,30.) for OD in (32.,36.) for f in (.25,.75)})
            for a in x['linked_support_sensitivities']:
                v=sc[tuple(a['source_identity'])]
                self.assertEqual(a['parent_candidate_id'],v['id']);self.assertAlmostEqual(a['arithmetic_partial_mass_kg'],v['metrics']['moving_allocation_kg']+delta,places=12)
            self.assertIsNone(loadref['actual_joint_capacity']);self.assertIsNone(loadref['actual_joint_stiffness'])
            self.assertFalse(x['actual_qualified']);self.assertIsNone(x['actual_connected_torque_path']);self.assertIsNone(x['actual_installed_mass_kg'])
        p=r['profiles'][0];rank=p['ranking'];obj=p['profile']['objectives']
        self.assertEqual(obj,{**{f:'min' for f in ('updated_fore_allocation_kg','transmitted_output_torque_triangle_Nm','pitch_point_hertz_pressure_MPa','equal_share_projected_bearing_reference_MPa','single_pin_projected_bearing_reference_MPa')},'minimum_radial_ligament_mm':'max'})
        self.assertEqual(rank['eligible_count'],1728);self.assertFalse(rank['release_authority'])
        ids=[x['id'] for x in r['candidates']];self.assertEqual(len(set(ids)),1728)
        A=np.array([[x['metrics'][f]*(1 if d=='min' else -1) for f,d in obj.items()] for x in r['candidates']])
        w={}
        for i,k in enumerate(ids):
            mask=np.all(A<=A[i],axis=1)&np.any(A<A[i],axis=1)
            ws=sorted(j for j,keep in zip(ids,mask) if keep)
            if ws:w[k]=ws
        self.assertEqual(rank['conditional_front_ids'],sorted(set(ids)-set(w)))
        self.assertEqual(rank['dominated_by'],w)

if __name__=='__main__':unittest.main()
