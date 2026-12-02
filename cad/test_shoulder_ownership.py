import math
import unittest
from itertools import product
from envelope import ROOT,load_model
from transmission_evidence_ledger import read_json
from shoulder_ownership import inventory,reconcile
from mass_budget import ledger

class ShoulderOwnershipTests(unittest.TestCase):
    def test_legacy_carrier_schema(self):
        m=load_model(ROOT/'config/nominal.toml')
        rows=[x for x in ledger(m) if x['owner'] in ('upper','fore')]
        inv={'owner_totals':{o:{'mass_kg':0.,'polar_inertia_reference_kgm2':0.} for o in ('base','J1','J2')}}
        carrier=next(x for x in rows if x['name']=='upper shoulder carrier and bearings')
        self.assertIs(type(carrier['x_m']),int)
        self.assertEqual(carrier['x_m'],0)
        _,retained=reconcile(m,{'mass_ledger':rows},inv,'reserve_floor')
        _,retired=reconcile(m,{'mass_ledger':rows},inv,'additive_retired_carrier')
        self.assertAlmostEqual(retained['moving_link_allocation_kg']-retired['moving_link_allocation_kg'],.05)
        for bad in (0.,False,1):
            changed=[dict(x,x_m=bad) if x is carrier else x for x in rows]
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                reconcile(m,{'mass_ledger':changed},inv,'reserve_floor')

    def test_report(self):
        r=read_json(ROOT/'results/cad_shoulder_ownership.json')
        p=read_json(ROOT/'results/cad_integrated_link_allocations.json')
        coupled=read_json(ROOT/'results/cad_coupled_support_lanes.json')
        m=load_model(ROOT/'config/nominal.toml')
        self.assertEqual(r['stock_key'],[-125.,26.,'61908-2RS1',-94.,7.,17.])
        stock=next(x for x in coupled['stocks'] if x['stock_key']==r['stock_key'])
        self.assertEqual(r['physical_gates'],'OPEN');self.assertFalse(r['hardware_motion_authorized'])
        self.assertEqual(r['actual_qualified_ids'],[])
        self.assertEqual([x['inner_mass_fraction'] for x in r['bearing_fraction_sensitivities']],[0.,.5,1.])
        bearings={x['name']:x for x in stock['rows'] if x['owner']=='bearing'}
        shaft=math.pi*(8.5**2-7**2)*179.5*7850e-9
        sleeve=math.pi*((20**2-17**2)*105.+(20**2-15**2)*15.)*2810e-9
        # Shaft length: lower support -151 minus 3.5 through +25.
        self.assertAlmostEqual(stock['rows'][0]['mass_kg'],shaft)
        self.assertAlmostEqual(stock['summary']['rotating_stock_kg'],shaft+sleeve)
        seats=sum(x['mass_kg'] for x in stock['rows'] if x['owner']=='base')
        for x in r['bearing_fraction_sensitivities']:
            f=x['inner_mass_fraction'];by={v['name']:v for v in x['rows']}
            self.assertEqual(len(x['rows']),14);self.assertEqual(len(by),14)
            self.assertNotIn('J2_sleeve',by)
            lower=bearings['J1_lower_bearing']['catalogue_mass_kg'];nested=bearings['J1_nested_bearing']['catalogue_mass_kg']
            outer=sum(bearings[n]['catalogue_mass_kg'] for n in ('J2_lower_bearing','J2_upper_bearing'))
            self.assertEqual((lower,nested,outer),(.017,.017,.220))
            expected={'J1':shaft+f*(lower+nested),'J2':sleeve+(1-f)*nested+f*outer,'base':seats+(1-f)*(lower+outer)}
            for owner,kg in expected.items():
                self.assertAlmostEqual(x['owner_totals'][owner]['mass_kg'],kg)
                self.assertAlmostEqual(x['owner_totals'][owner]['polar_inertia_reference_kgm2'],sum(y['polar_inertia_reference_kgm2'] for y in x['rows'] if y['owner']==owner))
            for n,b in bearings.items():
                for label,share in (('inner',f),('outer',1-f)):
                    v=by[n+'_'+label]
                    self.assertAlmostEqual(v['mass_kg'],share*b['catalogue_mass_kg'])
                    self.assertAlmostEqual(v['polar_inertia_reference_kgm2'],share*b['catalogue_mass_kg']*b['ro']**2/1e6)
            self.assertAlmostEqual(x['represented_total_mass_kg'],stock['summary']['represented_mass_kg'])
            fixed={0.:(.284432174291,.102921697289,.143062060092,6.239627898e-6,4.651183817e-5),
                   .5:(.165932174291,.119921697289,.244562060092,1.006462790e-5,1.503093382e-4),
                   1.:(.047432174291,.136921697289,.346062060092,1.388962790e-5,2.541068382e-4)}[f]
            for o,kg in zip(('base','J1','J2'),fixed[:3]):self.assertAlmostEqual(x['owner_totals'][o]['mass_kg'],kg,places=10)
            for o,I in zip(('J1','J2'),fixed[3:]):self.assertAlmostEqual(x['owner_totals'][o]['polar_inertia_reference_kgm2'],I,places=12)
            self.assertAlmostEqual(x['represented_total_mass_kg'],.530415931672,places=10)
            self.assertFalse(x['actual_qualified'])
        inv=r['bearing_fraction_sensitivities'][1];self.assertEqual(r['task_bearing_fraction'],.5)
        parents={(x['architecture'],x['case_id'],x['design_id']):x for x in p['cases'] if x['design_id']!='control'}
        cases={(x['architecture'],x['case_id'],x['design_id'],x['reconciliation']['mode']):x for x in r['cases']}
        modes=('reserve_floor','additive_retained','additive_retired_carrier')
        self.assertEqual((r['case_count'],r['normal_cycle_count'],r['stop_condition_count'],r['shoulder_demand_count']),(72,5184,13824,360))
        self.assertEqual(len(r['cases']),72);self.assertEqual(set(cases),{(*k,z) for k,z in product(parents,modes)})
        for key,x in cases.items():
            old=parents[key[:3]];mode=key[3];v=x['reconciliation'];retire=.05 if mode==modes[2] else 0.
            self.assertFalse(x['actual_qualified']);self.assertFalse(v['actual_mass_ownership_verified'])
            self.assertIsNone(v['actual_total_installed_mass_kg'])
            self.assertAlmostEqual(v['carrier_retired_kg'],retire)
            self.assertAlmostEqual(v['retained_carrier_kg'],.05-retire)
            M,C,I=old['upper_mass_com_I'];N=M-retire;X=M*C/N
            J=I+M*C*C-(.000035 if retire else 0.)-N*X*X
            for a,b in zip(v['upper_mass_com_I'],(N,X,J)):self.assertAlmostEqual(a,b)
            for a,b in zip(v['fore_mass_com_I'],old['fore_mass_com_I']):self.assertAlmostEqual(a,b)
            self.assertAlmostEqual(v['moving_link_allocation_kg'],old['total_allocated_mass_kg']-retire)
            pulley=[.18*.06**2+m.drive.N1**2*.045*.02**2,.18*.05**2+m.drive.N2**2*.045*.02**2]
            nominal=[m.drive.extra_inertia1,m.drive.extra_inertia2]
            stockI=[inv['owner_totals'][a]['polar_inertia_reference_kgm2'] for a in ('J1','J2')]
            expected=[max(a,b+c) if mode==modes[0] else max(a,b)+c for a,b,c in zip(nominal,pulley,stockI)]
            for name,values in (('pulley_reference_inertia_kgm2',pulley),('shoulder_stock_reference_inertia_kgm2',stockI),('modeled_extra_inertia_kgm2',expected),('motor_reflected_inertia_kgm2',[m.drive.N1**2*m.motor.rotor_inertia,m.drive.N2**2*m.motor.rotor_inertia])):
                for a,b in zip(v[name],values):self.assertAlmostEqual(a,b,places=12)
            self.assertEqual(len(x['cycles']),72);self.assertEqual(len(x['stops']),192)
            self.assertEqual(x['normal_peak_all'],all(q['model_sampled_peak_guard_at_min_bus'] for q in x['cycles']))
            self.assertEqual(x['matched_normal_rms_all'],all(q['rated_torque_rms_reference_met'] for q in x['cycles'] if q['setting_kg']==q['payload_kg']))
            self.assertEqual(x['stop_model_all'],all(q['bounds']['sufficient_model_inequalities_met'] for q in x['stops']))
            if mode==modes[0] and expected==nominal:
                self.assertEqual(x['cycles'],old['cycles'])
                self.assertEqual(x['stops'],old['stops'])
            loads=x['normal_root_loads']+[y['root_load'] for y in x['stops']]
            F=max(y['planar_moving_mass_force_triangle_N'] for y in loads)
            self.assertEqual([d['primary_reaction_reference_N'] for d in x['shoulder_demands']],[300.,600.,900.,1200.,1500.])
            for d in x['shoulder_demands']:
                P=d['primary_reaction_reference_N']
                self.assertAlmostEqual(d['nested_transfer_triangle_N'],(26*P+176*F)/163)
        for mode in modes:
            group=[x for x in r['cases'] if x['reconciliation']['mode']==mode]
            self.assertEqual(sum(v['model_sampled_peak_guard_at_min_bus'] for x in group for v in x['cycles']),1728)
            self.assertEqual(sum(v['rated_torque_rms_reference_met'] for x in group for v in x['cycles']),1584)
            self.assertEqual(sum(v['rated_torque_rms_reference_met'] for x in group for v in x['cycles'] if v['setting_kg']==v['payload_kg']),576)
            self.assertEqual(sum(v['bounds']['sufficient_model_inequalities_met'] for x in group for v in x['stops']),4608)
        for bad in (True,-.5,.25,float('nan')):
            with self.assertRaises(ValueError):inventory(stock,bad)

if __name__=='__main__':unittest.main()
