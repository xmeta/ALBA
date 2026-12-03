import json
import unittest
from dataclasses import replace
import numpy as np
from envelope import ROOT,load_model
from direct_drive_reference import signed
from harmonized_mechanical_front import tracks
from spur_elbow_reference import normal
from shared_cycle_kernel import PreparedCycles

class SharedCycleTests(unittest.TestCase):
    def test_normal_and_common_torque_equivalence(self):
        m=load_model(ROOT/'config/nominal.toml')
        prepared=tracks();engine=PreparedCycles(prepared)
        self.assertEqual(len(engine.terms),8)
        for model,N,J in ((m,2,.00016),(replace(m,arm=replace(m.arm,m1=m.arm.m1+.13,m2=m.arm.m2+.04)),5,.000529)):
            provider=engine.candidate(model,True)
            expected=normal(model,N,J,prepared)
            got=normal(model,N,J,prepared,signed_fn=provider)
            self.assertEqual(json.dumps(expected,allow_nan=False),json.dumps(got,allow_nan=False))
            self.assertEqual(len(provider.matched),24)
            for p,move,delta,t,q,w,a in prepared:
                self.assertFalse(q.flags.writeable);self.assertFalse(w.flags.writeable);self.assertFalse(a.flags.writeable)
                for D in (0.,.25,1.):
                    tau=provider(model,p,p,D,q,w,a)
                    original=signed(model,p,p,D,q,w,a)
                    self.assertEqual(tau.dtype,original.dtype)
                    self.assertEqual(tau.tobytes(),original.tobytes())
            self.assertFalse(provider.matched)
        stats=engine.statistics()
        self.assertEqual((stats['signed_requests'],stats['signed_computations'],stats['matched_reuse_hits'],stats['audited_requests']),(192,144,48,192))

    def test_scope_and_typed_keys(self):
        m=load_model(ROOT/'config/nominal.toml');prepared=tracks()
        e=PreparedCycles(prepared);p,_,_,_,q,w,a=prepared[0]
        c=e.candidate(m,True)
        c(m,p,p,0.,q,w,a)
        # Signed zero is not a cache hit even if both outputs coincide.
        c(m,p,p,-0.,q,w,a)
        self.assertEqual(e.statistics()['matched_reuse_hits'],0)
        self.assertEqual(len(c.matched),2)
        c(m,p,p,0.,q,w,a)
        self.assertEqual(e.statistics()['matched_reuse_hits'],1)
        with self.assertRaises(ValueError):c(replace(m,arm=replace(m.arm,I2=np.nextafter(m.arm.I2,np.inf).item())),p,p,0.,q,w,a)
        with self.assertRaises(ValueError):c(replace(m,balancer=replace(m.balancer,payload_compensation_fraction=.1)),p,p,0.,q,w,a)
        with self.assertRaises(ValueError):c(m,p,p,0.,q.copy(),w,a)
        with self.assertRaises(ValueError):c(m,p,p,True,q,w,a)
        with self.assertRaises(ValueError):c(m,p,p,float('nan'),q,w,a)
        with self.assertRaises(ValueError):q[0,0]=0.
        with self.assertRaises(ValueError):PreparedCycles(prepared+prepared)

if __name__=='__main__':unittest.main()
