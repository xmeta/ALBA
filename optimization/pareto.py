"""Exact finite-set Pareto ranking for one declared comparison profile.

This is research ranking, not a release authority. No scalar score or rounding.
A failed exploratory screen and an OPEN physical gate are distinct states.
"""
import math

ISSUE_GROUPS=tuple(str(i) for i in range(1,10))


def _number(x):
    return type(x) in (int,float) and math.isfinite(x)


def dominates(a,b,objectives):
    """a dominates b iff no worse on every objective, better on at least one."""
    if not objectives or any(d not in ('min','max') for d in objectives.values()):
        raise ValueError('invalid objective directions')
    if any(not _number(v.get(k)) for v in (a,b) for k in objectives):
        raise ValueError('missing/nonfinite objective')
    x=[a[k] if d=='min' else -a[k] for k,d in objectives.items()]
    y=[b[k] if d=='min' else -b[k] for k,d in objectives.items()]
    return all(i<=j for i,j in zip(x,y)) and any(i<j for i,j in zip(x,y))


def _dominance_witnesses(eligible,objectives):
    """Exact dominance using sorted objective groups and Python integer bitsets.

    No float coercion, tolerance, or loss of integer precision. Bit indices
    are sorted IDs, so each witness list is emitted in canonical order.
    Every eligible candidate, including ties, retains its original identity.
    """
    ordered=sorted(eligible,key=lambda c:c['id'])
    n=len(ordered)
    if not n:return {}
    weak=[(1<<n)-1]*n
    strict=[0]*n
    for key,direction in objectives.items():
        values=[c['metrics'][key] for c in ordered]
        order=sorted(range(n),key=values.__getitem__,reverse=direction=='max')
        prefix=0
        start=0
        while start<n:
            end=start+1
            value=values[order[start]]
            group=1<<order[start]
            while end<n and values[order[end]]==value:
                group|=1<<order[end]
                end+=1
            inclusive=prefix|group
            for pos in order[start:end]:
                weak[pos]&=inclusive
                strict[pos]|=prefix
            prefix=inclusive
            start=end
    witnesses={}
    for i,c in enumerate(ordered):
        bits=weak[i]&strict[i]
        ids=[]
        while bits:
            bit=bits&-bits
            ids.append(ordered[bit.bit_length()-1]['id'])
            bits^=bit
        witnesses[c['id']]=ids
    return witnesses


def rank(profile,candidates):
    """Return conditional non-dominated IDs and auditable exclusion reasons.

    Candidates must use the *same* scope/profile; explicit None means unknown.
    Required physical issue groups are tracking summaries, not substitutes for
    the authoritative per-candidate release register. No release is granted here.
    """
    objectives=profile['objectives']; required=profile['screens']; pid=profile['id']
    if not objectives or any(d not in ('min','max') for d in objectives.values()) or len(set(required))!=len(required):
        raise ValueError('invalid profile')
    ids=[c['id'] for c in candidates]
    if any(not isinstance(i,str) or not i for i in ids) or len(set(ids))!=len(ids):
        raise ValueError('missing/duplicate candidate ID')
    eligible=[]; excluded=[]
    for c in candidates:
        if c['profile']!=pid or set(c['screens'])!=set(required) or set(c['physical_issue_groups'])!=set(ISSUE_GROUPS):
            raise ValueError('incompatible profile or gate schema')
        if any(v is not None and type(v) is not bool for v in c['screens'].values()):
            raise ValueError('invalid screen state')
        if any(v not in ('OPEN','PASS','FAIL') for v in c['physical_issue_groups'].values()):
            raise ValueError('invalid physical gate state')
        reasons=[]
        for k,v in c['physical_issue_groups'].items():
            if v=='FAIL': reasons.append('physical_fail:'+k)
        for k,v in c['screens'].items():
            if v is not True: reasons.append(('screen_fail:' if v is False else 'screen_unknown:')+k)
        for k in objectives:
            v=c['metrics'].get(k)
            if v is None: reasons.append('objective_missing:'+k)
            elif not _number(v): raise ValueError('invalid objective '+k)
        if reasons: excluded.append({'id':c['id'],'reasons':sorted(reasons)})
        else: eligible.append(c)
    witnesses=_dominance_witnesses(eligible,objectives)
    front=sorted(k for k,v in witnesses.items() if not v)
    # Axis extremes are representative options, not weighted scores or winners.
    by_id={c['id']:c for c in eligible}
    extremes={k:min(front,key=lambda i:((1 if d=='min' else -1)*by_id[i]['metrics'][k],i)) for k,d in objectives.items()} if front else {}
    return {'candidate_count':len(candidates),'eligible_count':len(eligible),
            'conditional_front_ids':front,'axis_extreme_ids':extremes,
            'dominated_by':{k:v for k,v in sorted(witnesses.items()) if v},
            'excluded':sorted(excluded,key=lambda x:x['id']),
            'release_authority':False}
