import math
import unittest
from itertools import product
from envelope import ROOT,load_model
from transmission_evidence_ledger import read_json
from upper_chord_clearance import shift_chords
from shoulder_relocation import relocated

class ChordTests(unittest.TestCase):
    def test_report(self):
        r=read_json(ROOT/'results/cad_upper_chord_clearance.json')
        p=read_json(ROOT/'results/cad_coupled_support_lanes.json')
        self.assertEqual((r['stock_count'],r['layout_count'],r['screen_count']),(32,384,768))
        self.assertEqual(r['physical_gates'],'OPEN');self.assertFalse(r['hardware_motion_authorized'])
        self.assertEqual(r['actual_qualified_ids'],[])
        stocks={tuple(c['stock_key']):c for c in p['stocks'] if c['stock_key'][1] in (26.,32.) and c['stock_key'][2]=='61908-2RS1'}
        keys={(k,c,f) for k,c,f in product(stocks,(17.,16.5,16.,15.5),(31.5,32.,32.5))}
        self.assertEqual(len(r['layouts']),384)
        self.assertEqual({(tuple(x['stock_key']),x['spar_offset_mm'],x['fore_z_mm']) for x in r['layouts']},keys)
        self.assertEqual(r['debit_pass_counts'],[384,384,192,0])
        self.assertEqual(r['joint_reference_and_debit_counts'],[288,288,144,0])
        self.assertEqual(r['front_counts'],[84,84,36,0])
        model=load_model(ROOT/'config/nominal.toml')
        A=math.pi*(10**2-9**2);I=math.pi/4*(10**4-9**4)
        for x in r['layouts']:
            c=stocks[tuple(x['stock_key'])];s=c['summary'];offset=x['spar_offset_mm'];f=x['fore_z_mm']
            self.assertFalse(x['actual_qualified']);self.assertIsNone(x['actual_attachment_compatible'])
            EI=2*100000*(I+A*offset**2)*1e-6
            self.assertAlmostEqual(x['ideal_spar_EI_Nm2'],EI)
            self.assertAlmostEqual(x['relative_EI_to_17mm'],(I+A*offset**2)/(I+A*17**2))
            self.assertEqual({v['candidate_id'] for v in x['screens']},{'G-J1-530','G-J1-545'})
            self.assertEqual(len(x['screens']),2)
            for v in x['screens']:
                self.assertEqual((len(v['drive']),len(v['shaft'])),(85,162))
                db={a['pair']:a['lower_bound_mm'] for a in v['drive']}
                self.assertEqual(len(db),85)
                for sign in ('-1','1'):
                    name=' / '.join(sorted(('upper'+sign,'remote_span'+sign)))
                    self.assertAlmostEqual(db[name],110/math.pi-offset-10-3.6)
                gap=min([a['lower_bound_mm'] for a in v['drive']]+[a['lower_mm'] for a in v['shaft']+c['attachment_boxes'] if a['relation']=='SEPARATION_REQUIRED'])
                self.assertAlmostEqual(v['minimum_external_gap_mm'],gap)
                disk=math.hypot(51.,offset)-10.-110/math.pi-3.6
                elbow=math.hypot(math.hypot(48.,15.)-9.-110/math.pi-3.6,f-28.)
                self.assertAlmostEqual(gap,min(110/math.pi-offset-13.6,disk,elbow,-81.5-x['stock_key'][3]-6.),places=8)
                self.assertEqual(v['represented_screen_met'],gap>=4. and not any(a['positive_volume_overlap'] for a in c['internal_pairs']) and v['geometry']['small_teeth_in_mesh']>=model.belts.minimum_teeth_in_mesh and v['geometry']['pitch_circle_gap_mm']>=1000*model.geometry.primary_pitch_circle_clearance_min)
                self.assertAlmostEqual(v['J2_local_gap_mm'],-81.5-x['stock_key'][3]-6.)
            gap=min(v['minimum_external_gap_mm'] for v in x['screens'])
            j2=min(v['J2_local_gap_mm'] for v in x['screens'])
            self.assertAlmostEqual(x['minimum_external_gap_mm'],gap)
            self.assertEqual(x['represented_screen_met'],all(v['represented_screen_met'] for v in x['screens']))
            ratio=min(s['min_J1_ratio'],s['min_J2_ratio'])>2.
            self.assertEqual(x['ratio_reference_met'],ratio)
            self.assertEqual(x['debit_pass'],[x['represented_screen_met'] and gap-d>=4. for d in (0.,.1,.5,1.)])
            self.assertEqual(x['joint_reference_and_debit_pass'],[ratio and v for v in x['debit_pass']])
            self.assertEqual(x['metrics'],[s['represented_mass_kg'],-s['min_J1_ratio'],-s['min_J2_ratio'],
                s['max_primary_deflection_mm'],s['max_terminal_deflection_mm'],s['max_J1_twist_rad'],s['max_J2_twist_rad'],
                -gap,-j2,-x['ideal_spar_EI_Nm2'],f])
            z=x['stock_key'][3]
            front_pairs={(17.,31.5),(17.,32.),(16.5,32.)} | ({(16.5,32.5)} if z==-94. else set())
            robust_pairs={(16.5,32.)} | ({(16.5,32.5)} if z==-94. else set())
            self.assertEqual(x['conditional_front'],[ratio and (offset,f) in front_pairs,ratio and (offset,f) in front_pairs,ratio and (offset,f) in robust_pairs,False])
            if offset==17.:
                self.assertFalse(x['debit_pass'][2])
        for i in range(4):
            e=[x for x in r['layouts'] if x['joint_reference_and_debit_pass'][i]]
            self.assertEqual(r['debit_pass_counts'][i],sum(x['debit_pass'][i] for x in r['layouts']))
            self.assertEqual(r['joint_reference_and_debit_counts'][i],len(e))
            for x in r['layouts']:
                m=x['metrics']
                front=x['joint_reference_and_debit_pass'][i] and not any(all(a<=b for a,b in zip(y['metrics'],m)) and any(a<b for a,b in zip(y['metrics'],m)) for y in e)
                self.assertEqual(x['conditional_front'][i],front)
            self.assertEqual(r['front_counts'][i],sum(x['conditional_front'][i] for x in r['layouts']))

    def test_shift_domain(self):
        m=load_model(ROOT/'config/nominal.toml')
        a=read_json(ROOT/'results/cad_domestic_axial_trade.json')
        g=next(x for x in a['cases'] if x['candidate_id']=='G-J1-530')
        parts,_=relocated(m,g['j1_center_mm'],-125.,545,-90.,32.)
        self.assertEqual(shift_chords(parts,17.),parts)
        for bad in (True,16.1,float('nan'),float('inf')):
            with self.assertRaises(ValueError):shift_chords(parts,bad)
        with self.assertRaises(ValueError):shift_chords([x for x in parts if x.name!='upper1'],16.)
        with self.assertRaises(ValueError):shift_chords(parts+[next(x for x in parts if x.name=='upper1')],16.)

if __name__=='__main__':unittest.main()
