import math
import unittest
from itertools import product
from test_bracketed_shoulder import moment
from nested_shoulder import response
from coaxial_shoulder_screen import ann
from envelope import ROOT
from transmission_evidence_ledger import read_json

def signed_virtual(a,supports,x,at,E):
    lo,hi=supports
    cuts=sorted({a['z0'],a['z1'],lo,hi,x,at})
    f=lambda q:moment(q,x,lo,hi)*moment(q,at,lo,hi)
    return -sum((v-u)*(f(u)+4*f((u+v)/2)+f(v))/6 for u,v in zip(cuts,cuts[1:]))/(E*math.pi*(a['ro']**4-a['ri']**4)/4)

class NestedTests(unittest.TestCase):
    def test_response(self):
        a=ann('a','J1',0.,10.,0.,10.,7850.)
        self.assertAlmostEqual(abs(response(a,(0.,10.),5.,5.,200000.)),10**3/(48*200000*math.pi*10**4/4))
        self.assertAlmostEqual(response(a,(0.,10.),5.,0.,200000.),0.)
        self.assertAlmostEqual(response(a,(0.,10.),5.,10.,200000.),0.)
    def test_report(self):
        r=read_json(ROOT/'results/cad_nested_shoulder.json');root=read_json(ROOT/'results/cad_shoulder_root_lightweight.json')
        by={(x['architecture'],x['case_id']):x for x in root['cases'] if x['variant']=='combined'}
        self.assertEqual((r['case_count'],r['demand_count']),(8,320))
        self.assertEqual(r['actual_qualified_ids'],[])
        self.assertEqual({(x['outer_bearing'],x['nested_support_z_mm'],x['shaft_bore_radius_mm']) for x in r['cases']},set(product(('61808-2RS1','61908-2RS1'),(8.,12.),(6.,7.))))
        counts={k:0 for k in (1.,2.,3.)}
        for c in r['cases']:
            z=c['nested_support_z_mm'];a,b=c['annuli'][:2]
            self.assertEqual(len(c['annuli']),9);self.assertEqual(len(c['internal_pairs']),36)
            self.assertFalse(any(x['positive_volume_overlap'] for x in c['internal_pairs']))
            self.assertAlmostEqual(c['J2_sleeve_mass_kg'],math.pi*(20**2-15**2)*115.5*2810e-9)
            self.assertEqual(len(c['demands']),40)
            self.assertEqual({(x['architecture'],x['case_id'],x['primary_reaction_reference_N']) for x in c['demands']},{(*k,P) for k in by for P in (300.,600.,900.,1200.,1500.)})
            for d in c['demands']:
                p=by[d['architecture'],d['case_id']];F=max(x['planar_moving_mass_force_triangle_N'] for x in p['normal_root_loads']+[v['root_load'] for v in p['stops']])
                P=d['primary_reaction_reference_N'];T=(24*P+189*F)/(164+z)
                self.assertAlmostEqual(d['nested_transfer_triangle_N'],T)
                self.assertAlmostEqual(d['J1']['radial_reaction_triangle_N'][1],T)
                for i,other in enumerate((-36.75,-90.)):
                    R=sum(abs(other-x)*f/53.25 for x,f in ((-65.,P),(0.,800.),(z,T)))
                    self.assertAlmostEqual(d['J2']['radial_reaction_triangle_N'][i],R)
                inputs=[(-140.,P,True),(25.,F,True),(-65.,P,False),(0.,800.,False)]
                def point(at,kind):
                    ans=0.
                    for x,force,j in inputs:
                        f=(x+164)/(z+164) if j else 1.;y=z if j else x
                        u=(signed_virtual(a,(-164.,z),x,at,200000.) if j else 0.)+(at+164)/(z+164)*f*signed_virtual(b,(-90.,-36.75),y,z,70000.)
                        v=f*signed_virtual(b,(-90.,-36.75),y,at,70000.) if kind!='J1' else 0.
                        ans+=abs(u if kind=='J1' else v if kind=='J2' else u-v)*force
                    return ans
                self.assertAlmostEqual(d['J1_primary_point_deflection_triangle_mm'],point(-140.,'J1'))
                self.assertAlmostEqual(d['J1_terminal_point_deflection_triangle_mm'],point(25.,'J1'))
                self.assertAlmostEqual(d['J2_remote_point_deflection_triangle_mm'],point(0.,'J2'))
                self.assertAlmostEqual(d['nested_support_settlement_triangle_mm'],point(z,'J2'))
                for k in counts:counts[k]+=min(d['J1']['minimum_C0_radial_reference_ratio'],d['J2']['minimum_C0_radial_reference_ratio'])>k
                self.assertAlmostEqual(d['nested_support_relative_displacement_mm'],0.,places=10)
                for x in d['free_overlap_point_samples']:
                    self.assertAlmostEqual(x['relative_deflection_triangle_mm'],point(x['z_mm'],'relative'))
                    self.assertAlmostEqual(x['illustrative_gap_less_model_deflection_mm'],6.5-x['relative_deflection_triangle_mm'])
                self.assertIsNone(d['actual_continuous_running_clearance_mm'])
            self.assertFalse(c['actual_qualified'])
        self.assertEqual(counts,{1.:320,2.:160,3.:96})

if __name__=='__main__':unittest.main()
