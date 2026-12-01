import itertools
import math
import unittest
import numpy as np
from envelope import ROOT,load_model
from alba2_model import mass_matrix,coriolis_vector,gravity_vector
from elbow_stack import remote_torque_corotation
from system_trade import substitute,distal_torque,distal_box_bound,trajectory,sample,report
from mass_budget import ledger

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
    def test_mass_first_second_moments(self):
        # independent origin moments: the concentrated components are centered
        # at the elbow, not the shoulder for upper ownership.
        removed={('upper','tip block/insert'),('fore','root block/insert'),('fore','elbow pulley/hub/bearing rotating set')}
        rows=[r for r in ledger(self.m) if r['owner'] in ('upper','fore') and (r['owner'],r['name']) not in removed]
        for total,share in itertools.product((.55,.60,.65,.70,.75),(0.,.5,1.)):
            alt,_=substitute(self.m,total,share)
            residual=total-sum(r['mass_kg'] for r in rows)
            for owner,w,x,m,c,I in [('upper',share,.24,alt.arm.m1,alt.arm.c1,alt.arm.I1),('fore',1-share,0.,alt.arm.m2,alt.arm.c2,alt.arm.I2)]:
                rr=[r for r in rows if r['owner']==owner]
                added=residual*w
                self.assertAlmostEqual(m,sum(r['mass_kg'] for r in rr)+added,places=12)
                self.assertAlmostEqual(m*c,sum(r['mass_kg']*r['x_m'] for r in rr)+added*x,places=12)
                self.assertAlmostEqual(I+m*c*c,sum(r['I_com_kgm2']+r['mass_kg']*r['x_m']**2 for r in rr)+added*(x*x+.035**2),places=12)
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
        r=report(self.m);self.assertEqual(r['case_count'],15)
        actual=[]
        for c in r['cases']:
            for b in c['benchmarks']:
                for name,x in b['moves'].items():
                    actual.append((c['moving_mass_kg'],c['upper_share'],b['payload_kg'],b['T_s'],name))
                    self.assertLessEqual(x['sampled_remote_peak_Nm'],b['distal_box_bound_Nm'])
                    self.assertIs(x['passes_existing_peak_model'],True)
        expected={(mass,share,p,T,move) for mass,share,(p,T),move in itertools.product((.55,.60,.65,.70,.75),(0.,.5,1.),((3.,.5),(5.,.65)),('corotation','counterrotation','shoulder_only','forearm_only'))}
        self.assertEqual(len(actual),120);self.assertEqual(set(actual),expected)
        self.assertEqual(len(r['nominal_balance_mismatch']),9)
        self.assertEqual({(x['payload_kg'],x['setting_kg']) for x in r['nominal_balance_mismatch']},set(itertools.product((0.,3.,5.),repeat=2)))
        self.assertTrue(all(x['passes_existing_peak_model'] is True for x in r['nominal_balance_mismatch']))
        self.assertEqual(r['guard_summary'],dict(matched_passes=120,matched_count=120,mismatch_passes=9,mismatch_count=9))
        self.assertEqual(r['guard_configuration'],dict(bus_voltage_V=40.,allowed_bus_voltage_V=[40.,50.4],peak_motor_torque_Nm=12.,link_absolute_speed_rad_s=2*math.pi*2,motor_speed_rad_s=[3*2*math.pi*2,2.5*2*math.pi*2],positive_power_ceiling_W=2600.,pulse_current_A=60.,regen_sink_power_W=1500.,comparison_slack=1e-8))

if __name__=='__main__':unittest.main()
