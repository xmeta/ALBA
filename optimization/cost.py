"""Partial elbow procurement evidence; never a complete machine cost or release.
No prices are imputed. Use the reviewed Pareto contract, not arbitrary candidate IDs.
"""
import argparse
import json
from pathlib import Path
from urllib.parse import urlparse
from datetime import date
from evidence_contract import ROOT, VERSION, digest
from explore import report as explore

PRICE_PATH = ROOT/'bom/price_observations.json'
BASIS = dict(region='JP', currency='JPY', tax='included', shipping='excluded_unknown',
             lot_robots=1, price_kind='indexed_retail_listing', accessed='2026-12-01')
# Explicit generic-model -> reference purchasing SKU mapping; no fit approval.
MATCH = {'61804-2RS1':('SKF','61804-2RS1',2,'EXACT_DESIGNATION'),
         '61903-2RS1':('SKF','61903-2RS1',2,'EXACT_DESIGNATION'),
         'RE 3010':('THK','RE3010UUC0',1,'ILLUSTRATIVE_SUFFIX_NOT_SELECTED')}
CANTILEVER = [('shaft','hollow fixed spindle',1),('hub','rotating hub sleeve',1),
              ('rim','toothed pulley rim',1),('web','radial web',1),
              ('adapter','offset adapter',1),('inserts','upper internal bond inserts',2)]
MOMENT = [('steel_stub','steel fixed stub',1),('two_inner_clamp_shoulders','inner clamp shoulders',2),
          ('outer_seat','outer ring seat',1),('two_outer_clamp_shoulders','outer clamp shoulders',2),
          ('rotor_extension','rotor extension',1),('rim','toothed pulley rim',1),
          ('web','radial web',1),('inserts','upper internal bond inserts',2)]
# These placeholders are obligations, not invented quantities or costs.
OPEN = [('bridge_attachment','upper bridge and forearm attachment'),
        ('retention_hardware','fasteners, retention and fit hardware'),
        ('encoder_cabling_guards','encoder, cables and guarding'),
        ('bond_consumables','adhesive and joint consumables'),
        ('fabrication','machining, finishing and material yield'),
        ('assembly_inspection','assembly, inspection and testing'),
        ('shipping','procurement shipping and handling'),
        ('remaining_machine','remaining machine BOM, safety/retention and tooling')]


def positive_int(x):
    return type(x) is int and x>0


def load_prices(path):
    def strict_pairs(pairs):
        result={}
        for k,v in pairs:
            if k in result: raise ValueError('duplicate property: '+k)
            result[k]=v
        return result
    def reject_constant(value): raise ValueError('nonfinite JSON constant: '+value)
    d=json.loads(path.read_text(),object_pairs_hook=strict_pairs,parse_constant=reject_constant)
    if type(d) is not dict or set(d)!={'schema_version','basis','observations'} or type(d['basis']) is not dict or set(d['basis'])!=set(BASIS) or type(d['observations']) is not list:
        raise ValueError('invalid price schema')
    if any(type(d['basis'][k]) is not type(v) for k,v in BASIS.items()):
        raise ValueError('invalid basis type')
    if d['schema_version']!='alba-price-observations-v1' or d['basis']!=BASIS:
        raise ValueError('incompatible price protocol')
    date.fromisoformat(d['basis']['accessed'])
    by_key={}; ids=set()
    for x in d['observations']:
        if type(x) is not dict or set(x)!={'id','manufacturer','sku','seller','seller_item','package_qty','package_price_JPY','url','source_note','availability'} or type(x['url']) is not str:
            raise ValueError('invalid observation schema')
        if not all(type(x[f]) is str for f in ('id','manufacturer','sku','seller','seller_item','source_note','availability')):
            raise ValueError('invalid observation types')
        k=(x['manufacturer'],x['sku'])
        if k in by_key or x['id'] in ids or k not in {(v[0],v[1]) for v in MATCH.values()}:
            raise ValueError('duplicate or unsupported price identity')
        if not all(isinstance(x[f],str) and x[f].strip() for f in ('id','manufacturer','sku','seller','seller_item','source_note')):
            raise ValueError('missing provenance')
        u=urlparse(x['url'])
        if u.scheme!='https' or not u.hostname or x['availability']!='UNKNOWN':
            raise ValueError('invalid or unsupported provenance')
        if not positive_int(x['package_qty']) or not positive_int(x['package_price_JPY']):
            raise ValueError('invalid package quantity or price')
        by_key[k]=x;ids.add(x['id'])
    return d,by_key


def purchase_line(qty, observation):
    if not positive_int(qty): raise ValueError('invalid required quantity')
    if observation is None:
        return dict(quantity=qty, observation_id=None, packages=None, listed_purchase_JPY=None)
    pack=observation['package_qty'];price=observation['package_price_JPY']
    if not positive_int(pack) or not positive_int(price): raise ValueError('invalid package')
    n=(qty+pack-1)//pack
    return dict(quantity=qty,observation_id=observation['id'],packages=n,listed_purchase_JPY=n*price)


def report(evidence_dir, price_path=PRICE_PATH):
    # Reconstruct IDs from the reviewed contract; never trust an arbitrary ranking file.
    e=explore(evidence_dir); prices, index=load_prices(price_path)
    rows=[]
    for g in e['profiles']:
        pid=g['profile']['id']
        if pid not in ('cantilever_local_section','moment_ring_local_section'):continue
        front=set(g['ranking']['conditional_front_ids'])
        for c in g['candidates']:
            if c['id'] not in front:continue
            manufacturer,sku,qty,match=MATCH[c['parameters']['bearing']]
            priced=purchase_line(qty,index.get((manufacturer,sku)))
            items=[dict(line_id='bearing',description='elbow bearing reference',manufacturer=manufacturer,sku=sku,match=match,**priced)]
            for key,desc,n in (CANTILEVER if pid=='cantilever_local_section' else MOMENT):
                items.append(dict(line_id=key,description=desc,quantity=n,listed_purchase_JPY=None,reason='CUSTOM_DRAWING_AND_QUOTE_OPEN'))
            for key,desc in OPEN:
                items.append(dict(line_id=key,description=desc,quantity=None,listed_purchase_JPY=None,reason='SCOPE_OR_QUOTE_OPEN'))
            known=[x['listed_purchase_JPY'] for x in items if x['listed_purchase_JPY'] is not None]
            rows.append(dict(candidate_id=c['id'],comparison_profile=pid,source_case=c['source_case'],source_sha256=c['source_sha256'],
                             parameters=c['parameters'],local_mass_proxy_kg=c['metrics']['subtotal_kg'],items=items,
                             listed_bearing_purchase_JPY=sum(known) if known else None,
                             unpriced_line_count=sum(x['listed_purchase_JPY'] is None for x in items),
                             complete_elbow_cost_JPY=None,complete_machine_cost_JPY=None,
                             status='PARTIAL_REFERENCE_ONLY_OPEN'))
    return dict(status='PARTIAL_COST_EVIDENCE_ONLY_OPEN',comparison_contract=VERSION,price_schema=prices['schema_version'],
                price_observations_sha256=digest(prices),basis=prices['basis'],observations=prices['observations'],
                candidates=sorted(rows,key=lambda c:c['candidate_id']),candidate_count=len(rows),
                complete_cost_performance_front_ids=[],hardware_verified_front_ids=[],
                limitations=['Listed bearing purchases only; not a lower bound on actual procurement or a complete manufacturing cost.',
                             'No selected clearance/preload, current availability, shipping, bulk pricing or custom quote.',
                             'Custom part lines are conceptual procurement obligations, not a released BOM. Unpriced groups can overlap or split during integration.',
                             'No cross-profile ranking, no evidence of actual cost advantage or release.'])

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--evidence-dir',type=Path,default=ROOT/'results');ap.add_argument('--report',type=Path,default=ROOT/'results/pareto_cost_evidence.json');args=ap.parse_args()
    args.report.write_text(json.dumps(report(args.evidence_dir),separators=(',',':'),ensure_ascii=False)+'\n')
