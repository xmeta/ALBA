import math
import unittest
import numpy as np
from envelope import ROOT,load_model
from alba2_model import mass_matrix,coriolis_vector,gravity_vector
from elbow_stack import remote_torque_corotation
from system_trade import substitute,distal_torque,distal_box_bound,trajectory,sample,report

class SystemTradeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.m=load_model(ROOT/'config/nominal.toml')
    def test_mass_conservation(self):
        for s in (0,.5,1):
            a,r=substitute(self.m,.65,s)
            self.assertAlmostEqual(a.arm.m1+a.arm.m2,.65)
            self.assertGreater(r,0)
        a,_=substitute(self.m,.65,0);b,_=substitute(self.m,.65,1)
        self.assertGreater(b.arm.m1,a.arm.m1)
        self.assertAlmostEqual(b.arm.m1-a.arm.m1,a.arm.m2-b.arm.m2)
        for total,share in [(0,.5),(.65,1.01),(float('nan'),.5)]:
            with self.assertRaises(ValueError):substitute(self.m,total,share)
    def test_distal_against_existing_dynamics(self):
        for q,w,a in [(np.array([.4,-.6]),np.array([3.,-2.]),np.array([7.,-8.])),(np.zeros(2),np.zeros(2),np.zeros(2))]:
            t=(mass_matrix(self.m,q,5,include_motor=False)@a+coriolis_vector(self.m,q,w,5)+gravity_vector(self.m,q,5))[1]-self.m.drive.extra_inertia2*a[1]
            self.assertAlmostEqual(distal_torque(self.m,5,q,w,a),t)
        self.assertAlmostEqual(distal_torque(self.m,5,[.2,.2],[2,2],[3,3]),remote_torque_corotation(self.m,5,.2,3))
        self.assertAlmostEqual(distal_torque(self.m,5,[0,0],[0,0],[0,0]),10.33974)
    def test_box_bound(self):
        v=1.875*math.pi/3/.5;a=10/math.sqrt(3)*math.pi/3/.5**2
        upper=distal_box_bound(self.m,5,v,a,a)
        for delta in ((60,-60),(60,60),(60,0),(0,60)):
            q,w,acc=trajectory(.5,delta)
            self.assertLessEqual(np.max(np.abs(distal_torque(self.m,5,q,w,acc))),upper)
        rng=np.random.default_rng(42)
        q=rng.uniform(-math.pi,math.pi,(2000,2));w=rng.uniform(-v,v,(2000,2));acc=rng.uniform(-a,a,(2000,2))
        self.assertLessEqual(np.max(np.abs(distal_torque(self.m,5,q,w,acc))),upper)
    def test_upstream_setting_independence(self):
        a=sample(self.m,0,0,.65,(60,-60));b=sample(self.m,0,5,.65,(60,-60))
        self.assertEqual(a['sampled_remote_peak_Nm'],b['sampled_remote_peak_Nm'])
        self.assertNotEqual(a['motor_peak_Nm'],b['motor_peak_Nm'])
    def test_report_coverage(self):
        r=report(self.m);self.assertEqual(r['case_count'],15);self.assertEqual(len(r['nominal_balance_mismatch']),9)
        for c in r['cases']:
            for b in c['benchmarks']:
                self.assertEqual(len(b['moves']),4)
                for x in b['moves'].values():self.assertLessEqual(x['sampled_remote_peak_Nm'],b['distal_box_bound_Nm'])

if __name__=='__main__':unittest.main()
