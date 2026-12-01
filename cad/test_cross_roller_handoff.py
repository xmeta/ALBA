import math
import unittest
from itertools import product
# Import the subject first so dependencies cannot mask missing path setup.
from cross_roller_handoff import belt_references
from envelope import ROOT,load_model
from transmission_evidence_ledger import read_json

class CrossRollerTests(unittest.TestCase):
    def test_belt_reference(self):
        m=load_model(ROOT/'config/nominal.toml')
        r=belt_references(m,read_json(ROOT/'bom/belt_mass_reference.json'),read_json(ROOT/'config/domestic_belt_candidates.json'))
        self.assertEqual(len(r),3)
        for x in r:self.assertAlmostEqual(x['nominal_size_reference_mass_kg'],{'S5M':.0595,'G':.06125,'EX':.05075}[x['family']])
    def test_report(self):
        r=read_json(ROOT/'results/cad_cross_roller_handoff.json')
        self.assertEqual(len(r['cases']),12);self.assertEqual(len(r['paired_controls']),8)
        ids={x['design_key']['candidate_id'] for x in r['cases']}
        self.assertEqual(len(ids),2)
        self.assertEqual({(x['design_key']['bearing'],x['design_key']['ring_z_mm'],x['design_key']['candidate_id']) for x in r['cases']},set(product(('RE 2008','RE 2508','RE 3010'),(0,5),ids)))
        for c in r['cases']:
            self.assertEqual(len(c['cycles']),72);self.assertEqual(len(c['conditions']),192)
            self.assertIsNone(c['full_machine_cost_JPY']);self.assertFalse(c['actual_qualified'])
            rows=c['mass_ledger'];self.assertEqual(len({(x['owner'],x['name']) for x in rows}),len(rows))
            self.assertAlmostEqual(sum(x['mass_kg'] for x in rows),c['total_allocated_mass_kg'])
            for owner,key in [('upper','upper_mass_com_I'),('fore','fore_mass_com_I')]:
                M,C,I=c[key];rr=[x for x in rows if x['owner']==owner]
                self.assertAlmostEqual(sum(x['mass_kg'] for x in rr),M)
                self.assertAlmostEqual(sum(x['mass_kg']*x['x_m'] for x in rr),M*C)
                self.assertAlmostEqual(sum(x['I_com_kgm2']+x['mass_kg']*(x['x_m']**2+x.get('y_m',0)**2) for x in rr),I+M*C*C)
            cat=c['catalogue'];z=c['design_key']['ring_z_mm'];root=c['geometry']['root_z_mm'];P=c['illustrative_midpoint_N']
            for x in c['conditions']:
                if P is None:self.assertIsNone(x['support']);continue
                F=x['bounds']['combined_force_bound_N'];s=x['support'];R=2*P
                M=R*abs(z)+F*abs(31-z);eq=R+F+2*M/cat['dp']
                self.assertAlmostEqual(s['equivalent_radial_screen_N'],eq);self.assertAlmostEqual(s['reference_C0_over_screen'],cat['C0_N']/eq)
                ro=cat['d']/2
                self.assertAlmostEqual(s['unnotched_root_bending_MPa'],(R*abs(root)+F*abs(31-root))/(math.pi*(ro**4-(ro-3)**4)/(4*ro)))
            self.assertEqual(c['stop_model_all'],all(x['bounds']['sufficient_model_inequalities_met'] for x in c['conditions']))
        self.assertEqual(r['actual_qualified_ids'],[])

if __name__=='__main__':unittest.main()
