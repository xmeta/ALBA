import math
import unittest
from itertools import product
from envelope import ROOT
from transmission_evidence_ledger import read_json

class IntegratedLinkTests(unittest.TestCase):
    def test_report(self):
        r=read_json(ROOT/'results/cad_integrated_link_allocations.json')
        root=read_json(ROOT/'results/cad_shoulder_root_lightweight.json')
        self.assertEqual(r['case_count'],32);self.assertEqual(len(r['cases']),32)
        self.assertEqual(r['physical_gates'],'OPEN');self.assertFalse(r['hardware_motion_authorized'])
        self.assertEqual(r['actual_qualified_ids'],[])
        focus={(x['architecture'],x['case_id']):x for x in root['cases'] if x['variant']=='combined'}
        cases={(x['architecture'],x['case_id'],x['design_id']):x for x in r['cases']}
        designs={'control':(17.,51.,43.,31.),'balanced':(16.,52.,43.5,33.),'light':(16.,52.,44.,33.),'section':(16.,53.,43.5,33.)}
        self.assertEqual(len(cases),32)
        self.assertEqual(set(cases),{(*k,d) for k,d in product(focus,designs)})
        for (arch,cid,d),x in cases.items():
            c,t,a,f=designs[d];p=focus[arch,cid];baseline=cases[arch,cid,'control']
            self.assertEqual((x['chord_mm'],x['trim_mm'],x['post_start_mm'],x['fore_z_mm']),(c,t,a,f))
            self.assertFalse(x['actual_qualified']);self.assertIsNone(x['actual_full_cost_JPY'])
            rows=x['mass_ledger'];by={(q['owner'],q['name']):q for q in rows}
            self.assertEqual(len(by),len(rows))
            for owner,key in (('upper','upper_mass_com_I'),('fore','fore_mass_com_I')):
                group=[v for v in rows if v['owner']==owner];M=sum(v['mass_kg'] for v in group)
                C=sum(v['mass_kg']*v['x_m'] for v in group)/M
                Y=sum(v['mass_kg']*v.get('y_m',0.) for v in group)/M
                self.assertAlmostEqual(Y,0.)
                J=sum(v['I_com_kgm2']+v['mass_kg']*(v['x_m']**2+v.get('y_m',0.)**2) for v in group)-M*C*C
                for h,k in zip(x[key],(M,C,J)):self.assertAlmostEqual(h,k)
            self.assertAlmostEqual(x['total_allocated_mass_kg'],x['upper_mass_com_I'][0]+x['fore_mass_com_I'][0])
            span=(240.-2*t)/1000;offset=c/1000
            tube=by['upper','two trimmed tubes'];web=by['upper','two shear webs']
            self.assertAlmostEqual(tube['mass_kg'],2*math.pi*(.010**2-.009**2)*span*1600)
            self.assertAlmostEqual(web['mass_kg'],2*span*2*offset*.0005*1600)
            for sign in (-1,1):
                v=by['upper','insert_'+str(sign)]
                self.assertAlmostEqual(v['y_m'],sign*offset)
                v=by['upper','upper_post_'+str(sign)]
                self.assertEqual(v['box_mm'][0],240.-t)
                self.assertAlmostEqual(v['y_m'],sign*offset)
            g=x['geometry'];old=g['terminal_old'];new=g['terminal_new']
            self.assertEqual(g['fore_bridge']['box_mm'][4:],[f,f+6.])
            self.assertEqual((old['z1'],new['z1']),(31.,f))
            dm=math.pi*(old['ro']**2-old['ri']**2)*(f-31.)*old['density']*1e-9
            self.assertAlmostEqual(g['terminal_added_mass_kg'],dm)
            self.assertAlmostEqual(g['terminal_added_polar_I_kgm2'],dm*(old['ro']**2+old['ri']**2)/2e6)
            self.assertAlmostEqual(x['fore_mass_com_I'][0],baseline['fore_mass_com_I'][0]+dm)
            self.assertEqual(len(x['cycles']),len(p['cycles']))
            self.assertEqual(len(x['stops']),len(p['stops']))
            self.assertEqual({(v['payload_kg'],v['setting_kg'],v['move'],v['drag_Nm']) for v in x['cycles']},{(v['payload_kg'],v['setting_kg'],v['move'],v['drag_Nm']) for v in p['cycles']})
            self.assertEqual({(v['payload_kg'],v['setting_kg'],tuple(v['pose']),tuple(v['ray'])) for v in x['stops']},{(v['payload_kg'],v['setting_kg'],tuple(v['pose']),tuple(v['ray'])) for v in p['stops']})
            self.assertEqual(x['normal_peak_all'],all(v['model_sampled_peak_guard_at_min_bus'] for v in x['cycles']))
            self.assertEqual(x['stop_model_all'],all(v['bounds']['sufficient_model_inequalities_met'] for v in x['stops']))
            for v in x['normal_root_loads']+[q['root_load'] for q in x['stops']]:
                F=v['planar_moving_mass_force_triangle_N'];Q=v['gross_whole_assembly_moment_about_shoulder_triangle_Nm']
                self.assertAlmostEqual(v['revised_conditional_plug_force_N'],F/2+(1000*Q+t*F)/(2*c))
            demands=x['updated_shoulder_reference_demands']
            if d=='control':
                self.assertEqual(demands,[])
                self.assertEqual(x['cycles'],p['cycles'])
                for key in ('upper_mass_com_I','fore_mass_com_I'):
                    for h,k in zip(x[key],p[key]):self.assertAlmostEqual(h,k)
            else:
                self.assertEqual([v['primary_reaction_reference_N'] for v in demands],[300.,600.,900.,1200.,1500.])
                F=max(v['planar_moving_mass_force_triangle_N'] for v in x['normal_root_loads']+[q['root_load'] for q in x['stops']])
                for v in demands:
                    P=v['primary_reaction_reference_N']
                    self.assertAlmostEqual(v['nested_transfer_triangle_N'],(26*P+176*F)/163)
        self.assertEqual(r['shoulder_demand_count'],120)
        self.assertEqual(r['normal_cycle_count'],sum(len(x['cycles']) for x in r['cases']))
        self.assertEqual(r['stop_condition_count'],sum(len(x['stops']) for x in r['cases']))

if __name__=='__main__':unittest.main()
