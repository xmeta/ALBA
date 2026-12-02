import math
import unittest
from itertools import product
from shoulder_relocation import relocated
from envelope import ROOT,load_model
from transmission_evidence_ledger import read_json

class RelocationTests(unittest.TestCase):
    def test_lengths(self):
        m=load_model(ROOT/'config/nominal.toml')
        for L,az in product((525,530,545,550),(-90.,-30.,30.,90.)):
            parts,g=relocated(m,110.,-125.,L,az)
            C=g['j2_center_mm'];R=75*5/(2*math.pi);r=30*5/(2*math.pi)
            self.assertAlmostEqual(2*math.sqrt(C*C-(R-r)**2)+math.pi*(R+r)+2*(R-r)*math.asin((R-r)/C),L)
            p=next(x for x in parts if x.name=='motor2')
            self.assertAlmostEqual(math.hypot(*p.a),C);self.assertEqual(p.z,-99.5)
    def test_report(self):
        r=read_json(ROOT/'results/cad_shoulder_relocation.json')
        self.assertEqual((r['layout_count'],r['geometry_screen_count']),(480,960))
        self.assertEqual(len(r['cases']),480);self.assertEqual(r['actual_qualified_ids'],[])
        c=read_json(ROOT/'results/cad_compact_nested_shoulder.json')
        by={(x['outer_bearing'],x['J1_primary_z_mm'],x['shaft_bore_radius_mm'],x['sleeve_long_bore_radius_mm']):x for x in c['cases']}
        self.assertEqual({(tuple(x['stock_key']),x['j2_belt_length_reference_mm'],x['j2_motor_azimuth_deg']) for x in r['cases']},{(k,L,a) for k in by for L in (500,525,530,545,550) for a in (-90.,-30.,30.,90.)})
        eligible=[]
        for x in r['cases']:
            self.assertEqual(len(x['screens']),2);self.assertEqual({s['candidate_id'] for s in x['screens']},{'G-J1-530','G-J1-545'})
            for s in x['screens']:
                self.assertEqual(len(s['drive_pair_bounds']),85);self.assertEqual(len(s['shaft_proxy_pairs']),162);self.assertEqual(len(s['attachment_box_screens']),27)
                self.assertEqual(s['drive_below_target'],[y['pair'] for y in s['drive_pair_bounds'] if y['lower_bound_mm']<4.])
                self.assertEqual(s['shaft_below_target'],[y['pair'] for y in s['shaft_proxy_pairs'] if y['relation']=='SEPARATION_REQUIRED' and y['lower_mm']<4.])
                self.assertEqual(s['attachment_below_target'],[y['pair'] for y in s['attachment_box_screens'] if y['relation']=='SEPARATION_REQUIRED' and y['lower_mm']<4.])
                self.assertFalse(s['represented_screen_met'] and (s['drive_below_target'] or s['shaft_below_target'] or s['attachment_below_target']))
            self.assertEqual(x['both_J1_proxy_screens_met'],all(s['represented_screen_met'] for s in x['screens']))
            sku,lane,_,_=x['stock_key']
            self.assertEqual(x['both_J1_proxy_screens_met'],sku=='61808-2RS1' and (lane==-140. or (lane==-125. and x['j2_belt_length_reference_mm'] in (545,550))))
            if x['both_J1_proxy_screens_met']:eligible.append(x)
        self.assertEqual(r['both_screen_met_count'],len(eligible));self.assertEqual(len(eligible),112)
        self.assertEqual(r['comparison_selection']['stock_key'],['61808-2RS1',-125.,7.,17.])
        self.assertEqual((r['comparison_selection']['j2_belt_length_reference_mm'],r['comparison_selection']['j2_motor_azimuth_deg']),(545,-30.))
        if eligible:
            chosen=r['comparison_selection'];self.assertIn(chosen,eligible)
            self.assertEqual(chosen['rotating_stock_mass_kg'],min(x['rotating_stock_mass_kg'] for x in eligible))
        else:self.assertIsNone(r['comparison_selection'])
        root=read_json(ROOT/'results/cad_shoulder_root_lightweight.json')
        parents={(p['architecture'],p['case_id']):p for p in root['cases'] if p['variant']=='combined'}
        self.assertEqual(len(r['dynamics_cases']),24 if eligible else 16)
        for x in r['dynamics_cases']:
            p=parents[x['architecture'],x['case_id']];c=by[tuple(x['stock_key'])]
            J=[0.,0.] if x['mode']=='unchanged_control' else [c['J1_inertia_kgm2'],c['J2_inertia_kgm2']]
            self.assertEqual([x['additive_J1_kgm2'],x['additive_J2_kgm2']],J)
            self.assertEqual(x['unchanged_moving_mass_kg'],p['total_allocated_mass_kg'])
            self.assertEqual(len(x['cycles']),72);self.assertEqual(len(x['stops']),192)
            self.assertEqual(x['resulting_extra_inertia_kgm2'],[v+j for v,j in zip(x['retained_extra_inertia_kgm2'],J)])
            base={(z['payload_kg'],z['setting_kg'],tuple(z['pose']),tuple(z['ray'])):z['bounds'] for z in p['stops']}
            self.assertEqual({(z['payload_kg'],z['setting_kg'],tuple(z['pose']),tuple(z['ray'])) for z in x['stops']},set(base))
            for z in x['stops']:
                h=z['bounds'];b=base[z['payload_kg'],z['setting_kg'],tuple(z['pose']),tuple(z['ray'])];acc=b['absolute_acceleration_box_rad_s2']
                for i,N in enumerate((3.,2.5)):self.assertAlmostEqual(h['motor_torque_bound_Nm'][i]-b['motor_torque_bound_Nm'][i],J[i]*acc[i]/(N*.95))
                self.assertAlmostEqual(h['stop_remote_bound_Nm']-b['stop_remote_bound_Nm'],J[1]*acc[1])
            self.assertIsNone(x['actual_dynamics'])

if __name__=='__main__':unittest.main()
