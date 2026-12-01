import copy
import math
import unittest
from envelope import ROOT,load_model,clearance
from domestic_axial_trade import stack_parts,geometry_report
from low_overhang_interfaces import report,row
from evidence_contract import _compare
from elbow_web_relocation import row as annulus
from elbow_drive_interfaces import box_interval,span_interval
from transmission_evidence_ledger import read_json

class HandoffIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h=read_json(ROOT/'results/cad_domestic_stock_handoff.json')
        cls.r=read_json(ROOT/'results/cad_low_overhang_interfaces.json')
        cls.ax=read_json(ROOT/'results/cad_domestic_axial_trade.json')
        cls.distal=read_json(ROOT/'results/cad_elbow_distal_loads.json')
        cls.web=read_json(ROOT/'results/cad_elbow_web_relocation.json')
        cls.seed=read_json(ROOT/'results/cad_integrated_elbow.json')
        cls.m=load_model(ROOT/'config/nominal.toml')

    def test_full_handoff_oracles(self):
        self.assertEqual(len(self.h['cases']),324)
        self.assertEqual(len({x['case_id'] for x in self.h['cases']}),324)
        d={x['parent_case_id']:x for x in self.distal['cases']}
        count=0
        web={x['case_id']:x for x in self.web['cases']}
        for x in self.h['cases']:
            k=x['design_key'];z=k['fore_z_mm'];ext=x['adapter_extension'];dm=ext['added_annular_stock_kg']
            old=d[k['parent_case_id']];mass,c,I=old['fore_mass_com_I'];M,X,J=x['fore_mass_com_I']
            terminal=next(a for a in web[k['parent_case_id']]['stations'] if a['name']==ext['terminal_adapter'])
            oracle=math.pi*(terminal['ro']**2-terminal['ri']**2)*(z-30)*terminal['density']*1e-9
            self.assertAlmostEqual(dm,oracle)
            self.assertAlmostEqual(ext['added_polar_inertia_about_elbow_kgm2'],oracle*(terminal['ro']**2+terminal['ri']**2)/2e6)
            self.assertAlmostEqual(M,mass+dm);self.assertAlmostEqual(M*X,mass*c)
            self.assertAlmostEqual(J+M*X*X,I+mass*c*c+ext['added_polar_inertia_about_elbow_kgm2'])
            self.assertEqual(x['stock_fit']['existing_stock_enclosed'],k['width_mm']!=33)
            self.assertEqual('EXISTING_ELBOW_STOCK_NOT_ENCLOSED' in x['preliminary_exclusion_reasons'],k['width_mm']==33)
            for b in x['benchmarks']:
                p,T=b['payload_kg'],b['T_s'];mt=p+.15
                v=1.875*math.pi/3/T;a=10/math.sqrt(3)*math.pi/3/T**2
                F=(M+mt)*9.81+((M+mt)*.24+M*X+mt*.2)*math.hypot(a,v*v)
                torque=(J+M*X*X+mt*.2**2)*a+.24*(M*X+mt*.2)*math.hypot(a,v*v)+9.81*(M*X+mt*.2)
                self.assertAlmostEqual(b['ideal_distal_force_box_bound_N'],F)
                self.assertAlmostEqual(b['ideal_distal_torque_box_bound_Nm'],torque)
                s,root,ro=(10,22,8.5) if x['bearing']=='61903-2RS1' else (12,24,10)
                for l in b['loads']:
                    R=l['independent_belt_reaction_hypothesis_N'];load=l['conditional_loads']
                    self.assertAlmostEqual(load['left_radial_triangle_bound_N'],R/2+(z-s)*F/(2*s))
                    self.assertAlmostEqual(load['right_radial_triangle_bound_N'],R/2+(z+s)*F/(2*s))
                    moment=(root*R+(z+root)*F)/1000
                    self.assertAlmostEqual(load['root_bending_triangle_bound_Nm'],moment)
                    self.assertAlmostEqual(load['unnotched_root_bending_triangle_bound_MPa'],moment*1000/(math.pi*(ro**4-6**4)/(4*ro)))
                    count+=1
        self.assertEqual(count,1296)
        self.assertEqual(self.h['existing_elbow_stock_enclosed_count'],216)

    def test_low_overhang_handoff(self):
        self.assertEqual(len(self.r['cases']),12)
        ids={x['case_id'] for x in self.h['cases']}
        parents={x['case_id']:x for x in self.web['cases']}
        handoff={x['case_id']:x for x in self.h['cases']}
        seeds={x['concept_id']:x for x in self.seed['candidates']}
        total=separation=external_count=internal_count=external_sep_count=0
        for x in self.r['cases']:
            self.assertIn(x['case_id'],ids)
            self.assertEqual(x['design_key']['fore_z_mm'],31)
            a=x['dimensioned_stock']['extended_adapter'];b=x['dimensioned_stock']['shifted_bridge']['box_mm']
            self.assertEqual(a['z1'],b[4]);self.assertEqual(b[4:],[31,37])
            self.assertEqual(len(x['fore_tube_join_hypotheses']),2)
            self.assertTrue(all(y['bridge_tube_axial_overlap_mm']>0 for y in x['fore_tube_join_hypotheses']))
            rows=x['checks'];self.assertTrue(all(y['lower_bound_mm']>=0 for y in rows))
            self.assertTrue(any(y['relation']=='adapter_bridge_face_open' and y['lower_bound_mm']==0 for y in rows))
            parent=parents[x['design_key']['parent_case_id']];h=handoff[x['case_id']];seed=seeds[h['parent_concept_id']]
            k=x['design_key'];g=next(g for g in self.ax['cases'] if g['candidate_id']==k['candidate_id'] and g['remote_end_full_width_mm']==44 and g['shoulder_proxy_center_z_mm']==g['elbow_proxy_center_z_mm']==-3)
            parts=stack_parts(self.m,0,0,g['j1_center_mm'],22,-3,-3,31)
            external={p.name for p in parts if p.name!='remote_elbow_flange'}
            boxes={b['name'] for b in seed['attachment_boxes']};stations={a['name'] for a in parent['stations']}|{'wrap_band'}
            name=a['name']
            expected={(name,p) for p in external|boxes}|{('fore_bridge',p) for p in external|stations|(boxes-{'fore_bridge'})}
            self.assertEqual({tuple(y['pair']) for y in rows},expected)
            self.assertEqual(len(rows),len(expected))
            sep=[y for y in rows if y['relation']=='separation_required']
            n=53 if parent['adapter_mode']=='through_bore' else 54
            self.assertEqual(len(sep),n);self.assertEqual(len(rows),n+4)
            total+=len(rows);separation+=len(sep)
            self.assertTrue(all(y['status']=='REPRESENTED_GAP_AT_LEAST_3MM' for y in sep))
            expected_min=12.5 if parent['design_key']['mode']=='positive' else (13.2045283129 if parent['adapter_mode']=='through_bore' else 13.25)
            self.assertAlmostEqual(min(y['lower_bound_mm'] for y in sep),expected_min,places=8)
            cov=x['coverage'];self.assertEqual(len(cov['coarse_85_pair_bounds']),85)
            self.assertEqual({tuple(y['pair']) for y in cov['stock_external_checks']},{(a,p) for a in stations for p in external|boxes|{'remote_elbow_flange'}})
            ex=cov['stock_external_checks'];self.assertEqual(len(ex),len(stations)*22)
            external_count+=len(ex)
            es=[y for y in ex if y['relation']=='separation_required']
            external_sep_count+=len(es)
            self.assertEqual(len(es),326 if parent['adapter_mode']=='through_bore' else 347)
            self.assertTrue(all(y['lower_bound_mm']>=3 and y['status']=='REPRESENTED_GAP_AT_LEAST_3MM' for y in es))
            self.assertEqual(cov['stock_external_unresolved'],[])
            ins=cov['internal_annular_contacts']
            self.assertEqual(len(ins),len(stations)*(len(stations)-1)//2);internal_count+=len(ins)
            from itertools import combinations
            self.assertEqual({frozenset(y['pair']) for y in ins},{frozenset(p) for p in combinations(stations,2)})
            by={v['name']:v for v in x['dimensioned_stock']['annular_stations']+[x['dimensioned_stock']['belt_wrap']]}
            for y in ins:
                A,B=[by[n] for n in y['pair']]
                dr=min(A['ro'],B['ro'])-max(A['ri'],B['ri']);dz=min(A['z1'],B['z1'])-max(A['z0'],B['z0'])
                status=('POSITIVE_VOLUME_OVERLAP' if dr>0 and dz>0 else 'AXIAL_FACE_CONTACT' if dr>0 and dz==0 else
                        'RADIAL_SURFACE_CONTACT' if dr==0 and dz>0 else 'EDGE_CONTACT' if dr==dz==0 else 'DISJOINT')
                self.assertEqual(y['status'],status);self.assertEqual(y['owners'],[A['owner'],B['owner']])
                self.assertTrue(y['required_evidence']);self.assertFalse(y['physical_interface_verified'])
            self.assertEqual(len(cov['belt_entry_checks']),4)
            for y in cov['belt_entry_checks']:
                self.assertAlmostEqual(y['axial_gap_mm'],.75);self.assertAlmostEqual(y['hypothetical_side_target_margin_mm'],0)
            self.assertFalse(cov['complete_assembly_coverage'])
            path=x['ideal_rim_to_bridge_path'];face=path['bridge_face'];K=2*math.pi/3*(a['ro']**3-a['ri']**3)
            self.assertAlmostEqual(face['radial_first_moment_mm3'],K)
            expected_cut=(5089.380098815464 if x['bearing']=='61903-2RS1' else
                          5670.574739729576 if parent['design_key']['mode']=='positive' else 2268.229895891830)
            self.assertAlmostEqual(path['minimum_moment_sum_mm3'],expected_cut,places=8)
            self.assertAlmostEqual(face['area_mm2'],math.pi*(a['ro']**2-a['ri']**2))
            for cut in path['limiting_cuts']:
                side=set(cut['source_side']);self.assertIn('rim',side);self.assertNotIn('fore_bridge',side)
                crossing=[e for e in path['edges'] if len(set(e['pair'])&side)==1]
                self.assertEqual({frozenset(e['pair']) for e in crossing},{frozenset(p) for p in cut['crossing_pairs']})
                self.assertAlmostEqual(sum(e['radial_first_moment_mm3'] for e in crossing),expected_cut,places=8)
            for demand,bm in zip(path['conditional_benchmark_demands'],x['benchmarks']):
                self.assertAlmostEqual(demand['conditional_if_full_torque_crosses_bridge_face_MPa'],bm['ideal_distal_torque_box_bound_Nm']*1000/K)
                self.assertAlmostEqual(demand['conditional_if_full_torque_crosses_network_MPa'],bm['ideal_distal_torque_box_bound_Nm']*1000/expected_cut)
                self.assertAlmostEqual(demand['conditional_uniform_transverse_face_traction_MPa'],bm['ideal_distal_force_box_bound_N']/face['area_mm2'])
            self.assertFalse(path['tube_path_connected_verified'])
            self.assertFalse(x['actual_qualified'])
            self.assertIsNone(x['actual_shoulder_stack'])
        self.assertEqual((total,separation),(690,642))
        self.assertEqual((external_count,internal_count,external_sep_count),(4356,1536,4038))
        self.assertEqual(self.r['actual_qualified_ids'],[])

    def test_status_and_geometry_tampering(self):
        self.assertEqual(row('a','b',1,'test','separation_required',2)['status'],'REPRESENTED_TARGET_VIOLATION_AT_ZERO')
        self.assertEqual(row('a','b',1,'test','separation_required',5)['status'],'REPRESENTED_GAP_UNPROVEN')
        self.assertEqual(row('a','b',4,'test','separation_required',5)['status'],'REPRESENTED_GAP_AT_LEAST_3MM')
        bad=copy.deepcopy(self.ax);bad['cases'][0]['adjusted']['fore_z_mm']+=1
        with self.assertRaises(ValueError):report(self.h,bad,self.web,self.seed,self.m)
        bad=copy.deepcopy(self.h);bad['cases'][0]['total_allocated_mass_kg']+=1
        with self.assertRaises(ValueError):_compare(self.h,bad,'stock handoff')

if __name__=='__main__':unittest.main()
