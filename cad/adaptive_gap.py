"""Continuous gap certificates for a rotating planar capsule against a fixed one.
Only represented extruded capsules; no manufacturing tolerance or deformation.
"""
import math
from envelope import clearance, length, sub


def certify(gap, radius_mm, axial_gap, lo=-150., hi=150., threshold=3., max_depth=12):
    """Midpoint Lipschitz lower bounds. Strict sample violation, proven or unknown.
    radius bounds displacement of the rotating *centerline*; radius of the
    capsule itself is invariant in the distance formula. All angles degrees.
    """
    if not all(math.isfinite(x) for x in (radius_mm,axial_gap,lo,hi,threshold)) or radius_mm<0 or not lo<=hi or max_depth<0:
        raise ValueError('invalid certificate inputs')
    cache={}
    def g(q):
        if q not in cache:
            v=gap(q)
            if not math.isfinite(v): raise ValueError('nonfinite gap')
            cache[q]=v
        return cache[q]
    # Preserve a bound over the entire interval even when stopping early.
    stack=[(lo,hi,0)]; leaves=[]; violated=False; unresolved=False
    g(lo); g(hi)
    while stack:
        a,b,d=stack.pop(); mid=(a+b)/2
        lower=max(axial_gap,g(mid)-radius_mm*math.radians((b-a)/2))
        if lower>=threshold:
            leaves.append(lower)
        elif min(g(a),g(mid),g(b))<threshold:
            violated=True; leaves.append(lower)
        elif d>=max_depth:
            unresolved=True; leaves.append(lower)
        else:
            stack.extend(((a,mid,d+1),(mid,b,d+1)))
    sample=min(cache.values())
    status='VIOLATION_SAMPLE' if violated or sample<threshold else ('UNPROVEN' if unresolved else 'PROVEN_PROXY')
    return dict(status=status,lower_mm=min(leaves),sample_min_mm=sample,samples=len(cache))


def moving_radius(part, origin):
    return max(length(sub(part.a,origin)),length(sub(part.b,origin)))
