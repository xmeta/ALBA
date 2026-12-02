import math
import unittest
from itertools import product
from envelope import ROOT,load_model
from transmission_evidence_ledger import read_json
from trim_root_interface import shift_trim
from shoulder_relocation import relocated

class TrimTests(unittest.TestCase):
    def test_report(self):
        r=read_json(ROOT/'results/cad_trim_root_interface.json')
        p=read_json(ROOT/'results/cad_coupled_support_lanes.json')
        parent=read_json(ROOT/'results/cad_shoulder_root_lightweight.json')
        self.assertEqual((r['root_count'],r['stock_count'],r['layout_count'],r['screen_count']),(9,16,432,864))
        self.assertEqual(r['physical_gates'],'OPEN');self.assertFalse(r['hardware_motion_authorized'])
        self.assertEqual(r['actual_qualified_ids'],[])
        stocks={tuple(c['stock_key']):c for c in p['stocks'] if c['stock_key'][0]==-125. and c['stock_key'][1] in (26.,32.) and c['stock_key'][2]=='61908-2RS1'}
        roots={(c['chord_mm'],c['trim_mm']):c for c in r['root_cases']}
        self.assertEqual(len(r['root_cases']),9)
        self.assertEqual(set(roots),set(product((17.,16.5,16.),(51.,52.,53.))))
        focus={(c['architecture'],c['case_id']):c for c in parent['cases'] if c['variant']=='combined'}
        base=roots[17.,51.]['root_moments']
        for (chord,trim),c in roots.items():
            rows=c['root_rows']
            self.assertEqual(len(rows),9)
            self.assertEqual(c['tube_centerline_span_mm'],240.-2*trim)
            self.assertEqual(c['plug_tube_center_offset_mm'],0.)
            for sign in (-1,1):
                post=next(v for v in rows if v['name']=='shoulder_post_'+str(sign))
                self.assertEqual(post['box_mm'],[43.,trim,sign*chord-9.,sign*chord+9.,-9.,29.])
                for name,ends in (('shoulder_plug_root',(trim,trim+5)),('shoulder_plug_hollow',(trim+5,trim+40)),('shoulder_adhesive',(trim,trim+40))):
                    row=next(v for v in rows if v['name']==name+str(sign))
                    self.assertEqual(row['axis_yz_mm'],[sign*chord,0.])
                    self.assertEqual(row['x_interval_mm'],list(ends))
            expected_mass=base['mass_kg']+2*18*38*(trim-51.)*2810e-9
            self.assertAlmostEqual(c['root_moments']['mass_kg'],expected_mass)
            self.assertAlmostEqual(c['root_mass_change_kg'],expected_mass-base['mass_kg'])
            self.assertAlmostEqual(c['root_moments']['com_y_m'],0.)
            j=int(trim-51.)
            self.assertAlmostEqual(c['root_moments']['com_x_m'],(43.018931165,43.702310711,44.371675578)[j]/1000,places=10)
            I={17.:(.000264990695287,.000281083031443,.000297642187675),16.5:(.000264002274467,.000280030222283,.000296524990175),16.:(.000263043358746,.000279008840262,.000295441141853)}[chord][j]
            self.assertAlmostEqual(c['root_moments']['planar_I_origin_kgm2'],I,places=12)
            self.assertAlmostEqual(c['root_geometry']['post_slot_section_area_mm2'],(72.,90.,108.)[j])
            self.assertAlmostEqual(c['root_geometry']['post_slot_section_I_y_mm4'],(672.,965.1,1284.)[j])
            self.assertAlmostEqual(c['root_geometry']['post_slot_section_I_x_mm4'],(1944.,2430.,2916.)[j])
            self.assertEqual(len(c['frozen_loads']),8)
            self.assertEqual({(v['architecture'],v['case_id']) for v in c['frozen_loads']},set(focus))
            for v in c['frozen_loads']:
                a=focus[v['architecture'],v['case_id']]
                expected=max(b['planar_moving_mass_force_triangle_N']/2+(1000*b['gross_whole_assembly_moment_about_shoulder_triangle_Nm']+trim*b['planar_moving_mass_force_triangle_N'])/(2*chord) for b in a['normal_root_loads']+[b['root_load'] for b in a['stops']])
                self.assertAlmostEqual(v['frozen_load_conditional_plug_force_N'],expected)
                self.assertAlmostEqual(v['root_only_updated_upper_mass_com_I'][0],a['upper_mass_com_I'][0]+c['root_mass_change_kg'])
                if (chord,trim)==(17.,51.):
                    for x,y in zip(v['root_only_updated_upper_mass_com_I'],a['upper_mass_com_I']):self.assertAlmostEqual(x,y)
        self.assertEqual(r['external_pass_counts'],[432,288,32])
        self.assertEqual(r['all_represented_pass_counts'],[432,288,0])
        self.assertEqual(r['front_counts'],[48,32,0])
        self.assertEqual(len(r['layouts']),432)
        self.assertEqual({(tuple(x['stock_key']),x['spar_offset_mm'],x['trim_mm'],x['fore_z_mm']) for x in r['layouts']},{(k,*ct,f) for k,ct,f in product(stocks,roots,(32.,32.5,33.))})
        model=load_model(ROOT/'config/nominal.toml')
        for x in r['layouts']:
            s=stocks[tuple(x['stock_key'])];c=roots[x['spar_offset_mm'],x['trim_mm']]
            chord,trim=x['spar_offset_mm'],x['trim_mm']
            self.assertFalse(x['actual_qualified']);self.assertIsNone(x['actual_distal_interface_compatible'])
            self.assertEqual(len(x['screens']),2)
            self.assertEqual({v['candidate_id'] for v in x['screens']},{'G-J1-530','G-J1-545'})
            for v in x['screens']:
                self.assertEqual((len(v['drive']),len(v['shaft']),len(v['annulus_root_boxes']),len(v['root_attachment_checks'])),(85,162,27,54))
                dr={a['pair']:a['lower_bound_mm'] for a in v['drive']}
                for sign in ('-1','1'):
                    self.assertAlmostEqual(dr[' / '.join(sorted(('upper'+sign,'remote_span'+sign)))],110/math.pi-chord-13.6)
                    for flange in ('remote_shoulder_flange','remote_elbow_flange'):
                        self.assertAlmostEqual(dr[' / '.join(sorted(('upper'+sign,flange)))],math.hypot(trim,chord)-10.-110/math.pi-3.6)
                external=min([a['lower_bound_mm'] for a in v['drive']]+[a['lower_mm'] for a in v['shaft']+v['annulus_root_boxes'] if a['relation']=='SEPARATION_REQUIRED'])
                attach=[a for a in v['root_attachment_checks'] if a['relation']=='SEPARATION_REQUIRED']
                self.assertEqual(len(attach),52)
                rootgap=min(a['lower_mm'] for a in attach)
                self.assertEqual(v['root_limiting_pairs'],[a['pair'] for a in attach if math.isclose(a['lower_mm'],rootgap,abs_tol=1e-9,rel_tol=0)])
                self.assertAlmostEqual(v['external_gap_mm'],external)
                self.assertAlmostEqual(v['root_minimum_gap_mm'],rootgap)
                self.assertAlmostEqual(rootgap,math.hypot(43.,chord-9.)-110/math.pi-3.6,places=8)
                self.assertAlmostEqual(v['all_represented_gap_mm'],min(external,rootgap))
                g=v['geometry']
                self.assertEqual(v['prerequisites_met'],not any(a['positive_volume_overlap'] for a in s['internal_pairs']) and g['small_teeth_in_mesh']>=model.belts.minimum_teeth_in_mesh and g['pitch_circle_gap_mm']>=1000*model.geometry.primary_pitch_circle_clearance_min)
            external=min(v['external_gap_mm'] for v in x['screens']);gap=min(v['all_represented_gap_mm'] for v in x['screens'])
            ratio=min(s['summary']['min_J1_ratio'],s['summary']['min_J2_ratio'])>2.
            pre=all(v['prerequisites_met'] for v in x['screens'])
            self.assertEqual(x['external_debit_pass'],[pre and ratio and external-d>=4. for d in (0.,.5,1.)])
            self.assertEqual(x['all_represented_debit_pass'],[pre and ratio and gap-d>=4. for d in (0.,.5,1.)])
            self.assertAlmostEqual(x['combined_partial_mass_kg'],s['summary']['represented_mass_kg']+c['root_moments']['mass_kg'])
            z=x['stock_key'][3];f=x['fore_z_mm']
            groups={(17.,51.,32.),(16.5,51.,32.)}
            if z==-94.:groups|={(16.5,51.,32.5),(16.,52.,32.5)}
            self.assertEqual(x['conditional_front'],[(chord,trim,f) in groups,(chord,trim,f) in groups and chord!=17.,False])
            self.assertEqual(x['external_debit_pass'][2],z==-94. and chord==16. and trim>=52. and f>=32.5)
            self.assertFalse(x['all_represented_debit_pass'][2])
            ss=s['summary'];N=max(v['frozen_load_conditional_plug_force_N'] for v in c['frozen_loads'])
            self.assertEqual(x['metrics'],[x['combined_partial_mass_kg'],-ss['min_J1_ratio'],-ss['min_J2_ratio'],ss['max_primary_deflection_mm'],ss['max_terminal_deflection_mm'],ss['max_J1_twist_rad'],ss['max_J2_twist_rad'],-gap,-x['ideal_spar_EI_Nm2'],N,trim,f])
            self.assertAlmostEqual(x['ideal_spar_EI_Nm2'],2*.1*(math.pi/4*(10**4-9**4)+math.pi*19*chord**2))
        for i in range(3):
            e=[x for x in r['layouts'] if x['all_represented_debit_pass'][i]]
            self.assertEqual(r['external_pass_counts'][i],sum(x['external_debit_pass'][i] for x in r['layouts']))
            self.assertEqual(r['all_represented_pass_counts'][i],len(e))
            for x in r['layouts']:
                front=x['all_represented_debit_pass'][i] and not any(all(a<=b for a,b in zip(y['metrics'],x['metrics'])) and any(a<b for a,b in zip(y['metrics'],x['metrics'])) for y in e)
                self.assertEqual(x['conditional_front'][i],front)
            self.assertEqual(r['front_counts'][i],sum(x['conditional_front'][i] for x in r['layouts']))

    def test_shift_domain(self):
        model=load_model(ROOT/'config/nominal.toml')
        a=read_json(ROOT/'results/cad_domestic_axial_trade.json')
        g=next(x for x in a['cases'] if x['candidate_id']=='G-J1-530')
        parts,_=relocated(model,g['j1_center_mm'],-125.,545,-90.,32.)
        self.assertEqual(shift_trim(model,parts,17.,51.),parts)
        with self.assertRaises(ValueError):shift_trim(model,parts,15.5,52.)
        for bad in (True,51.5,float('nan'),float('inf')):
            with self.assertRaises(ValueError):shift_trim(model,parts,16.5,bad)

if __name__=='__main__':unittest.main()
