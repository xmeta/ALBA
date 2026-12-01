"""Fail-closed adapter for the reviewed finite ALBA comparison snapshot.

v1 admits only the four frozen nominal reports (case order is immaterial).
Regenerated numerical values may differ within the existing evidence comparison
 tolerance; ranking always uses the pinned snapshot, never the incoming values.
A new model/protocol requires a reviewed new contract, not a relaxed threshold.
"""
import hashlib
import itertools
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = 'alba-nominal-proxy-v1'
SOURCES = {'system': 'cad_system_trade.json', 'cantilever': 'cad_lightweight_elbow.json',
           'fork': 'cad_fork_elbow.json', 'moment': 'cad_moment_elbow.json'}
KEY_FIELDS = {
    'system': ('moving_mass_kg', 'upper_share'),
    'cantilever': ('bearing', 'spacing_mm', 'shaft_id_mm'),
    'fork': ('reach_mm', 'rail_width_mm', 'rail_thickness_mm', 'post_radius_mm', 'support_z_mm'),
    'moment': ('bearing', 'ring_z_mm', 'forearm_z_mm'),
}
STATUSES = {'system': 'SYSTEM_SENSITIVITY_ONLY_OPEN', 'cantilever': 'TRADE_SCREEN_ONLY_OPEN',
            'fork': 'FORK_TRADE_ONLY_OPEN', 'moment': 'MOMENT_TRADE_ONLY_OPEN'}
MOVES = {'corotation', 'counterrotation', 'shoulder_only', 'forearm_only'}
BENCHMARKS = {(3., .5), (5., .65)}
FORK_REFERENCE = {'bearing': '61903-2RS1', 'spacing_mm': 20, 'shaft_id_mm': 12}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode('utf-8')).hexdigest()


def case_key(kind, row):
    key = {field: row[field] for field in KEY_FIELDS[kind]}
    if kind == 'fork':
        key['reference'] = dict(FORK_REFERENCE)
    return key


def stable_id(kind, key):
    return kind + '-' + digest({'contract': VERSION, 'design_key': key})


def unique(values, label):
    keys = [canonical(v) for v in values]
    if len(keys) != len(set(keys)):
        raise ValueError('duplicate ' + label)
    return set(keys)


def _expect_keys(kind, rows):
    if kind == 'system':
        expected = [{'moving_mass_kg': m, 'upper_share': s}
                    for m, s in itertools.product((.55,.60,.65,.70,.75),(0.,.5,1.))]
    elif kind == 'cantilever':
        expected = [{'bearing': b, 'spacing_mm': s, 'shaft_id_mm': d}
                    for b, bore in [('61804-2RS1',20),('61903-2RS1',17),('61803-2RS1',17)]
                    for s, d in itertools.product((20,24,30),(12,14,16)) if (bore-d)/2 >= 1.5]
    elif kind == 'fork':
        # For the locked reference root=-22 mm, lower support must clear wrap.
        expected = [dict(reach_mm=r, rail_width_mm=w, rail_thickness_mm=t, post_radius_mm=p,
                         support_z_mm=[min(-22., -(16.5+3+t/2)), 42+t/2], reference=FORK_REFERENCE)
                    for r,w,t,p in itertools.product((60.,80.),(12.,20.,28.),(4.,6.),(4.,6.))]
    else:
        expected = [dict(bearing='RE '+b, ring_z_mm=z, forearm_z_mm=o)
                    for b,z,o in itertools.product(('2008','2508','3010','3510','4010'),(0.,5.),(30.,35.))]
    if unique([case_key(kind,r) for r in rows], kind+' case key') != unique(expected, 'contract key'):
        raise ValueError('case key set changed: '+kind)


def _system_protocol(d):
    for row in d['cases']:
        bs = row['benchmarks']
        if len(bs) != 2 or {(b['payload_kg'],b['T_s']) for b in bs} != BENCHMARKS:
            raise ValueError('benchmark set changed')
        for b in bs:
            if set(b['moves']) != MOVES:
                raise ValueError('move set changed')
            for move in b['moves'].values():
                if type(move['passes_existing_peak_model']) is not bool:
                    raise ValueError('invalid/unknown guard state in locked source')
    mismatch = d['nominal_balance_mismatch']
    if len(mismatch) != 9 or {(r['payload_kg'],r['setting_kg']) for r in mismatch} != set(itertools.product((0.,3.,5.), repeat=2)):
        raise ValueError('mismatch protocol changed')
    if any(type(r['passes_existing_peak_model']) is not bool for r in mismatch):
        raise ValueError('invalid/unknown mismatch guard state')


def normalize(kind, d):
    if d['status'] != STATUSES[kind] or type(d['case_count']) is not int or d['case_count'] != len(d['cases']):
        raise ValueError('source status/count changed: '+kind)
    _expect_keys(kind, d['cases'])
    if kind == 'system':
        _system_protocol(d)
    if kind == 'fork' and {k:d['reference'][k] for k in FORK_REFERENCE} != FORK_REFERENCE:
        raise ValueError('fork reference changed')
    # Retain all data, including omitted/extra fields for strict comparison.
    return {**d, 'cases': sorted(d['cases'], key=lambda r: canonical(case_key(kind,r)))}


def _read(path):
    def pairs(xs):
        d = {}
        for k,v in xs:
            if k in d: raise ValueError('duplicate JSON property: '+k)
            d[k] = v
        return d
    def constant(s): raise ValueError('nonfinite JSON constant: '+s)
    return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=pairs, parse_constant=constant)


def _compare(expected, actual, path):
    """Same numerical tolerance as CAD reproducibility checks; no schema coercion."""
    if type(expected) is not type(actual):
        raise ValueError(path+': type mismatch')
    if isinstance(expected, dict):
        if expected.keys() != actual.keys(): raise ValueError(path+': field set mismatch')
        for k in expected: _compare(expected[k], actual[k], path+'.'+k)
    elif isinstance(expected, list):
        if len(expected) != len(actual): raise ValueError(path+': length mismatch')
        for i,(a,b) in enumerate(zip(expected,actual)): _compare(a,b,f'{path}[{i}]')
    elif isinstance(expected,float):
        if not math.isfinite(actual) or not math.isclose(expected,actual,rel_tol=1e-10,abs_tol=1e-8):
            raise ValueError(path+': numerical mismatch')
    elif expected != actual:
        raise ValueError(path+': value mismatch')


# Exact digests of the reviewed canonical snapshots, not digests of incoming
# floating-point regenerations. Case ordering and object key ordering do not matter.
PINNED = {'system': 'd24e678a60462ed5d0b4eb0af84d6c4ee155601ceaaa9856d5e0863a94067c70', 'cantilever': 'e60bb708d5db01f4d0d6b372a6dfdf1727e1a405a6d8f748e5869a973acb569e', 'fork': '282e4dcb749567a9792b3dad24376f17b05ad37d6c557f032d153ca5fa75579c', 'moment': '8b965d6a9b9b913e90459148966391c97aeacb4eadd108a19bb405a31beef7b8'}
CONFIG_SHA256 = 'b5be0f047452f4b92706f52de98d48b2250f19e734be864ce1a4721e0025dd47'


def load_evidence(evidence_dir):
    if hashlib.sha256((ROOT/'config/nominal.toml').read_bytes()).hexdigest() != CONFIG_SHA256:
        raise ValueError('nominal config changed; audit and version comparison contract')
    approved = {}
    provenance = {}
    for kind, filename in SOURCES.items():
        try:
            ref = normalize(kind, _read(ROOT/'results'/filename))
            if digest(ref) != PINNED[kind]:
                raise ValueError('reviewed snapshot digest changed; audit contract')
            actual = normalize(kind, _read(Path(evidence_dir)/filename))
            _compare(ref, actual, kind)
        except (KeyError, TypeError, AttributeError, OverflowError, OSError) as exc:
            raise ValueError('invalid source: '+kind) from exc
        approved[kind] = ref
        provenance[kind] = dict(path='results/'+filename, schema_version=VERSION,
                                canonical_snapshot_sha256=PINNED[kind])
    # The supplement must match exactly one fork design and its prior bound.
    a = approved['moment']['adaptive_fork']
    matching = [r for r in approved['fork']['cases'] if case_key('fork',r)==case_key('fork',a['candidate'])]
    if len(matching)!=1 or a['prior_lower_mm']!=matching[0]['local_proxy_gap_lower_mm']:
        raise ValueError('adaptive fork evidence does not match source case')
    return approved, provenance
