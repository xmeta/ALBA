"""Exact in-process spur stop reuse; the scalar stop() remains the oracle.

Only physical inputs are grouped. Every original row and identity is
reconstructed in its original order; no rounding or candidate filtering.
No persistent cache. A new engine is instantiated per report.
"""
import json
import math
import time
import struct
from dataclasses import dataclass
from direct_drive_reference import coefficients
from spur_elbow_reference import ETA,stop

VERSION='alba-spur-stop-equivalence-v1'

def number_key(x):
    # Preserve type and IEEE sign of zero. Do not coerce integers to float.
    if type(x) is float and math.isfinite(x):return ('f',struct.pack('>d',x))
    if type(x) is int:return ('i',x)
    raise ValueError('nonfinite or nonnumeric stop input')

def numeric_key(values):
    return tuple(number_key(v) for v in values)

@dataclass(frozen=True)
class StopPlan:
    # Identity labels are deliberately separate from physics; restore all
    # four fields for each occurrence even when numerical inputs coincide.
    groups:tuple
    group_key:tuple
    occurrences:tuple
    scalar_inputs:tuple

    @classmethod
    def build(cls,motion):
        groups=[];keys=[];indices={};occurrences=[];scalar_inputs=[]
        for b in motion:
            if b['kind']!='stop' or len(b['V'])!=2 or len(b['a'])!=2:raise ValueError('stop box scope')
            physical=(b['payload_kg'],*b['V'],*b['a'])
            key=numeric_key(physical)
            if key not in indices:
                indices[key]=len(groups);groups.append(physical);keys.append(key)
            # Immutable snapshots; original canonical boxes use lists for
            # pose/ray; preserve those types in the emitted JSON.
            if type(b['pose']) is not list or type(b['ray']) is not list:raise ValueError('stop identity scope')
            numeric_key((b['setting_kg'],*b['pose'],*b['ray']))
            labels=(b['payload_kg'],b['setting_kg'],tuple(b['pose']),tuple(b['ray']))
            occurrences.append((indices[key],*labels))
            scalar_inputs.append((*labels,tuple(b['V']),tuple(b['a'])))
        if not occurrences:raise ValueError('empty stop plan')
        return cls(tuple(groups),tuple(keys),tuple(occurrences),tuple(scalar_inputs))

class StopReuse:
    def __init__(self,enabled=True,verify=False):
        if verify and not enabled:raise ValueError('audit requires reuse')
        self.enabled=enabled
        self.verify=verify
        self.optimized_seconds=0.
        self.oracle_seconds=0.
        self.audit_rows=0
        self.fore={}
        self.calls=0
        self.logical_rows=0
        self.physical_rows=0
        self.fore_hits=0
        self.fore_misses=0
        self.fore_kernel_evaluations=0

    @staticmethod
    def scalar(m,plan,N,J):
        rows=[]
        # Original ungrouped boxes, independently retained. The oracle
        # does not read the deduplicated group index or cached physics.
        for p,setting,pose,ray,V,a in plan.scalar_inputs:
            rows.append(stop(m,dict(payload_kg=p,setting_kg=setting,pose=list(pose),ray=list(ray),V=list(V),a=list(a)),N,J))
        return rows

    def evaluate(self,m,plan,N,J):
        start=time.perf_counter()
        self.calls+=1
        self.logical_rows+=len(plan.occurrences)
        if not self.enabled:
            rows=self.scalar(m,plan,N,J)
            self.oracle_seconds+=time.perf_counter()-start
            self.physical_rows+=len(rows)
            self.fore_kernel_evaluations+=len(rows)
            return rows
        # q2 depends only on these arm fields and ordered physical inputs.
        # q1 and rotor correction still depend on each candidate.
        u=m.arm
        key=(VERSION,numeric_key((u.L1,u.L2,u.tool_mass,u.m2,u.c2,u.I2)),plan.group_key)
        numeric_key((u.m1,u.c1,u.I1,N,J,ETA))
        coef={}
        for p,*_ in plan.groups:
            pk=number_key(p)
            if pk not in coef:coef[pk]=coefficients(m,p)
        if key in self.fore:
            q2s=self.fore[key];self.fore_hits+=1
        else:
            values=[]
            for p,v0,v1,a0,a1 in plan.groups:
                _,B,H,_,G2=coef[number_key(p)]
                values.append(B*a1+H*math.hypot(a0,v0**2)+G2)
            q2s=tuple(values);self.fore[key]=q2s
            self.fore_misses+=1;self.fore_kernel_evaluations+=len(values)
        physical=[]
        for (p,v0,v1,a0,a1),q2 in zip(plan.groups,q2s):
            A,_,H,G1,_=coef[number_key(p)]
            q1=A*a0+H*math.hypot(a1,v1**2)+G1
            physical.append((q1+q2+N*J*(a0+a1),(q2+1)/(N*ETA)+J*((1+N)*a0+N*a1),N*(v0+v1),q2+1))
        self.physical_rows+=len(physical)
        rows=[]
        for index,p,setting,pose,ray in plan.occurrences:
            q,motor,speed,t=physical[index]
            rows.append(dict(payload_kg=p,setting_kg=setting,pose=list(pose),ray=list(ray),
                shoulder_output_triangle_Nm=q,motor_shaft_triangle_Nm=motor,
                motor_relative_speed_triangle_rad_s=speed,transmitted_output_torque_triangle_Nm=t))
        self.optimized_seconds+=time.perf_counter()-start
        if self.verify:
            begin=time.perf_counter()
            expected=self.scalar(m,plan,N,J)
            self.oracle_seconds+=time.perf_counter()-begin
            self.audit_rows+=len(expected)
            # Byte comparison preserves JSON numeric type, signed zero,
            # ordering and first-tie witness identity. No tolerance.
            if json.dumps(rows,separators=(',',':'),allow_nan=False)!=json.dumps(expected,separators=(',',':'),allow_nan=False):
                raise ValueError('exact stop reuse differs from scalar oracle')
        return rows

    def statistics(self):
        return dict(version=VERSION,enabled=self.enabled,verified=self.verify,candidate_calls=self.calls,
            optimized_kernel_seconds=self.optimized_seconds,scalar_kernel_seconds=self.oracle_seconds,audited_rows=self.audit_rows,
            logical_stop_rows=self.logical_rows,physical_stop_evaluations=self.physical_rows,
            fore_cache_hits=self.fore_hits,fore_cache_misses=self.fore_misses,
            fore_kernel_evaluations=self.fore_kernel_evaluations,fore_cache_entries=len(self.fore))
