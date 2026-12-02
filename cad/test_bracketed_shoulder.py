import math
import unittest
from bracketed_shoulder import elastic_point,primary_budget
from coaxial_shoulder_screen import ann
from envelope import ROOT
from transmission_evidence_ledger import read_json

def moment(z,x,lo,hi):
    # Unit point force moment diagram, independent piecewise form.
    if x<=lo:return -max(0.,z-x) if z<=lo else -(lo-x)*max(0.,hi-z)/(hi-lo)
    if x>=hi:return -max(0.,x-z) if z>=hi else -(x-hi)*max(0.,z-lo)/(hi-lo)
    return max(0.,z-lo)*(hi-x)/(hi-lo) if z<=x else max(0.,hi-z)*(x-lo)/(hi-lo)

def virtual(a,lo,hi,forces,at):
    EI=200000*math.pi*(a['ro']**4-a['ri']**4)/4
    out=0.
    for x,F in forces:
        cuts=sorted({a['z0'],a['z1'],lo,hi,x,at})
        f=lambda z:moment(z,x,lo,hi)*moment(z,at,lo,hi)
        out+=abs(F*sum((b-a)*(f(a)+4*f((a+b)/2)+f(b))/6 for a,b in zip(cuts,cuts[1:]))/EI)
    return out

class BracketTests(unittest.TestCase):
    def test_midspan(self):
        a=ann('x','J1',0.,10.,0.,10.,7850.)
        self.assertAlmostEqual(elastic_point(a,(0.,10.),[(5.,100.)],5.,200000.),100*10**3/(48*200000*math.pi*10**4/4))
    def test_invalid_and_empty(self):
        a=ann('x','J1',0.,10.,0.,10.,7850.)
        for supports,at,E in (((0.,0.),5.,200000.),((0.,10.),11.,200000.),((0.,10.),5.,0.)):
            with self.assertRaises(ValueError):elastic_point(a,supports,[(5.,100.)],at,E)
        with self.assertRaises(ValueError):primary_budget((0.,0.),1.,2550.,2.)
        self.assertFalse(primary_budget((-115.,-104.),200.,2550.,2.)['nonempty'])
    def test_report(self):
        r=read_json(ROOT/'results/cad_bracketed_shoulder.json')
        self.assertEqual((r['case_count'],r['demand_count']),(8,320))
        self.assertEqual(len(r['cases']),8);self.assertEqual(r['actual_qualified_ids'],[])
        parent=read_json(ROOT/'results/cad_shoulder_root_lightweight.json')
        by={(x['architecture'],x['case_id']):x for x in parent['cases'] if x['variant']=='combined'}
        self.assertEqual(len({(x['layout'],x['shaft_bore_radius_mm']) for x in r['cases']}),8)
        counts={str(k):0 for k in (1.,2.,3.)}
        for c in r['cases']:
            a=c['annuli'][0];lo,hi=c['J1_support_z_mm']
            self.assertEqual(len(c['internal_pairs']),45);self.assertFalse(any(x['positive_volume_overlap'] for x in c['internal_pairs']))
            self.assertAlmostEqual(c['J1_shaft_mass_kg'],math.pi*(8.5**2-c['shaft_bore_radius_mm']**2)*(25-a['z0'])*7850e-9)
            self.assertEqual(len(c['demands']),40)
            self.assertEqual({(x['architecture'],x['case_id'],x['primary_reaction_reference_N']) for x in c['demands']},{(*k,P) for k in by for P in (300.,600.,900.,1200.,1500.)})
            for d in c['demands']:
                p=by[d['architecture'],d['case_id']];F=max(z['planar_moving_mass_force_triangle_N'] for z in p['normal_root_loads']+[y['root_load'] for y in p['stops']])
                P=d['primary_reaction_reference_N'];forces=[(-140.,P),(25.,F)]
                self.assertAlmostEqual(d['moving_force_reference_N'],F)
                self.assertAlmostEqual(d['primary_point_deflection_triangle_mm'],virtual(a,lo,hi,forces,-140.))
                self.assertAlmostEqual(d['terminal_point_deflection_triangle_mm'],virtual(a,lo,hi,forces,25.))
                R=max(sum(abs(z-x)*v/(hi-lo) for x,v in forces) for z in (lo,hi))
                self.assertAlmostEqual(d['J1']['minimum_C0_radial_reference_ratio'],2550/R)
                for k in counts:
                    self.assertEqual(d['ratio_reference_met'][k],2550/R>float(k));counts[k]+=d['ratio_reference_met'][k]
                for interval in d['primary_reference_intervals']:
                    k=interval['ratio'];U=interval['strict_upper_N']
                    self.assertEqual(interval['nonempty'],max(abs(z-25)*F/(hi-lo) for z in (lo,hi))<2550/k)
                    self.assertEqual(U is not None,interval['nonempty'])
                    if U is not None:
                        RR=max(sum(abs(z-x)*v/(hi-lo) for x,v in ((-140.,U),(25.,F))) for z in (lo,hi))
                        self.assertAlmostEqual(RR,2550/k)
                if P==1500.:
                    self.assertEqual(d['J1']['minimum_C0_radial_reference_ratio']>1.,c['brackets_primary'])
                self.assertIsNone(d['actual_operating_limit_N'])
            self.assertFalse(c['actual_qualified'])
        self.assertEqual(counts,{'1.0':200,'2.0':160,'3.0':96})

if __name__=='__main__':unittest.main()
