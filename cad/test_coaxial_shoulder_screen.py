import math
import unittest
from itertools import product
from coaxial_shoulder_screen import shaft_demand,ann
from envelope import ROOT
from transmission_evidence_ledger import read_json

class CoaxialTests(unittest.TestCase):
    def test_simple_beam(self):
        a=ann('x','J1',0.,10.,-5.,15.,7850.)
        r=shaft_demand(a,(0.,10.),[(5.,100.)],10.,dict(C0_N=1000.),200000.,77000.)
        self.assertEqual(r['radial_reaction_triangle_N'],[50.,50.])
        self.assertEqual(r['max_bending_moment_triangle_Nmm'],250.)
    def test_report(self):
        r=read_json(ROOT/'results/cad_coaxial_shoulder_screen.json')
        parent=read_json(ROOT/'results/cad_shoulder_root_lightweight.json')
        by={(x['architecture'],x['case_id']):x for x in parent['cases'] if x['variant']=='combined'}
        self.assertEqual((r['case_count'],r['demand_count']),(8,64))
        self.assertEqual(len(r['cases']),8);self.assertEqual(r['actual_qualified_ids'],[])
        self.assertEqual({(x['design']['J2_bearing'],tuple(x['design']['J1_support_z_mm']),x['design']['sleeve_material_hypothesis']) for x in r['cases']},set(product(('61905-2RS1','61906-2RS1'),((-115.,-104.),(-116.,-102.)),('steel','aluminium'))))
        for c in r['cases']:
            self.assertEqual(len(c['annuli']),10);self.assertEqual(len(c['internal_pairs']),45)
            self.assertFalse(any(x['positive_volume_overlap'] for x in c['internal_pairs']))
            a,b=c['annuli'][:2]
            self.assertAlmostEqual(a['mass_kg'],math.pi*(8.5**2-6**2)*181.5*7850e-9)
            self.assertAlmostEqual(b['mass_kg'],math.pi*(b['ro']**2-100)*115.5*b['density']*1e-9)
            self.assertEqual({(x['architecture'],x['case_id']) for x in c['demands']},set(by))
            for d in c['demands']:
                p=by[d['architecture'],d['case_id']]
                self.assertAlmostEqual(d['shaft_only_carrier_replacement_kg'],p['total_allocated_mass_kg']-.05+a['mass_kg'])
                for rotor,shaft in (('J1',a),('J2',b)):
                    h=d[rotor];lo,hi=h['support_z_mm'];forces=h['point_force_hypotheses']
                    for z,actual in zip((hi,lo),h['radial_reaction_triangle_N']):
                        self.assertAlmostEqual(actual,sum(abs(z-x)*F/(hi-lo) for x,F in forces))
                    # Both load points are outside support span for J1;
                    # J2 has an internal load and an overhung load.
                    cut=sorted({lo,hi,*(z for z,F in forces)})
                    def per_load(z,x,F):
                        if x<=lo:return F*max(0.,z-x) if z<=lo else F*(lo-x)*max(0.,hi-z)/(hi-lo)
                        if x>=hi:return F*max(0.,x-z) if z>=hi else F*(x-hi)*max(0.,z-lo)/(hi-lo)
                        return F*max(0.,z-lo)*(hi-x)/(hi-lo) if z<=x else F*max(0.,hi-z)*(x-lo)/(hi-lo)
                    self.assertAlmostEqual(h['max_bending_moment_triangle_Nmm'],max(sum(per_load(z,x,F) for x,F in forces) for z in cut))
                    self.assertIsNone(h['actual_capacity'])
                self.assertIsNone(d['actual_revised_dynamics'])

if __name__=='__main__':unittest.main()
