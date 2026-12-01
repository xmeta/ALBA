"""Intake of declared supplier quotes; no engineering acceptance or order."""
import argparse
import json
from datetime import date
from pathlib import Path
from domestic_belt_screen import ROOT,report as geometry_report,digest,exact_keys
from transmission_evidence_ledger import read_json,check_artifact,nonblank

VERSION='alba-domestic-quote-responses-v2'
COSTS=('tooling_jpy','engineering_jpy','tax_jpy','shipping_jpy')
CONTEXT_FIELDS=('currency','tax_basis','shipping_scope','lead_time_days','supplier_total_jpy',*COSTS)

def integer(x,minimum=0):
    return type(x) is int and x>=minimum

def nullable_money(x):
    if x is not None and not integer(x):raise ValueError('invalid JPY amount')

def response_date(x):
    if not isinstance(x,str):raise ValueError('invalid quote date')
    d=date.fromisoformat(x)
    if d.isoformat()!=x:raise ValueError('noncanonical quote date')
    return d

def intake(data,root,as_of,screen=None):
    # Production CLI reconstructs the screen from reviewed inputs.
    if screen is None:screen=geometry_report()
    exact_keys(data,('schema_version','responses','withdrawals'))
    if data['schema_version']!=VERSION or not isinstance(data['responses'],list) or not isinstance(data['withdrawals'],list):
        raise ValueError('quote response schema')
    requests={c['quote_request']['request_id']:c['quote_request'] for c in screen['candidates']}
    if len(requests)!=len(screen['candidates']):raise ValueError('duplicate request identity')
    results=[];seen=set();heads={};by_hash={};superseded=set()
    for row in data['responses']:
        exact_keys(row,('request_id','candidate_id','family','config_sha256','nominal_file_sha256',
                        'observation_baseline_sha256','lot_id','arm_count','supplier','quote_number','revision','supersedes_response_sha256','issued_on','valid_until',
                        'currency','tax_basis','shipping_scope','lead_time_days','original','lines','lot_costs','supplier_total_jpy','context_locators'))
        req=requests.get(row['request_id'])
        if req is None or any(row[k]!=req[k] for k in ('candidate_id','family','config_sha256','nominal_file_sha256','observation_baseline_sha256')):
            raise ValueError('quote scope mismatch')
        n=row['arm_count']
        if type(n) is not int or n not in (1,10) or row['lot_id']!=req['request_id']+':'+str(n):raise ValueError('quote lot mismatch')
        if not all(nonblank(row[k]) for k in ('supplier','quote_number','revision')):raise ValueError('missing supplier identity')
        supplier_key=' '.join(row['supplier'].split()).casefold()
        lineage=(row['request_id'],n,supplier_key)
        key=(*lineage,row['quote_number'],row['revision'])
        if key in seen:raise ValueError('duplicate quote response')
        seen.add(key)
        issued,valid=(response_date(row[k]) for k in ('issued_on','valid_until'))
        if not issued<=valid or issued>as_of:raise ValueError('invalid quote chronology')
        predecessor=row['supersedes_response_sha256'];head=heads.get(lineage)
        if predecessor!=head:raise ValueError('quote lineage requires explicit current predecessor')
        if head is not None:
            if issued<response_date(by_hash[head]['issued_on']):raise ValueError('quote revision date rollback')
            superseded.add(head)
        response_hash=digest(row);heads[lineage]=response_hash
        if row['shipping_scope'] is not None and not nonblank(row['shipping_scope']):raise ValueError('invalid shipping scope')
        if row['lead_time_days'] is not None and not integer(row['lead_time_days']):raise ValueError('invalid lead time')
        exact_keys(row['context_locators'],CONTEXT_FIELDS)
        for field,loc in row['context_locators'].items():
            if loc is not None and not nonblank(loc):raise ValueError('invalid context locator')
        if row['currency']!='JPY' or row['tax_basis']!='EXCLUSIVE_TAX_SEPARATE':raise ValueError('incompatible quote basis')
        original=row['original'];check_artifact(original,root)
        if original['role']!='supplier_quote_original':raise ValueError('wrong quote artifact role')
        expected={l['lot_line_ids'][str(n)]:l for l in req['lines']}
        if not isinstance(row['lines'],list):raise ValueError('invalid quote lines')
        lines={};complete=True;incomplete=[]
        for line in row['lines']:
            exact_keys(line,('lot_line_id','quantity_unit','quoted_quantity','minimum_order_quantity',
                             'sku','drawing_revision','unit_price_jpy','source_locator'))
            lid=line['lot_line_id']
            if lid not in expected or lid in lines:raise ValueError('unknown or duplicate quote line')
            if line['quantity_unit']!='piece':raise ValueError('incompatible quantity unit')
            qty,moq=line['quoted_quantity'],line['minimum_order_quantity']
            for value in (qty,moq):
                if value is not None and not integer(value,1):raise ValueError('invalid quantity')
            if qty is not None and (qty<n or (moq is not None and qty<moq)):raise ValueError('quoted quantity below requirement or MOQ')
            for k in ('sku','drawing_revision','source_locator'):
                if line[k] is not None and not nonblank(line[k]):raise ValueError('invalid line evidence')
            nullable_money(line['unit_price_jpy'])
            # Drawing is required for pulleys; belt SKU suffices for this commercial screen.
            required=('quoted_quantity','minimum_order_quantity','sku','unit_price_jpy','source_locator')
            ready=all(line[k] is not None for k in required) and (expected[lid]['part_kind']=='belt' or line['drawing_revision'] is not None)
            lines[lid]=dict(**line,required_quantity=n,surplus_quantity=qty-n if qty is not None else None,
                            extended_jpy=qty*line['unit_price_jpy'] if ready else None)
            if not ready:incomplete.append('incomplete_line:'+lid)
            complete=complete and ready
        if set(lines)!=set(expected):complete=False;incomplete.append('missing_lines')
        exact_keys(row['lot_costs'],COSTS)
        for value in row['lot_costs'].values():nullable_money(value)
        nullable_money(row['supplier_total_jpy'])
        for field in CONTEXT_FIELDS:
            value=row['lot_costs'][field] if field in COSTS else row[field]
            if value is None:incomplete.append('missing_value:'+field)
            if row['context_locators'][field] is None:incomplete.append('missing_locator:'+field)
        arithmetic_complete=complete and all(v is not None for v in row['lot_costs'].values()) and row['supplier_total_jpy'] is not None
        complete=arithmetic_complete and not incomplete
        subtotal=total=None
        if arithmetic_complete:
            subtotal=sum(l['extended_jpy'] for l in lines.values())
            total=subtotal+sum(row['lot_costs'].values())
            if total!=row['supplier_total_jpy']:raise ValueError('quote total mismatch')
        result=dict(request_id=req['request_id'],candidate_id=req['candidate_id'],lot_id=row['lot_id'],
            arm_count=n,supplier=row['supplier'],quote_number=row['quote_number'],revision=row['revision'],response_sha256=response_hash,
            supersedes_response_sha256=predecessor,currency=row['currency'],tax_basis=row['tax_basis'],shipping_scope=row['shipping_scope'],lead_time_days=row['lead_time_days'],
            quote_original=original,issued_on=row['issued_on'],valid_until=row['valid_until'],
            missing_lot_line_ids=sorted(set(expected)-set(lines)),lines=list(lines.values()),
            lot_costs=row['lot_costs'],context_locators=row['context_locators'],supplier_declared_total_jpy=row['supplier_total_jpy'],
            declared_complete=complete,arithmetic_complete=arithmetic_complete,incomplete_reasons=incomplete,unexpired=as_of<=valid,
            declared_line_subtotal_jpy=subtotal,declared_historical_quote_total_jpy=total,
            supplier_authenticity_verified=False,semantic_quote_reviewed=False,
            complete_machine_cost_jpy=None,physical_gates='OPEN')
        results.append(result);by_hash[response_hash]=result
    withdrawn={}
    for event in data['withdrawals']:
        exact_keys(event,('response_sha256','withdrawn_on','reason','original'))
        target=event['response_sha256']
        if target not in by_hash or target in withdrawn:raise ValueError('unknown or duplicate withdrawal')
        if not nonblank(event['reason']) or not response_date(by_hash[target]['issued_on'])<=response_date(event['withdrawn_on'])<=as_of:
            raise ValueError('invalid withdrawal chronology or reason')
        check_artifact(event['original'],root)
        if event['original']['role']!='supplier_withdrawal_original':raise ValueError('wrong withdrawal artifact role')
        withdrawn[target]=dict(**event,event_sha256=digest(event))
    for result in results:
        h=result['response_sha256'];result['superseded']=h in superseded;result['withdrawal']=withdrawn.get(h)
        current=result['declared_complete'] and result['unexpired'] and h not in superseded and h not in withdrawn
        total=result['declared_historical_quote_total_jpy']
        result['current_complete_transmission_quote_jpy']=total if current else None
        result['current_quote_per_arm_jpy']=total/result['arm_count'] if current else None
        result['status']='WITHDRAWN' if h in withdrawn else 'SUPERSEDED' if h in superseded else 'EXPIRED' if not result['unexpired'] else 'INCOMPLETE' if not result['declared_complete'] else 'DATE_VALID_ARITHMETIC_COMPLETE_UNVERIFIED'
    return dict(schema_version=VERSION,as_of=as_of.isoformat(),screen_sha256=digest(screen),responses_sha256=digest(data),
                candidate_lots=[dict(candidate_id=req['candidate_id'],request_id=req['request_id'],arm_count=n,
                    lot_id=req['request_id']+':'+str(n),
                    matching_response_count=sum(x['request_id']==req['request_id'] and x['arm_count']==n for x in results))
                    for req in requests.values() for n in (1,10)],
                responses=results,complete_machine_cost_front_ids=[],hardware_qualified_ids=[],
                supplier_authenticity_verified=False,physical_gates='OPEN',hardware_motion_authorized=False,
                status='DECLARED_TRANSMISSION_QUOTES_ONLY_NO_PURCHASE_OR_RELEASE')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--responses',type=Path,default=ROOT/'config/domestic_belt_quote_responses.json')
    p.add_argument('--artifact-root',type=Path,default=ROOT)
    p.add_argument('--as-of',required=True,type=date.fromisoformat)
    p.add_argument('--report',type=Path,required=True)
    a=p.parse_args();a.report.write_text(json.dumps(intake(read_json(a.responses),a.artifact_root,a.as_of),indent=2,allow_nan=False)+'\n')
