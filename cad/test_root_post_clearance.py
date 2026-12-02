import math
import unittest
from itertools import product
from envelope import ROOT
from transmission_evidence_ledger import read_json
from root_post_clearance import root_variants
from shoulder_root_lightweight import geometry

class RootPostTests(unittest.TestCase):
    def test_report(self):
        r=read_json(ROOT/'results/cad_root_post_clearance.json')
        p=read_json(ROOT/'results/cad_trim_root_interface.json')
        coupled=read_json(ROOT/'results/cad_coupled_support_lanes.json')
        self.assertEqual((r['root_count'],r['stock_count'],r['layout_count'],r['screen_count']),(12,16,384,768))
        self.assertEqual(r['physical_gates'],'OPEN');self.assertFalse(r['hardware_motion_authorized'])
        self.assertEqual(r['actual_qualified_ids'],[])
        roots={(v['chord_mm'],v['trim_mm'],v['post_start_mm']):v for v in r['root_cases']}
        self.assertEqual(len(r['root_cases']),12)
        self.assertEqual(set(roots),set(product((16.,16.5),(52.,53.),(43.,43.5,44.))))
        old={(v['chord_mm'],v['trim_mm']):v for v in p['root_cases']}
        for (c,t,a),v in roots.items():
            rows=v['root_rows'];d=v['root_geometry'];prior=old[c,t]
            self.assertEqual(len(rows),9)
            self.assertEqual(v['post_length_mm'],t-a)
            self.assertEqual(v['slot_inner_ligament_mm'],2.)
            self.assertEqual(v['slot_outer_ligament_mm'],t-a-6.)
            self.assertGreaterEqual(v['slot_outer_ligament_mm'],2.)
            self.assertEqual(next(x for x in rows if x['name']=='shoulder_bridge')['box_mm'],[-15.,a,-26.,26.,25.,29.])
            for sign in (-1,1):
                self.assertEqual(next(x for x in rows if x['name']=='shoulder_post_'+str(sign))['box_mm'],[a,t,sign*c-9.,sign*c+9.,-9.,29.])
                slot=next(x for x in d['removed'] if x['name']=='through_y_slot' and x['parent']=='shoulder_post_'+str(sign))
                self.assertEqual(slot['box_mm'],[a+2.,a+6.,sign*c-9.,sign*c+9.,10.,23.])
            delta=(52*4-2*18*38)*(a-43.)*2810e-9
            self.assertAlmostEqual(v['root_mass_delta_from_same_trim_kg'],delta)
            self.assertAlmostEqual(v['root_moments']['mass_kg'],prior['root_moments']['mass_kg']+delta)
            w=t-a-4.;first=((a+2)**2-a*a+t*t-(a+6)**2)/2
            second=((a+2)**3-a**3+t**3-(a+6)**3)/3
            self.assertAlmostEqual(d['post_slot_section_area_mm2'],18*w)
            self.assertAlmostEqual(d['post_slot_section_I_x_mm4'],w*18**3/12)
            self.assertAlmostEqual(d['post_slot_section_I_y_mm4'],18*(second-first*first/w))
            self.assertAlmostEqual(d['bridge_post_face_mm2'],72.)
            self.assertEqual(len(v['frozen_loads']),8)
            pv={(x['architecture'],x['case_id']):x for x in prior['frozen_loads']}
            for x in v['frozen_loads']:
                y=pv[x['architecture'],x['case_id']]
                self.assertEqual(x['frozen_load_conditional_plug_force_N'],y['frozen_load_conditional_plug_force_N'])
                self.assertAlmostEqual(x['root_only_updated_upper_mass_com_I'][0],y['root_only_updated_upper_mass_com_I'][0]+delta)
        stocks={tuple(v['stock_key']):v for v in coupled['stocks'] if v['stock_key'][0]==-125. and v['stock_key'][1] in (26.,32.) and v['stock_key'][2]=='61908-2RS1'}
        prior={(tuple(v['stock_key']),v['spar_offset_mm'],v['trim_mm'],v['fore_z_mm']):v for v in p['layouts']}
        self.assertEqual(r['debit_pass_counts'],[384,384,64,32])
        self.assertEqual(r['front_counts'],[160,160,64,32])
        self.assertEqual(len(r['layouts']),384)
        self.assertEqual({(tuple(v['stock_key']),v['spar_offset_mm'],v['trim_mm'],v['post_start_mm'],v['fore_z_mm']) for v in r['layouts']},{(k,*ct,a) for k,ct,a in product(stocks,roots,(32.5,33.))})
        for v in r['layouts']:
            k=tuple(v['stock_key']);c,t,a,f=(v[n] for n in ('spar_offset_mm','trim_mm','post_start_mm','fore_z_mm'))
            rc=roots[c,t,a];s=stocks[k]['summary'];old_layout=prior[k,c,t,f];detail=rc['root_geometry']
            self.assertFalse(v['actual_qualified'])
            self.assertEqual(len(v['screens']),2)
            self.assertEqual({x['candidate_id'] for x in v['screens']},{'G-J1-530','G-J1-545'})
            for x in v['screens']:
                self.assertEqual((len(x['drive']),len(x['shaft']),len(x['annulus_root_boxes']),len(x['root_attachment_checks'])),(85,162,27,54))
                ap={tuple(y['pair']):y for y in x['root_attachment_checks']}
                self.assertEqual(len(ap),54)
                for sign in (-1,1):
                    row=ap['shoulder_post_'+str(sign),'remote_shoulder_flange']
                    self.assertAlmostEqual(row['lower_mm'],math.hypot(a,c-9.)-110/math.pi-3.6)
                relevant=[y for y in x['root_attachment_checks'] if y['relation']=='SEPARATION_REQUIRED']
                self.assertEqual(len(relevant),52)
                rgap=min(y['lower_mm'] for y in relevant)
                external=min([y['lower_bound_mm'] for y in x['drive']]+[y['lower_mm'] for y in x['shaft']+x['annulus_root_boxes'] if y['relation']=='SEPARATION_REQUIRED'])
                self.assertAlmostEqual(x['root_gap_mm'],rgap)
                self.assertAlmostEqual(rgap,min(math.hypot(a,c-9.)-110/math.pi-3.6,110/math.pi-c-12.6),places=8)
                self.assertAlmostEqual(x['external_gap_mm'],external)
                self.assertAlmostEqual(x['all_represented_gap_mm'],min(rgap,external))
                self.assertEqual(x['root_limiting_pairs'],[y['pair'] for y in relevant if math.isclose(y['lower_mm'],rgap,abs_tol=1e-9,rel_tol=0)])
                if a==43.:
                    prev=next(y for y in old_layout['screens'] if y['candidate_id']==x['candidate_id'])
                    self.assertAlmostEqual(x['all_represented_gap_mm'],prev['all_represented_gap_mm'])
            gap=min(x['all_represented_gap_mm'] for x in v['screens'])
            self.assertAlmostEqual(v['all_represented_gap_mm'],gap)
            z=k[3]
            self.assertEqual(v['debit_pass'],[True,True,z==-94. and c==16. and a>=43.5,z==-94. and c==16. and a>=43.5 and f==33.])
            group=(t,a) in {(52.,43.),(52.,43.5),(52.,44.),(53.,43.),(53.,43.5)}
            front=(c==16.5 and f==32.5 and group) or (z==-94. and c==16. and (f==32.5 or a>=43.5))
            self.assertEqual(v['conditional_front'],[front,front,v['debit_pass'][2],v['debit_pass'][3]])
            ratio=min(s['min_J1_ratio'],s['min_J2_ratio'])>2.
            self.assertEqual(v['ratio_reference_met'],ratio)
            self.assertEqual(v['debit_pass'],[ratio and all(x['prerequisites_met'] for x in v['screens']) and gap-d>=4. for d in (0.,.5,1.,1.25)])
            mass=s['represented_mass_kg']+rc['root_moments']['mass_kg']
            N=max(x['frozen_load_conditional_plug_force_N'] for x in rc['frozen_loads'])
            self.assertEqual(v['metrics'],[mass,-s['min_J1_ratio'],-s['min_J2_ratio'],s['max_primary_deflection_mm'],s['max_terminal_deflection_mm'],s['max_J1_twist_rad'],s['max_J2_twist_rad'],-gap,-old_layout['ideal_spar_EI_Nm2'],N,t,f,-detail['post_slot_section_area_mm2'],-detail['post_slot_section_I_y_mm4'],-detail['post_slot_section_I_x_mm4']])
            if a==43.:self.assertEqual(v['debit_pass'][:3],old_layout['all_represented_debit_pass'])
        for i in range(4):
            e=[v for v in r['layouts'] if v['debit_pass'][i]]
            self.assertEqual(r['debit_pass_counts'][i],len(e))
            for v in r['layouts']:
                front=v['debit_pass'][i] and not any(all(a<=b for a,b in zip(y['metrics'],v['metrics'])) and any(a<b for a,b in zip(y['metrics'],v['metrics'])) for y in e)
                self.assertEqual(v['conditional_front'][i],front)
            self.assertEqual(r['front_counts'][i],sum(v['conditional_front'][i] for v in r['layouts']))

    def test_domain(self):
        for a,t in ((44.,51.),(43.5,51.),(True,52.),(43.25,52.),(float('nan'),52.)):
            with self.subTest(a=a,t=t),self.assertRaises(ValueError):geometry('combined',16.,t,a)
        self.assertEqual(geometry('combined'),geometry('combined',17.,51.,43.))

if __name__=='__main__':unittest.main()
