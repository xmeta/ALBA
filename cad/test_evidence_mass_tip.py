import math
import unittest
from itertools import product
from envelope import ROOT
from transmission_evidence_ledger import read_json
from evidence_mass_tip import tip_stock

class EvidenceMassTipTests(unittest.TestCase):
    def test_report(self):
        r=read_json(ROOT/'results/cad_evidence_mass_tip.json')
        p=read_json(ROOT/'results/cad_pocket_section_trade.json')
        self.assertEqual((r['case_count'],r['normal_cycle_count'],r['stop_condition_count'],r['shoulder_demand_count']),(72,5184,13824,360))
        self.assertEqual(r['physical_gates'],'OPEN');self.assertFalse(r['hardware_motion_authorized'])
        self.assertEqual(r['actual_qualified_ids'],[])
        parents={(x['case_id'],x['design_id']):next(q for q in x['selected'] if q['label']=='floor_0.8') for x in p['cases']}
        self.assertEqual(len(parents),12)
        scenarios={'control':(None,None),'S5M_reference':('S5M',None),'G_reference':('G',None),'EX_reference':('EX',None),
                   'G_tip_compact':('G',(4.,20.,6.5)),'G_tip_long':('G',(6.,30.,5.5))}
        self.assertEqual(len(r['cases']),72)
        self.assertEqual({(x['case_id'],x['design_id'],x['scenario']) for x in r['cases']},{(*k,s) for k,s in product(parents,scenarios)})
        belt={'S5M':.0595,'G':.06125,'EX':.05075}
        for k,v in belt.items():self.assertAlmostEqual(r['references']['belt_mass_kg'][k],v,places=12)
        self.assertAlmostEqual(r['references']['tube_pair_mass_kg'],.022848,places=12)
        self.assertIsNone(r['references']['actual_installed_mass_kg'])
        for x in r['cases']:
            base=parents[x['case_id'],x['design_id']]
            family,tip=scenarios[x['scenario']]
            self.assertEqual(x['belt_mass_family'],family);self.assertFalse(x['actual_qualified'])
            before={(q['owner'],q['name']):q for q in base['mass_ledger']}
            after={(q['owner'],q['name']):q for q in x['mass_ledger']}
            self.assertEqual(len(after),len(x['mass_ledger']))
            bk=('upper','remote belt incl. wrap translation');tk=('fore','two trimmed tubes');pk=('fore','tip block/insert')
            dm=0.
            for key,kg in ((bk,belt.get(family,.07)),(tk,.022848 if family else before[tk]['mass_kg'])):
                self.assertAlmostEqual(after[key]['mass_kg'],kg,places=12)
                self.assertEqual(after[key]['x_m'],before[key]['x_m'])
                self.assertAlmostEqual(after[key]['I_com_kgm2'],before[key]['I_com_kgm2']*kg/before[key]['mass_kg'],places=12)
                dm+=kg-before[key]['mass_kg']
            for key,row in before.items():
                if key not in (bk,tk) and not (tip and key==pk):self.assertEqual(after[key],row)
            if tip:
                t,L,b=tip;g=x['tip_geometry'];self.assertNotIn(pk,after)
                self.assertEqual((g['bridge_thickness_mm'],g['overlap_mm'],g['bore_radius_mm']),tip)
                added=[v for k,v in after.items() if k not in before]
                self.assertEqual(len(added),11)
                # plate + 2 pads net of plate + 2 stepped plugs and adhesive.
                M=(12*48*t+2*6*18*(18-t))*2810e-9+2*math.pi*(7.8**2*5+(7.8**2-b**2)*(L-5))*2810e-9+2*math.pi*(8**2-7.8**2)*L*1200e-9
                self.assertAlmostEqual(sum(q['mass_kg'] for q in added),M,places=12)
                X=sum(q['mass_kg']*q['x_m'] for q in added)/M
                J=sum(q['I_com_kgm2']+q['mass_kg']*(q['x_m']**2+q['y_m']**2) for q in added)
                ref=(.187401922786,.000911463757205) if L==20. else (.183070924778,.001239351211030)
                self.assertAlmostEqual(X,ref[0],places=11)
                self.assertAlmostEqual(J,ref[1],places=12)
                self.assertEqual({q['name'] for q in added},{'tip_bridge'}|{name+'_'+str(sign) for sign in (-1,1) for name in ('tip_pad_lower','tip_pad_upper','tip_plug_root','tip_plug_hollow','tip_adhesive')})
                self.assertAlmostEqual(g['plug_minimum_area_mm2'],math.pi*(7.8**2-b**2))
                self.assertAlmostEqual(g['plug_minimum_bending_I_mm4'],math.pi*(7.8**4-b**4)/4)
                self.assertAlmostEqual(g['ideal_tube_face_contact_mm2_per_tube'],17*math.pi)
                self.assertEqual(g['proximal_distal_insert_axial_gap_mm'],110-L)
                self.assertEqual(g['tool_reference_x_mm'],200.);self.assertTrue(g['tool_mass_retained'])
                self.assertIsNone(g['actual_structural_capacity'])
                dm+=M-.035
            else:self.assertIsNone(x['tip_geometry']);self.assertEqual(set(before),set(after))
            self.assertEqual(len(x['allocation_changes']),0 if not family else 3 if tip else 2)
            self.assertAlmostEqual(sum(q['new_kg']-q['old_kg'] for q in x['allocation_changes']),dm,places=12)
            self.assertAlmostEqual(x['reconciliation']['moving_link_allocation_kg'],base['reconciliation']['moving_link_allocation_kg']+dm,places=12)
            for owner,key in (('upper','upper_mass_com_I'),('fore','fore_mass_com_I')):
                rr=[q for q in after.values() if q['owner']==owner];M=sum(q['mass_kg'] for q in rr)
                C=sum(q['mass_kg']*q['x_m'] for q in rr)/M
                J=sum(q['I_com_kgm2']+q['mass_kg']*(q['x_m']**2+q.get('y_m',0.)**2) for q in rr)-M*C*C
                for a,b in zip(x['reconciliation'][key],(M,C,J)):self.assertAlmostEqual(a,b,places=12)
            self.assertAlmostEqual(x['audit']['unresolved_function_allocated_kg'],.125 if tip else .160)
            self.assertIsNone(x['audit']['actual_complete_BOM'])
            self.assertEqual(x['audit']['largest_rows'],sorted(after.values(),key=lambda q:(-q['mass_kg'],q['owner'],q['name']))[:10])
            self.assertAlmostEqual(x['target_gap_kg'],x['reconciliation']['moving_link_allocation_kg']-.55)
            self.assertEqual((len(x['cycles']),len(x['stops']),len(x['shoulder_demands'])),(72,192,5))
            if not family:
                for field in ('cycles','stops','normal_root_loads','shoulder_demands','reconciliation'):self.assertEqual(x[field],base[field])
        for label in scenarios:
            group=[x for x in r['cases'] if x['scenario']==label]
            self.assertEqual(sum(q['model_sampled_peak_guard_at_min_bus'] for x in group for q in x['cycles']),864)
            self.assertEqual(sum(q['rated_torque_rms_reference_met'] for x in group for q in x['cycles']),792)
            self.assertEqual(sum(q['rated_torque_rms_reference_met'] for x in group for q in x['cycles'] if q['setting_kg']==q['payload_kg']),288)
            self.assertEqual(sum(q['bounds']['sufficient_model_inequalities_met'] for x in group for q in x['stops']),2304)
        for bad in ((4.,20.,6.5,31.),(4.,40.,6.5,33.),(6.,30.,7.8,33.)):
            with self.assertRaises(ValueError):tip_stock(*bad)

if __name__=='__main__':unittest.main()
