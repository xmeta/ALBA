import math
import unittest
import numpy as np
from envelope import ROOT,load_model,clearance
from integrated_elbow import report,rectangle,box_proxy,model_from_rows,resultant_peak,retained,components,CHOICES
from evidence_contract import load_evidence,case_key,stable_id,digest
from system_trade import trajectory

class IntegratedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m=load_model(ROOT/'config/nominal.toml');cls.r=report(cls.m,ROOT/'results')
    def test_stock_geometry_and_mass(self):
        b=rectangle('b','upper',10,30,-5,5,0,6)
        self.assertAlmostEqual(b['mass_kg'],20*10*6*2810e-9)
        self.assertAlmostEqual(b['x_m'],.020)
        self.assertAlmostEqual(b['I_com_kgm2'],b['mass_kg']*(.020**2+.010**2)/12)
        for dx,dy in ((8,10),(70,44)):
            b=rectangle('b','fore',-4,dx-4,-5,dy-5,30,36)
            from envelope import point_seg
            for a in (-150.,-21.3,0.,75.,150.):
                p=box_proxy(b,240.,a);t=math.radians(a)
                for x in (-4,dx-4):
                    for y in (-5,dy-5):
                        pt=(240+x*math.cos(t)-y*math.sin(t),x*math.sin(t)+y*math.cos(t))
                        self.assertLessEqual(point_seg(pt,p.a,p.b),p.r+1e-10)
    def test_source_allocation_and_moments(self):
        src,_=load_evidence(ROOT/'results')
        self.assertEqual(len(self.r['candidates']),3)
        for (kind,key),c in zip(CHOICES,self.r['candidates']):
            row=next(x for x in src[kind]['cases'] if case_key(kind,x)==key)
            self.assertEqual(c['parent_id'],stable_id(kind,key))
            self.assertEqual(c['concept_id'],'attachment-'+digest(c['concept_key']))
            self.assertAlmostEqual(c['whole_arm_allocated_mass_kg'],sum(x['mass_kg'] for x in retained(self.m))+row['subtotal_kg']+c['attachment_stock_mass_kg'])
            for owner,field in [('upper','upper_mass_com_I'),('fore','fore_mass_com_I')]:
                rr=[x for x in c['mass_ledger'] if x['owner']==owner];m,x,I=c[field]
                self.assertAlmostEqual(m,sum(a['mass_kg'] for a in rr));self.assertAlmostEqual(m*x,sum(a['mass_kg']*a['x_m'] for a in rr))
                self.assertAlmostEqual(I+m*x*x,sum(a['I_com_kgm2']+a['mass_kg']*(a['x_m']**2+a.get('y_m',0.)**2) for a in rr))
    def test_locked_model(self):
        from dataclasses import replace
        with self.assertRaises(ValueError):report(replace(self.m,arm=replace(self.m.arm,m1=.31)),ROOT/'results')
    def test_off_grid_attachment_pairs(self):
        from dataclasses import replace
        from refine_layout import CANDIDATES,candidate_parts
        for c in self.r['candidates']:
            g=c['clearance'];bounds={x['pair']:x['lower_mm'] for x in g['pairs']}
            for q1,q2 in ((-113.1,-150.),(39.2,-83.7),(0.,0.),(86.5,73.1),(120.,150.)):
                old=candidate_parts(self.m,q1,q2,CANDIDATES['reduced_chord_and_offset']);t=math.radians(q1)
                def rot(p):return (p[0]*math.cos(t)-p[1]*math.sin(t),p[0]*math.sin(t)+p[1]*math.cos(t))
                new=[box_proxy(b,240.,q2) for b in c['attachment_boxes']]
                all_parts={p.name:p for p in old+[replace(p,a=rot(p.a),b=rot(p.b)) for p in new]}
                for pair,bound in bounds.items():
                    a,b=pair.split(' / ');self.assertGreaterEqual(clearance(all_parts[a],all_parts[b])+1e-8,bound,pair)
    def test_static_resultant(self):
        self.assertAlmostEqual(resultant_peak(self.m,5.,.65,(0,0)),(self.m.arm.m2+self.m.arm.tool_mass+5)*9.81)
    def test_common_task_and_clearance(self):
        for c in self.r['candidates']:
            self.assertEqual(c['physical_gates'],'OPEN');self.assertIsNone(c['complete_machine_cost_JPY'])
            self.assertEqual({(b['payload_kg'],b['T_s']) for b in c['benchmarks']},{(3.,.5),(5.,.65)})
            for b in c['benchmarks']:
                self.assertEqual(set(b['moves']),{'corotation','counterrotation','shoulder_only','forearm_only'})
                for v in b['moves'].values():
                    self.assertTrue(v['passes_existing_peak_model']);self.assertLessEqual(v['sampled_remote_peak_Nm'],b['distal_box_bound_Nm'])
            g=c['clearance'];self.assertEqual(g['added_pair_count'],67);self.assertEqual(len({r['pair'] for r in g['pairs']}),67)
            self.assertEqual(g['status'],'PROVEN_PROXY');self.assertGreaterEqual(g['lower_mm'],3.)
            self.assertGreaterEqual(g['old_pair_lower_mm'],4.)

if __name__=='__main__':unittest.main()
