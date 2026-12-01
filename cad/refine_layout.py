"""Continuous lower bounds for represented proxy pairs and elbow support screening.

No change to nominal geometry, mass ledger, released travel, or hardware gates.
The one-mm gap debit is an explicit sensitivity assumption, NOT a tolerance stack.
"""
from dataclasses import dataclass, replace, asdict
from pathlib import Path
import argparse
import itertools
import json
import math
import numpy as np
from envelope import (ROOT, load_model, assembly, clearance, PAIRS, add, mul,
                      normal, unit, scad)
from scope import validate_scope
from alba2_model import simulate_corotation


@dataclass(frozen=True)
class Layout:
    spar_offset_mm: float = 18.
    spar_trim_mm: float = 48.
    forearm_z_mm: float = 35.


FIXED = frozenset(('primary1', 'primary2', 'motor1', 'motor2'))
UPPER = frozenset(('upper', 'remote_end', 'remote_span'))
CANDIDATES = {
    'baseline_offset': Layout(),
    'trim_only': Layout(18., 51., 35.),
    'reduced_chord_and_offset': Layout(17., 51., 30.),
}


def candidate_parts(m, q1, q2, layout):
    validate_scope(m)
    L = 1000*m.arm.L1
    r = 1000*m.geometry.upper_spar_radius
    if not all(math.isfinite(v) for v in asdict(layout).values()):
        raise ValueError('nonfinite layout')
    if not (r < layout.spar_offset_mm < L/2 and 0 < layout.spar_trim_mm < L/2):
        raise ValueError('invalid spar proxy')
    if layout.forearm_z_mm < 0:
        raise ValueError('only positive axial offset is screened')
    parts = assembly(m, q1, q2, layout.forearm_z_mm)
    u = unit(q1)
    for i, p in enumerate(parts):
        if p.group == 'upper':
            sign = -1 if p.name == 'upper-1' else 1
            off = mul(normal(u), sign*layout.spar_offset_mm)
            parts[i] = replace(p, a=add(mul(u, layout.spar_trim_mm), off),
                               b=add(mul(u, L-layout.spar_trim_mm), off))
    return parts


def pair_lower_bounds(m, layout):
    """At every real q1/q2, gap >= reported bound (represented geometry only).

    Fixed pairs are invariant; upper/remote pairs rigidly co-rotate about O.
    For all other pairs axial intervals are invariant, and the signed axial
    separation is a lower bound on envelope.clearance by its definition.
    No angular sampling is used. Unknown groups fail closed.
    """
    return represented_pair_lower_bounds(candidate_parts(m, 0., 0., layout))


def represented_pair_lower_bounds(parts):
    """Shared pair proof for explicitly audited proxy motion groups at zero pose.

    Callers must preserve group membership, invariant axial lanes, and
    fixed/common-rigid motion assumptions of pair_lower_bounds.
    """
    rows = []
    for a, b in itertools.combinations(parts, 2):
        groups = frozenset((a.group, b.group))
        if groups not in PAIRS:
            continue
        if groups <= FIXED:
            gap, method = clearance(a,b), 'fixed invariant'
        elif groups <= UPPER:
            gap, method = clearance(a,b), 'common rigid rotation'
        elif groups <= (FIXED | UPPER | {'fore'}):
            gap = abs(a.z-b.z)-a.half-b.half
            method = 'invariant axial lower bound'
        else:
            raise ValueError('unclassified motion group')
        rows.append({'pair':' / '.join(sorted((a.name,b.name))), 'lower_bound_mm':gap, 'method':method})
    if len(rows) != 85 or len({r['pair'] for r in rows}) != len(rows):
        raise ValueError('represented pair coverage changed; re-audit proof')
    return sorted(rows, key=lambda r:(r['lower_bound_mm'],r['pair']))


def spar_bending(m, layout):
    """Ideal longitudinal E*I of two tubes; no webs, shear lag or joints."""
    ro = m.geometry.upper_spar_radius
    ri = ro-.001  # nominal 20/18 mm tube
    A = math.pi*(ro**2-ri**2)
    I = math.pi/4*(ro**4-ri**4)
    E = 100e9
    ei = lambda d:2*E*(I+A*d*d)
    return {'ideal_EI_Nm2':ei(layout.spar_offset_mm/1000),
            'relative_to_nominal':ei(layout.spar_offset_mm/1000)/ei(m.geometry.upper_spar_center_offset),
            'proxy_centerline_span_mm':m.arm.L1*1000-2*layout.spar_trim_mm}


def support_reactions(force, z_load, z_a, z_b):
    """Reaction vectors for a transverse point force on ideal pin supports.

    All z in m, force in N. Negative reactions are allowed (overhang).
    No thrust, preload, drive torque, stress or bearing lifetime is inferred.
    """
    if not (math.isfinite(z_a) and math.isfinite(z_b) and math.isfinite(z_load) and z_b > z_a):
        raise ValueError('invalid support stack')
    f=np.asarray(force,dtype=float)
    if f.shape != (2,) or not np.all(np.isfinite(f)):
        raise ValueError('force must be a finite transverse 2-vector')
    return -(z_b-z_load)/(z_b-z_a)*f, -(z_load-z_a)/(z_b-z_a)*f


def forearm_resultants(m, payload, q, dq, ddq):
    """Force of distal mass on its ideal support, in co-rotation only."""
    q,dq,ddq = (np.asarray(x,dtype=float) for x in (q,dq,ddq))
    if q.ndim != 1 or q.shape != dq.shape or q.shape != ddq.shape:
        raise ValueError('expected equal one-dimensional trajectories')
    u=np.column_stack((np.cos(q),np.sin(q)))
    v=np.column_stack((-np.sin(q),np.cos(q)))
    acc = -dq[:,None]**2*u + ddq[:,None]*v
    mass = m.arm.m2+m.arm.tool_mass+payload
    first_moment = m.arm.m2*(m.arm.L1+m.arm.c2)+(m.arm.tool_mass+payload)*(m.arm.L1+m.arm.L2)
    F = mass*np.array([0.,-9.81])-first_moment*acc
    return F


def elbow_load_screen(m, layout):
    """Planar forearm + TCP inertial/gravity resultant at offset z.

    Co-rotation benchmark samples only. Combine independently with 2 kN
    remote-belt proof force at z=0 via triangle inequality, not a predicted
    simultaneous operating load. Model assumes the whole forearm and TCP
    resultant acts at the candidate axial lane; actual load path remains OPEN.
    Base balancer forces and their bearing reactions are omitted; this is
    not an upper bound on the actual assembled bearing load.
    """
    rows=[]
    for payload,T in [(3.,.5),(5.,.65)]:
        _,q,dq,ddq,_ = simulate_corotation(m,payload,60.,T)
        mass = m.arm.m2+m.arm.tool_mass+payload
        F = forearm_resultants(m,payload,q,dq,ddq)
        fmax=float(np.max(np.linalg.norm(F,axis=1)))
        z=layout.forearm_z_mm/1000
        for spacing in [20.,30.,40.]:
            a,b=-spacing/2000,spacing/2000
            ra,rb=support_reactions([fmax,0.],z,a,b)
            ba,bb=support_reactions([m.belts.remote_proof_reaction,0.],0.,a,b)
            rows.append(dict(payload_kg=payload,move_s=T,bearing_spacing_mm=spacing,
                             sampled_fore_resultant_peak_N=fmax,
                             sampled_offset_moment_peak_Nm=fmax*z,
                             static_offset_moment_Nm=mass*9.81*z,
                             independent_proof_plus_sampled_bound_N=[float(np.linalg.norm(ra)+np.linalg.norm(ba)),float(np.linalg.norm(rb)+np.linalg.norm(bb))]))
    return rows


def report(m):
    rows=[]; threshold=m.geometry.link_belt_separation_min*1000
    for name,l in CANDIDATES.items():
        bounds=pair_lower_bounds(m,l)
        gap=bounds[0]['lower_bound_mm']
        rows.append(dict(name=name,layout=asdict(l),pair_count=len(bounds),
                         continuous_proxy_lower_bound_mm=gap, gap_after_1mm_debit_mm=gap-1.,
                         meets_proxy_target_with_debit=gap-1.>=threshold,
                         pairs=bounds,bending=spar_bending(m,l),elbow=elbow_load_screen(m,l)))
    return dict(status='CONCEPT_SCREEN_ONLY_OPEN', threshold_mm=threshold,
                debit_mm=1., scope='All real angles for enumerated proxy pairs only; no claim for omitted parts or actual tolerances. Elbow load and EI are separate preliminary screens.',variants=rows)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--report',type=Path,default=ROOT/'results/cad_refined_layout.json')
    ap.add_argument('--scad',type=Path,default=ROOT/'cad/refined_folded_pose.scad')
    args=ap.parse_args(); m=load_model(ROOT/'config/nominal.toml')
    args.report.write_text(json.dumps(report(m),indent=2)+'\n')
    args.scad.write_text(scad(candidate_parts(m,30.,-150.,CANDIDATES['reduced_chord_and_offset'])))

if __name__=='__main__': main()
