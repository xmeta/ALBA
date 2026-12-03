"""Prepared trajectory terms and candidate-local matched torque reuse.

Retain the original signed() as the independent oracle. No change in
arithmetic association or dtype, no approximate equivalence keys.
"""
import time
import numpy as np
from direct_drive_reference import coefficients,signed
from spur_stop_reuse import numeric_key,number_key

VERSION='alba-shared-cycle-v1'

def model_key(m):
    a=m.arm
    return numeric_key((a.L1,a.L2,a.tool_mass,a.m1,a.c1,a.I1,a.m2,a.c2,a.I2,m.balancer.payload_compensation_fraction))

class PreparedCycles:
    def __init__(self,prepared):
        self.terms={}
        for p,move,delta,t,q,w,a in prepared:
            key=(id(q),id(w),id(a))
            if key in self.terms:raise ValueError('duplicate trajectory arrays')
            # Owned references keep identities live. These arrays are
            # report-local tracks() outputs, immutable throughout evaluation.
            for arr in (q,w,a):arr.setflags(write=False)
            d=q[:,0]-q[:,1];c=np.cos(d);s=np.sin(d)
            self.terms[key]=(q,w,a,c*a[:,1]+s*w[:,1]**2,
                c*a[:,0]-s*w[:,0]**2,np.cos(q[:,0]),np.cos(q[:,1]),
                w[:,1]-w[:,0])
        self.calls=0;self.computed=0;self.hits=0;self.audit_calls=0
        self.optimized_seconds=0.;self.oracle_seconds=0.

    def candidate(self,m,verify=False):
        return CandidateCycles(self,m,verify)

    def statistics(self):
        return dict(version=VERSION,track_count=len(self.terms),signed_requests=self.calls,
            signed_computations=self.computed,matched_reuse_hits=self.hits,
            audited_requests=self.audit_calls,optimized_signed_seconds=self.optimized_seconds,
            scalar_signed_seconds=self.oracle_seconds)

class CandidateCycles:
    def __init__(self,prepared,m,verify):
        self.prepared=prepared;self.model_key=model_key(m);self.verify=verify
        self.matched={};self.coefs={}

    def __call__(self,m,p,setting,drag,q,w,a):
        start=time.perf_counter();parent=self.prepared;parent.calls+=1
        # Scope is one exact model, including balancer fraction. The common
        # evaluator reconstructs the same model from the same ledger.
        if model_key(m)!=self.model_key:raise ValueError('candidate model changed')
        track=(id(q),id(w),id(a))
        if track not in parent.terms:raise ValueError('unknown trajectory')
        key=(track,numeric_key((p,setting,drag)))
        if key in self.matched:
            tau=self.matched.pop(key);parent.hits+=1
        else:
            pk=number_key(p)
            if pk not in self.coefs:self.coefs[pk]=coefficients(m,p)
            A,B,H,G1,G2=self.coefs[pk]
            _,_,_,h1,h2,c1,c2,rel=parent.terms[track]
            G=np.array([G1,G2])-9.81*m.balancer.payload_compensation_fraction*setting*np.array([m.arm.L1,m.arm.L2])
            D=np.where(np.abs(rel)>1e-8,drag*np.sign(rel),0.)
            tau=np.column_stack((A*a[:,0]+H*h1+G[0]*c1-D,
                B*a[:,1]+H*h2+G[1]*c2+D))
            parent.computed+=1
            # Only matched cycles are needed by the subsequent common
            # evaluator. At most 24 arrays for one candidate are retained.
            if number_key(p)==number_key(setting):
                tau.setflags(write=False)
                self.matched[key]=tau
        parent.optimized_seconds+=time.perf_counter()-start
        if self.verify:
            begin=time.perf_counter()
            expected=signed(m,p,setting,drag,q,w,a)
            parent.oracle_seconds+=time.perf_counter()-begin
            parent.audit_calls+=1
            if tau.dtype!=expected.dtype or tau.shape!=expected.shape or tau.tobytes()!=expected.tobytes():
                raise ValueError('shared signed torque differs from scalar oracle')
        return tau
