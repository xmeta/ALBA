"""Matched sampled primitive diagnostics; not a continuous or physical proof."""
from itertools import combinations
from assembly_geometry import pose_assembly
from assembly_clearance import bounds, nominal_interfaces
from assembly_narrow_phase import diagnose, primitive_pair, POSITIVE, SEPARATED


def matched_pairs(before, after, changed, before_contacts=(), after_contacts=(), budget=25, extra_poses=()):
    """Use the same union of adaptive samples on both geometries.

    Never collapse intended interfaces into clearance. Record removed and
    added pairs separately rather than counting missing geometry as separation.
    """
    def inventory(g):
        parts={p['id']:p for p in g['components']}
        if len(parts)!=len(g['components']): raise ValueError('duplicate geometry ID')
        return parts
    b,a=inventory(before),inventory(after)
    changed=set(changed)
    if not changed or not changed<=set(b)|set(a): raise ValueError('changed identity')
    def pairs(parts):
        return {tuple(sorted(p)) for p in combinations(parts,2) if changed.intersection(p)}
    bp,ap=pairs(b),pairs(a)
    from assembly_geometry import joint_limits
    limits=joint_limits()
    poses=set()
    for q in extra_poses:
        if len(q)!=2 or not all(type(x) in (int,float) and lo<=x<=hi for x,(lo,hi) in zip(q,(limits['q1_deg'],limits['q2_deg']))):
            raise ValueError('extra pose outside joint limits')
        poses.add(tuple(q))
    for g in (before,after):
        d=diagnose(dict(candidate_id=g['candidate_id'],geometry=g),budget)
        poses.update(tuple(q) for q in d['sampled_poses_deg'])
    poses=sorted(poses)
    def collect(g,keys,contacts):
        intended={tuple(sorted(p)) for p in contacts}
        intended.update(tuple(sorted((r['male_id'],r['female_id']))) for r in nominal_interfaces(g)['checks'])
        out={p:dict(counts={},witnesses={},intended_interface=p in intended) for p in sorted(keys)}
        for q in poses:
            cs=inventory(pose_assembly(g,*q)); bs={k:bounds(v) for k,v in cs.items()}
            for (i,j),r in out.items():
                s=primitive_pair(cs[i],cs[j],bs[i],bs[j])
                r['counts'][s]=r['counts'].get(s,0)+1
                r['witnesses'].setdefault(s,list(q))
        return out
    x,y=collect(before,bp,before_contacts),collect(after,ap,after_contacts)
    common=sorted(bp&ap)
    def record(p):
        u,v=x.get(p),y.get(p)
        names=' '.join(p)
        if 'hold_elbow_post_' in names and ('link_fore_bridge' in names or 'link_pad_' in names):
            strategy='Route holding stator reaction outside the swept fore-link volume; review a rear or axially segregated load path.'
        elif 'reaction_collar' in names and ('hold_elbow_rotor' in names or 'hold_output_extension' in names):
            strategy='Resolve collar/rotor axial and radial clearance with actual fit, tolerance and collar strength.'
        elif 'base' in p and 'reaction_' in names:
            strategy='Check base clearance at the sampled shoulder pose and route support above the base envelope.'
        elif 'reaction_strut_' in names and 'fore_' in names:
            strategy='Keep the support column away from the folded fore-link swept volume and verify reaction beam stiffness.'
        else:
            strategy='Resolve actual geometry, tolerance, fastener/fit and load path.'
        return dict(pair=list(p),before=u,after=v,actual_interference=None,
            classification='matched' if u is not None and v is not None else 'added' if u is None else 'removed',
            required_resolution=strategy+' Stock overlap or unknown is not physical proof.')
    # Same pair population, same pose count; intended interface union held fixed
    # for the summary, but retain both flags and all positive results.
    unclassified=[p for p in common if not (x[p]['intended_interface'] or y[p]['intended_interface'])]
    def total(data,keys):
        return sum(data[p]['counts'].get(POSITIVE,0) for p in keys)
    rows=[record(p) for p in sorted(bp|ap)]
    return dict(poses_deg=[list(q) for q in poses],pose_count=len(poses),
        before_explicit_contacts=[list(p) for p in sorted({tuple(sorted(p)) for p in before_contacts})],
        after_explicit_contacts=[list(p) for p in sorted({tuple(sorted(p)) for p in after_contacts})],
        common_pair_count=len(common),matched_unclassified_pair_count=len(unclassified),
        added_pair_count=len(ap-bp),removed_pair_count=len(bp-ap),
        common_unclassified_positive_before=total(x,unclassified),
        common_unclassified_positive_after=total(y,unclassified),
        changed_intent_pair_count=sum(x[p]['intended_interface']!=y[p]['intended_interface'] for p in common),
        added_positive=total(y,ap-bp),removed_positive=total(x,bp-ap),
        added_unclassified_positive=total(y,[p for p in ap-bp if not y[p]['intended_interface']]),
        removed_unclassified_positive=total(x,[p for p in bp-ap if not x[p]['intended_interface']]),
        pairs=rows,actual_collision_free=None,
        scope='Union of deterministic adaptive samples; same pairs and intended-interface union for summary. Added/removed pairs separate; all positive/unknown observations retained.')
