import math
import unittest
from envelope import ROOT,load_model
from evidence_contract import _compare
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
        for x in r['cases']:
            k=x['design_key'];L=k['overlap_mm'];B=k['bore_radius_mm'];old=hs[k['parent_case_id']]
            c=ls[k['parent_case_id']];parent=parents[c['design_key']['parent_case_id']]
            n=68 if parent['adapter_mode']=='through_bore' else 70
            pairs=x['pad_external_checks'];self.assertEqual(len(pairs),n)
            self.assertEqual(len({tuple(y['pair']) for y in pairs}),n)
            total+=n
            self.assertAlmostEqual(x['minimum_pad_lower_mm'],6.090671485,places=8)
            self.assertEqual(x['pad_unproven_pairs'],[])
            self.assertFalse(x['actual_qualified']);self.assertIsNone(x['actual_material_allowables'])
            s=x['insert_section'];self.assertAlmostEqual(s['minimum_area_mm2'],math.pi*(7.8**2-B**2))
            self.assertAlmostEqual(s['minimum_bending_I_mm4'],math.pi*(7.8**4-B**4)/4)
            self.assertAlmostEqual(s['pure_torsion_compliance_ratio'],(5+(L-5)/(1-(B/7.8)**4))/L)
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
                F,Q=oracle(1.875*math.pi/3/T,10/math.sqrt(3)*math.pi/3/T**2)
                self.assertAlmostEqual(b['updated_full_distal_force_box_N'],F);self.assertAlmostEqual(b['updated_full_distal_torque_box_Nm'],Q)
                check_demand(F,Q,b['demand']);normal+=1
                self.assertEqual(set(b['signed_full_body_benchmark_samples']),{'corotation','counterrotation','shoulder_only','forearm_only'})
                for v in b['signed_full_body_benchmark_samples'].values():
                    self.assertEqual(v['sample_count'],1001);self.assertLessEqual(v['sampled_force_peak_N'],F+1e-8)
                    for lo,hi in v['conditional_axial_plug_ranges_N']:self.assertLessEqual(max(abs(lo),abs(hi)),b['demand']['conditional_plug_axial_force_bound_N']+1e-8)
                for stop in b['hypothetical_configured_speed_linear_stops']:
                    v=4*math.pi;sf,sq=oracle(v,v/stop['duration_s'])
                    self.assertAlmostEqual(stop['ideal_full_distal_force_box_N'],sf)
                    self.assertAlmostEqual(stop['ideal_full_distal_torque_box_Nm'],sq)
                    check_demand(sf,sq,stop['demand']);stops+=1
                    self.assertIsNone(stop['actual_stop_or_fault_envelope'])
                    self.assertEqual(len(stop['independent_reaction_projections']),2)
        self.assertEqual((total,normal,stops),(6624,192,576))
        bad=copy.deepcopy(low);bad['cases'][0]['mass_kg']+=1
        with self.assertRaises(ValueError):report(bad,h,ax,web,seed,load_model(ROOT/'config/nominal.toml'))

if __name__=='__main__':unittest.main()
