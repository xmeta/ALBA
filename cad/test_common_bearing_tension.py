import math
import unittest
from itertools import product
from common_bearing_tension import paired_at
from envelope import ROOT
from transmission_evidence_ledger import read_json

class CommonTests(unittest.TestCase):
    def test_paired_branches(self):
        g=dict(support_z_mm=[-10.,10.],root_z_mm=-22.,shaft_radii_mm=[8.5,6.])
        cat=dict(C0_N=2550.)
        self.assertEqual(paired_at(100.,0.,cat,g,0.)['equivalent_radial_screen_N'],100.)
        self.assertEqual(paired_at(100.,0.,cat,g,100.)['equivalent_radial_screen_N'],110.)
    def test_report(self):
        r=read_json(ROOT/'results/cad_common_bearing_tension.json')
        self.assertEqual((r['case_count'],r['interval_count'],r['fixed_point_count']),(28,1344,6720))
        self.assertEqual(len(r['summary']),240);self.assertEqual(r['actual_qualified_ids'],[])
        self.assertEqual(sum(x['architecture']=='cross' for x in r['cases']),12)
        light=read_json(ROOT/'results/cad_lightweight_subset.json')
        self.assertEqual({(x['case_id'],x['variant']) for x in r['cases'] if x['architecture']=='paired'},{(x['parent_case_id'],x['variant']) for x in light['cases'] if x['variant'] in ('control','pockets_shaft')})
        cross=read_json(ROOT/'results/cad_cross_roller_handoff.json')
        self.assertEqual({x['case_id'] for x in r['cases'] if x['architecture']=='cross'},{x['case_id'] for x in cross['cases']})
        parents={('paired',x['parent_case_id'],x['variant']):x for x in light['cases'] if x['variant'] in ('control','pockets_shaft')}
        parents.update({('cross',x['case_id'],'cross'):x for x in cross['cases']})
        summary={};points={};counts={}
        self.assertEqual(len({(x['architecture'],x['case_id'],x['variant']) for x in r['cases']}),28)
        for c in r['cases']:
            self.assertEqual(len(c['rows']),48);self.assertEqual({(x['span_reserve_N'],x['assumed_axial_N'],x['strict_ratio_reference']) for x in c['rows']},set(product((10.,25.,50.,100.),(0.,50.,100.),(None,2.,3.,5.))))
            identity=(c['architecture'],c['case_id'],c['variant']);p=parents[identity]
            self.assertEqual(c['total_allocated_mass_kg'],p['total_allocated_mass_kg'])
            self.assertEqual(c['worst_remote_torque_Nm'],max(x['bounds']['combined_remote_bound_Nm'] for x in p['conditions']))
            self.assertEqual(c['worst_distal_force_N'],max(x['bounds']['combined_force_bound_N'] for x in p['conditions']))
            if c['architecture']=='cross':
                self.assertEqual(c['catalogue'],p['catalogue']);self.assertEqual(c['geometry'],dict(ring_z_mm=p['design_key']['ring_z_mm'],root_z_mm=p['geometry']['root_z_mm']))
            else:
                small=p['bearing']=='61903-2RS1';self.assertEqual(c['catalogue']['C0_N'],2550 if small else 2320)
                self.assertEqual(c['geometry'],dict(support_z_mm=[-10.,10.] if small else [-12.,12.],root_z_mm=-22. if small else -24.,shaft_radii_mm=[8.5 if small else 10.,p['geometry']['shaft_bore_radius_mm']]))
            F=c['worst_distal_force_N'];B=c['worst_remote_torque_Nm']/(.220/math.pi)
            self.assertAlmostEqual(c['required_mean_boundary_N'],B)
            g=c['geometry'];C=c['catalogue']['C0_N']
            for a in c['rows']:
                slack,axial,k=(a[x] for x in ('span_reserve_N','assumed_axial_N','strict_ratio_reference'))
                lo=B+slack;hi=975.
                if c['architecture']=='paired':
                    s=g['support_z_mm'][1];offset=F*(31+s)/(2*s);root=abs(g['root_z_mm']);ro,ri=g['shaft_radii_mm']
                    if k is not None:hi=min(hi,C/k-offset,(C/k-.5*axial)/.6-offset)
                    def demand(P):return max(P+offset,.6*(P+offset)+.5*axial)
                else:
                    z=g['ring_z_mm'];dp=c['catalogue']['dp'];root=abs(g['root_z_mm']);ro=c['catalogue']['d']/2;ri=ro-3
                    slope=2+4*abs(z)/dp;intercept=F*(1+2*abs(31-z)/dp)+.44*axial
                    if k is not None:hi=min(hi,(C/k-intercept)/slope)
                    def demand(P):return slope*P+intercept
                self.assertAlmostEqual(a['open_lower_N'],lo);self.assertAlmostEqual(a['open_upper_N'],hi);self.assertEqual(a['nonempty'],lo<hi)
                count=counts.setdefault((c['architecture'],k),[0,0]);count[0]+=a['nonempty']
                self.assertEqual(len(a['fixed_points']),5)
                self.assertEqual({x['mean_N'] for x in a['fixed_points']},{300.,350.,400.,500.,600.})
                for b in a['fixed_points']:
                    P=b['mean_N'];E=demand(P);self.assertEqual(b['strict_interval_met'],lo<P<hi)
                    self.assertAlmostEqual(b['conditional_demand']['equivalent_radial_screen_N'],E)
                    self.assertAlmostEqual(b['conditional_demand']['reference_C0_over_screen'],C/E)
                    self.assertAlmostEqual(b['conditional_demand']['unnotched_root_bending_MPa'],(2*P*root+F*(31+root))/(math.pi*(ro**4-ri**4)/(4*ro)))
                    self.assertAlmostEqual(b['low_span_N'],P-B);self.assertAlmostEqual(b['high_span_N'],P+B)
                    self.assertAlmostEqual(b['reaction_reference_margin_N'],2000-2*P)
                    key=(slack,axial,k,P);summary[key]=summary.get(key,0)+b['strict_interval_met'];count[1]+=b['strict_interval_met']
                    points.setdefault(key,{})[identity]=b['strict_interval_met']
                if lo<hi:
                    self.assertAlmostEqual(a['feasible_lower_boundary_reference']['equivalent_radial_screen_N'],demand(lo))
                    self.assertAlmostEqual(a['midpoint_demand']['equivalent_radial_screen_N'],demand((lo+hi)/2))
                else:self.assertIsNone(a['feasible_lower_boundary_reference']);self.assertIsNone(a['midpoint_demand'])
        self.assertEqual(counts,{('paired',None):[192,816],('paired',2.):[192,816],('paired',3.):[192,816],('paired',5.):[72,48],('cross',None):[144,612],('cross',2.):[144,564],('cross',3.):[116,320],('cross',5.):[48,180]})
        self.assertEqual({tuple(x[k] for k in ('span_reserve_N','assumed_axial_N','strict_ratio_reference','mean_N')) for x in r['summary']},set(summary))
        for x in r['summary']:
            key=tuple(x[k] for k in ('span_reserve_N','assumed_axial_N','strict_ratio_reference','mean_N'))
            self.assertEqual(x['passing_count'],summary[key]);self.assertEqual(len(x['points']),28)
            self.assertEqual({(y['architecture'],y['case_id'],y['variant']):y['met'] for y in x['points']},points[key])

if __name__=='__main__':unittest.main()
