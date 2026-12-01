import math
import numpy as np
import unittest
from envelope import ROOT,load_model
import copy
from transmission_evidence_ledger import read_json
from fore_insert_trade import pads,inserts,demand,section_properties,report

class InsertTests(unittest.TestCase):
    def test_pad_partition(self):
        full,added=pads([-18,48,-20,20,31,37])
        volume=2*(6*18*18-6*14*6)
        self.assertAlmostEqual(sum(x['mass_kg'] for x in added),volume*2810e-9)
        self.assertEqual(len(full),2);self.assertEqual(len(added),6)
        self.assertAlmostEqual(sum(x['mass_kg']*x['y_m'] for x in added),0)
    def test_insert_and_demand(self):
        for L in (20.,30.,40.):
            self.assertAlmostEqual(sum(x['mass_kg'] for x in inserts(L)),
                2*math.pi*L*(7.8**2*2810+(8**2-7.8**2)*1200)*1e-9)
            v=demand(100.,20.,L)
            self.assertAlmostEqual(v['section_moment_triangle_bound_Nm'],24.8)
            self.assertAlmostEqual(v['conditional_plug_axial_force_bound_N'],50+24800/30)
            self.assertAlmostEqual(v['conditional_uniform_axial_bond_shear_MPa'],(50+24800/30)/(2*math.pi*7.8*L))
    def test_report(self):
        load=lambda n:read_json(ROOT/'results'/n)
        r=load('cad_fore_insert_trade.json');low=load('cad_low_overhang_interfaces.json')
        h=load('cad_domestic_stock_handoff.json');web=load('cad_elbow_web_relocation.json')
        ax=load('cad_domestic_axial_trade.json');seed=load('cad_integrated_elbow.json')
        hs={x['case_id']:x for x in h['cases']};parents={x['case_id']:x for x in web['cases']}
        ls={x['case_id']:x for x in low['cases'] if parents[x['design_key']['parent_case_id']]['design_key']['mode']=='positive'}
        self.assertEqual(len(ls),8);self.assertEqual(len(r['cases']),96)
        self.assertEqual(len({x['case_id'] for x in r['cases']}),96)
        self.assertEqual({(x['design_key']['parent_case_id'],x['design_key']['overlap_mm'],x['design_key']['bore_radius_mm']) for x in r['cases']},
            {(k,L,B) for k in ls for L in (20.,30.,40.) for B in (0.,4.5,5.5,6.5)})
        self.assertEqual(r['actual_qualified_ids'],[])
        total=normal=stops=0
        seeds={x['concept_id']:x for x in seed['candidates']}
        for x in r['cases']:
            k=x['design_key'];L=k['overlap_mm'];B=k['bore_radius_mm'];old=hs[k['parent_case_id']]
            c=ls[k['parent_case_id']];parent=parents[c['design_key']['parent_case_id']]
            n=68 if parent['adapter_mode']=='through_bore' else 70
            pairs=x['pad_external_checks'];self.assertEqual(len(pairs),n)
            self.assertEqual(len({tuple(y['pair']) for y in pairs}),n)
            expected_targets={a['name'] for a in c['dimensioned_stock']['annular_stations']+[c['dimensioned_stock']['belt_wrap']]}
            expected_targets|={'primary1_'+p for p in ('input','output','span-1','span1')}|{'primary2_'+p for p in ('input','output','span-1','span1')}|{'motor1','motor2','remote_shoulder_flange','remote_span-1','remote_span1','upper-1','upper1'}
            expected_targets|={b['name'] for b in seeds[old['parent_concept_id']]['attachment_boxes'] if b['name']!='fore_bridge'}
            self.assertEqual({tuple(y['pair']) for y in pairs},{(p,n) for p in ('pad-1','pad1') for n in expected_targets})
            total+=n
            self.assertAlmostEqual(x['minimum_pad_lower_mm'],6.090671485,places=8)
            self.assertEqual(x['pad_unproven_pairs'],[])
            self.assertFalse(x['actual_qualified']);self.assertIsNone(x['actual_material_allowables'])
            s=x['insert_section'];self.assertAlmostEqual(s['minimum_area_mm2'],math.pi*(7.8**2-B**2))
            self.assertAlmostEqual(s['minimum_bending_I_mm4'],math.pi*(7.8**4-B**4)/4)
            ar=1-(B/7.8)**2;ir=1-(B/7.8)**4
            self.assertAlmostEqual(s['minimum_polar_J_mm4'],math.pi*(7.8**4-B**4)/2)
            self.assertAlmostEqual(s['area_ratio'],ar);self.assertAlmostEqual(s['bending_I_ratio'],ir);self.assertAlmostEqual(s['polar_J_ratio'],ir)
            self.assertAlmostEqual(s['axial_compliance_ratio'],(5+(L-5)/ar)/L)
            self.assertAlmostEqual(s['pure_moment_bending_compliance_ratio'],(5+(L-5)/ir)/L)
            self.assertAlmostEqual(s['pure_torsion_compliance_ratio'],(5+(L-5)/ir)/L)
            self.assertAlmostEqual(s['wall_mm'],7.8-B);self.assertEqual(s['solid_root_length_mm'],5 if B else L)
            dm=2*(6*18*18-6*14*6)*2810e-9+2*math.pi*(L*7.8**2*2810-(L-5)*B**2*2810+L*(8**2-7.8**2)*1200)*1e-9
            self.assertAlmostEqual(x['added_stock_kg'],dm)
            mass,com,I=old['fore_mass_com_I'];M,C,J=x['fore_mass_com_I']
            # Independent primitive volume and moment formulas for every added row.
            moment=0.;polar=0.;sums=0.
            for v in x['additional_material_rows']:
                if 'box_mm' in v:
                    a,b,d,e,f,g=v['box_mm'];kg=(b-a)*(e-d)*(g-f)*2810e-9
                    cx=(a+b)/2000;cy=(d+e)/2000
                    own=kg*((b-a)**2+(e-d)**2)/12e6
                else:
                    a,b=v['x_interval_mm'];ri,ro=v['ri_mm'],v['ro_mm'];rho=1200 if v['name'].startswith('adhesive') else 2810
                    kg=math.pi*(ro**2-ri**2)*(b-a)*rho*1e-9
                    cx=(a+b)/2000;cy=v['axis_yz_mm'][0]/1000
                    own=kg*((b-a)**2/12+(ri**2+ro**2)/4)/1e6
                self.assertAlmostEqual(v['mass_kg'],kg);self.assertAlmostEqual(v['x_m'],cx);self.assertAlmostEqual(v['I_com_kgm2'],own)
                sums+=kg;moment+=kg*cx;polar+=own+kg*(cx*cx+cy*cy)
            self.assertAlmostEqual(sums,dm);self.assertAlmostEqual(M,mass+dm)
            self.assertAlmostEqual(M*C,mass*com+moment);self.assertAlmostEqual(J+M*C*C,I+mass*com*com+polar)
            self.assertEqual(len(x['ideal_join_inventory']),4)
            names={a['name'] for a in x['additional_material_rows']}
            for join in x['ideal_join_inventory']:
                if 'plug_group_id' in join:
                    self.assertTrue(set(join['plug_primitive_names'])|{join['adhesive_primitive_name']}<=names)
            K=c['ideal_rim_to_bridge_path']['minimum_moment_sum_mm3']
            spacing,root,ro=(10.,22.,8.5) if x['bearing']=='61903-2RS1' else (12.,24.,10.)
            def check_support(rows,F):
                self.assertEqual({z['belt_reaction_hypothesis_N'] for z in rows},{800.,2000.})
                for z in rows:
                    R=z['belt_reaction_hypothesis_N'];p=z['loads'];moment=(root*R+(31+root)*F)/1000
                    self.assertAlmostEqual(p['left_radial_triangle_bound_N'],R/2+(31-spacing)*F/(2*spacing))
                    self.assertAlmostEqual(p['right_radial_triangle_bound_N'],R/2+(31+spacing)*F/(2*spacing))
                    self.assertAlmostEqual(p['root_bending_triangle_bound_Nm'],moment)
                    self.assertAlmostEqual(p['unnotched_root_bending_triangle_bound_MPa'],moment*1000/(math.pi*(ro**4-6**4)/(4*ro)))
            for b in x['benchmarks']:
                p,T=b['payload_kg'],b['T_s'];mt=p+.15
                def oracle(v,a):
                    F=(M+mt)*9.81+((M+mt)*.24+M*C+mt*.2)*math.hypot(a,v*v)
                    Q=(J+M*C*C+mt*.2**2)*a+.24*(M*C+mt*.2)*math.hypot(a,v*v)+9.81*(M*C+mt*.2)
                    return F,Q
                def check_demand(F,Q,d):
                    N=F/2+(Q+.048*F)*1000/30
                    self.assertAlmostEqual(d['conditional_plug_axial_force_bound_N'],N)
                    self.assertAlmostEqual(d['conditional_uniform_axial_bond_shear_MPa'],N/(2*math.pi*7.8*L))
                    self.assertAlmostEqual(d['conditional_plug_axial_normal_stress_MPa'],N/(math.pi*(7.8**2-B**2)))
                    self.assertAlmostEqual(d['conditional_uniform_plug_transverse_shear_MPa'],F/2/(math.pi*(7.8**2-B**2)))
                    self.assertAlmostEqual(d['conditional_point_force_root_bending_MPa'],F/2*L*7.8/(math.pi*7.8**4/4))
                    if B:self.assertAlmostEqual(d['conditional_point_force_hollow_start_bending_MPa'],F/2*(L-5)*7.8/(math.pi*(7.8**4-B**4)/4))
                    else:self.assertIsNone(d['conditional_point_force_hollow_start_bending_MPa'])
                F,Q=oracle(1.875*math.pi/3/T,10/math.sqrt(3)*math.pi/3/T**2)
                self.assertAlmostEqual(b['updated_full_distal_force_box_N'],F);self.assertAlmostEqual(b['updated_full_distal_torque_box_Nm'],Q)
                check_demand(F,Q,b['demand']);normal+=1
                self.assertEqual(set(b['signed_full_body_benchmark_samples']),{'corotation','counterrotation','shoulder_only','forearm_only'})
                self.assertAlmostEqual(b['conditional_full_torque_cut_demand_MPa'],1000*Q/K)
                check_support(b['independent_reaction_projections'],F)
                deltas={'corotation':(1,1),'counterrotation':(1,-1),'shoulder_only':(1,0),'forearm_only':(0,1)}
                for name,v in b['signed_full_body_benchmark_samples'].items():
                    # independent minimum-jerk polynomial and projected force components
                    t=np.linspace(0.,1.,1001);d1,d2=deltas[name];amp=math.pi/3
                    q=amp*(10*t**3-15*t**4+6*t**5);vel=amp*(30*t**2-60*t**3+30*t**4)/T;acc=amp*(60*t-180*t**2+120*t**3)/T**2
                    q1,q2=d1*q,d2*q;w1,w2=d1*vel,d2*vel;a1,a2=d1*acc,d2*acc
                    diff=q1-q2;S=M*C+mt*.2;massall=M+mt
                    fx=-massall*9.81*np.sin(q2)+massall*.24*(w1*w1*np.cos(diff)+a1*np.sin(diff))+S*w2*w2
                    fy=-massall*9.81*np.cos(q2)+massall*.24*(w1*w1*np.sin(diff)-a1*np.cos(diff))-S*a2
                    tau=(J+M*C*C+mt*.2**2)*a2+.24*S*(np.cos(diff)*a1-np.sin(diff)*w1*w1)+9.81*S*np.cos(q2)
                    shift=tau+.048*fy
                    for key,values in [('full_distal_force_local_x_range_N',fx),('full_distal_force_local_y_range_N',fy),('full_distal_torque_range_Nm',tau),('conditional_shifted_moment_range_Nm',shift)]:
                        np.testing.assert_allclose(v[key],[np.min(values),np.max(values)],rtol=1e-10,atol=1e-9)
                    np.testing.assert_allclose(v['conditional_axial_plug_ranges_N'],[[np.min(z),np.max(z)] for z in (-fx/2+shift*1000/30,-fx/2-shift*1000/30)],rtol=1e-10,atol=1e-9)
                    self.assertEqual(v['axial_plug_y_order_mm'],[-15,15])
                    self.assertAlmostEqual(v['sampled_force_peak_N'],float(np.max(np.hypot(fx,fy))))
                    self.assertEqual(v['sample_count'],1001);self.assertLessEqual(v['sampled_force_peak_N'],F+1e-8)
                    for lo,hi in v['conditional_axial_plug_ranges_N']:self.assertLessEqual(max(abs(lo),abs(hi)),b['demand']['conditional_plug_axial_force_bound_N']+1e-8)
                self.assertEqual({z['duration_s'] for z in b['hypothetical_configured_speed_linear_stops']},{.1,.2,.5})
                for stop in b['hypothetical_configured_speed_linear_stops']:
                    v=4*math.pi;sf,sq=oracle(v,v/stop['duration_s'])
                    self.assertAlmostEqual(stop['ideal_full_distal_force_box_N'],sf)
                    self.assertAlmostEqual(stop['ideal_full_distal_torque_box_Nm'],sq)
                    check_demand(sf,sq,stop['demand']);stops+=1
                    self.assertIsNone(stop['actual_stop_or_fault_envelope'])
                    self.assertAlmostEqual(stop['conditional_full_torque_cut_demand_MPa'],1000*sq/K)
                    check_support(stop['independent_reaction_projections'],sf)
        self.assertEqual((total,normal,stops),(6624,192,576))
        bad=copy.deepcopy(low);bad['cases'][0]['mass_kg']+=1
        with self.assertRaises(ValueError):report(bad,h,ax,web,seed,load_model(ROOT/'config/nominal.toml'))

if __name__=='__main__':unittest.main()
