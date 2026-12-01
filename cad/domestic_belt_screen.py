"""Independent catalogue-geometry screen; not a physical design release."""
import argparse
import hashlib
import json
import math
import tomllib
from datetime import date
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
VERSION='alba-domestic-belt-screen-v5'

def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def exact_keys(obj,keys):
    if not isinstance(obj,dict) or set(obj)!=set(keys):raise ValueError('unexpected or missing fields')

def positive(x):
    return type(x) in (int,float) and math.isfinite(x) and x>0

def unique_positive_ints(x):
    if not isinstance(x,list) or not x or any(type(v) is not int or v<=0 for v in x) or len(set(x))!=len(x):
        raise ValueError('invalid or duplicate positive integer list')
    return set(x)

SIZE_URLS={
    'S5M':'https://product.mitsuboshi.com/industry/timing-belt/in_ti_08/size_s5m/',
    'G':'https://product.mitsuboshi.com/industry/timing-belt/in_ti_06/size_mts5m/',
    'EX':'https://product.mitsuboshi.com/industry/timing-belt/in_ti_07/size_mts5m/'}
G_PULLEY_URL='https://product.mitsuboshi.com/industry/timing-belt/in_ti_06/p_size_mts5m/'

def official_url(x,expected):
    if x!=expected:raise ValueError('source URL does not match family and evidence role')

def read_config(path):
    def pairs(items):
        out={}
        for k,v in items:
            if k in out:raise ValueError('duplicate JSON key')
            out[k]=v
        return out
    def reject(x):raise ValueError('nonfinite JSON constant')
    cfg=json.loads(path.read_text(encoding='utf-8'),object_pairs_hook=pairs,parse_constant=reject)
    exact_keys(cfg,('schema_version','observation_date','source_revision','manufacturer','pitch_mm','width_mm',
                    'nominal_comparison_only','families','unknowns'))
    if cfg['schema_version']!='alba-domestic-belt-candidates-v1' or cfg['manufacturer']!='Mitsuboshi' or cfg['nominal_comparison_only'] is not True:
        raise ValueError('unexpected catalogue scope')
    if not isinstance(cfg['observation_date'],str) or date.fromisoformat(cfg['observation_date']).isoformat()!=cfg['observation_date']:
        raise ValueError('invalid observation date')
    if cfg['source_revision'] is not None and (not isinstance(cfg['source_revision'],str) or not cfg['source_revision'].strip()):
        raise ValueError('invalid source revision')
    if not all(positive(cfg[k]) for k in ('pitch_mm','width_mm')):raise ValueError('invalid belt dimensions')
    exact_keys(cfg['unknowns'],('actual_sku','actual_pulley_drawing','actual_mass_kg','actual_inertia_kgm2','price_jpy','lead_time','capacity','installed_tension'))
    if any(v is not None for v in cfg['unknowns'].values()):raise ValueError('unverified physical evidence')
    names={'S5M':'Super Torque G S5M','G':'Mega Torque G MTS5M','EX':'Mega Torque EX MTS5M'}
    exact_keys(cfg['families'],names)
    for key,f in cfg['families'].items():
        exact_keys(f,('family','url','observed_lengths_mm','j1_lengths_mm','pulley_reference'))
        if f['family']!=names[key]:raise ValueError('family identity mismatch')
        official_url(f['url'],SIZE_URLS[key])
        lengths=unique_positive_ints(f['observed_lengths_mm']);j1=unique_positive_ints(f['j1_lengths_mm'])
        if not j1<=lengths or any(not math.isclose(L/cfg['pitch_mm'],round(L/cfg['pitch_mm']),rel_tol=0,abs_tol=1e-9) for L in lengths):
            raise ValueError('invalid catalogue length membership')
        ref=f['pulley_reference']
        if ref is None:
            if key=='G':raise ValueError('missing G reference')
            continue
        if key!='G':raise ValueError('unverified family pulley reference')
        exact_keys(ref,('url','listed_required_teeth','not_listed_required_teeth','made_to_order','reference_25mm','reference_44T'))
        official_url(ref['url'],G_PULLEY_URL)
        listed=unique_positive_ints(ref['listed_required_teeth']);absent=unique_positive_ints(ref['not_listed_required_teeth'])
        if listed&absent:raise ValueError('contradictory tooth observations')
        if ref['made_to_order'] is not True:raise ValueError('unexpected orderability observation')
        for name,fields in (('reference_25mm',('LA_mm','LB_mm','tooth_face_mm')),
                            ('reference_44T',('pitch_diameter_mm','outer_diameter_mm','flange_outer_diameter_mm'))):
            exact_keys(ref[name],fields)
            if not all(positive(v) for v in ref[name].values()):raise ValueError('invalid reference dimensions')
        d=ref['reference_44T'];a=ref['reference_25mm']
        if not d['outer_diameter_mm']<d['pitch_diameter_mm']<d['flange_outer_diameter_mm'] or not cfg['width_mm']<=a['tooth_face_mm']<=a['LA_mm']<=a['LB_mm']:
            raise ValueError('inconsistent reference geometry')
        if not math.isclose(d['pitch_diameter_mm'],44*cfg['pitch_mm']/math.pi,rel_tol=0,abs_tol=.005+1e-12):
            raise ValueError('reference 44T pitch diameter inconsistent with catalogue rounding')
    return cfg

def listing_status(ref,z):
    if ref is not None:
        if z in ref['listed_required_teeth']:return 'LISTED_REFERENCE_NOT_CONFIRMED_ORDERABLE'
        if z in ref['not_listed_required_teeth']:return 'NOT_LISTED_CONFIRM_CUSTOM'
    return 'NOT_CHECKED'

def geometry(p,z1,z2,L,gap_min,mesh_min):
    if not all(type(x) in (int,float) and math.isfinite(x) and x>0 for x in (p,z1,z2,L,gap_min,mesh_min)):
        raise ValueError('invalid geometry')
    if type(z1) is not int or type(z2) is not int or z1>z2 or not math.isclose(L/p,round(L/p),abs_tol=1e-9,rel_tol=0):
        raise ValueError('invalid tooth count or belt length')
    r,R=p*z1/(2*math.pi),p*z2/(2*math.pi);d=R-r
    def length(c):
        return 2*math.sqrt(max(0.,c*c-d*d))+math.pi*(r+R)+2*d*math.asin(d/c)
    if L<=2*math.pi*R:raise ValueError('no nondegenerate open belt')
    lo,hi=d,L/2
    for _ in range(90):
        c=(lo+hi)/2
        if length(c)>L:hi=c
        else:lo=c
    c=(lo+hi)/2;wrap=math.pi-2*math.asin(d/c);gap=c-R-r;mesh=z1*wrap/(2*math.pi)
    return dict(length_mm=L,belt_teeth=round(L/p),pulley_teeth=[z1,z2],
                center_mm=c,pitch_circle_gap_mm=gap,pitch_circle_gap_margin_mm=gap-gap_min,
                small_wrap_deg=math.degrees(wrap),ideal_small_teeth_in_wrap=mesh,
                pitch_gap_screen=gap>=gap_min,ideal_mesh_screen=mesh>=mesh_min,
                actual_clearance=None,actual_mesh_capacity=None)

def observation_records(cfg):
    """Hash normalized observations, NOT downloaded original HTML bytes."""
    rows=[]
    for key,f in cfg['families'].items():
        obs=dict(family_key=key,evidence_role='belt_size_table',url=f['url'],
                 locator='size table; 25 mm width and observed length subset',
                 extracted_observation=dict(family=f['family'],width_mm=cfg['width_mm'],lengths_mm=f['observed_lengths_mm']))
        rows.append(obs)
        if f['pulley_reference'] is not None:
            ref=f['pulley_reference']
            rows.append(dict(family_key=key,evidence_role='pulley_reference',url=ref['url'],
                locator='orderability notice; dimension table 1 row 0250; dimension table 2 required tooth observations and 44T row',
                extracted_observation={k:v for k,v in ref.items() if k!='url'}))
    for row in rows:
        row['observation_date']=cfg['observation_date'];row['source_revision']=cfg['source_revision']
        row['original_bytes_sha256']=None;row['retrieved_at']=None
        row['evidence_record_sha256']=digest(row)
        row['normalized_observation_sha256']=digest(row['extracted_observation'])
    return rows

BASELINE_SHA256='a0e2dd8c4169cee7ceeb95090bd13f3ab13806bf801538ace95fb5997e630d6c'
BASELINE_REVIEWED_PR=46
BASELINE_REVIEWED_HEAD='93161401fa6daa6ed4bff83e11e5eafd1b1b36d7'
BASELINE_COMPARISON_REVIEW='https://github.com/xmeta/ALBA/pull/47#pullrequestreview-6137377576'

def check_observation_baseline(observations,baseline_path=ROOT/'config/domestic_belt_observation_baseline.json'):
    from transmission_evidence_ledger import read_json
    baseline=read_json(baseline_path)
    if digest(baseline)!=BASELINE_SHA256:raise ValueError('reviewed baseline pin mismatch')
    exact_keys(baseline,('schema_version','reviewed_pr','reviewed_head','scope','observations'))
    if baseline['schema_version']!='alba-domestic-observation-baseline-v1' or baseline['scope']!='REVIEWED_RECORDED_OBSERVATIONS_NOT_AUTHENTICATED_SOURCE':
        raise ValueError('observation baseline schema')
    if type(baseline['reviewed_pr']) is not int or baseline['reviewed_pr']!=BASELINE_REVIEWED_PR or baseline['reviewed_head']!=BASELINE_REVIEWED_HEAD:
        raise ValueError('reviewed baseline identity mismatch')
    actual=[{k:v for k,v in row.items() if k not in ('evidence_record_sha256','normalized_observation_sha256')} for row in observations]
    if actual!=baseline['observations']:raise ValueError('observations differ from reviewed baseline')
    return digest(baseline)

def quote_schedule(stages,width,pitch,candidate_id,family,config_sha,nominal_sha,baseline_sha):
    """One candidate per quote; separate mechanical positions even for equal teeth."""
    lines=[]
    for stage,g in stages.items():
        lines.append(dict(line_id=stage+'-belt',stage=stage,part_kind='belt',length_mm=g['length_mm'],
                          pitch_mm=pitch,width_mm=width,pulley_teeth=None,position='span',
                          actual_sku=None,actual_drawing=None,unit_price_jpy=None))
        for position,z in zip(('input','output'),g['pulley_teeth']):
            lines.append(dict(line_id=stage+'-pulley-'+position,stage=stage,part_kind='pulley',length_mm=None,
                              pitch_mm=pitch,width_mm=width,pulley_teeth=z,position=position,
                              actual_sku=None,actual_drawing=None,unit_price_jpy=None))
    for line in lines:line['quantities_by_arm_count']={'1':1,'10':10}
    identity=dict(candidate_id=candidate_id,family=family,config_sha256=config_sha,nominal_file_sha256=nominal_sha,
                  observation_baseline_sha256=baseline_sha,request_schema='alba-domestic-quote-request-v2',arm_counts=[1,10],lines=lines)
    request_id=digest(identity)
    for line in lines:
        line['lot_line_ids']={str(n):request_id+':'+str(n)+':'+line['line_id'] for n in (1,10)}
    return dict(scope='ONE_CANDIDATE_ONLY_NOT_A_PURCHASE_ORDER',request_id=request_id,
                candidate_id=candidate_id,family=family,config_sha256=config_sha,nominal_file_sha256=nominal_sha,
                observation_baseline_sha256=baseline_sha,request_schema='alba-domestic-quote-request-v2',lines=lines,
                lot_conditions=[dict(arm_count=n,lot_id=request_id+':'+str(n),belt_count=3*n,pulley_count=6*n,
                    tooling_jpy=None,engineering_jpy=None,minimum_order_quantity=None,lead_time=None,
                    tax_jpy=None,shipping_jpy=None,quote_valid_until=None,total_jpy=None) for n in (1,10)],
                actual_quote_received=False)

def report(config_path=ROOT/'config/domestic_belt_candidates.json',nominal_path=ROOT/'config/nominal.toml'):
    cfg=read_config(config_path);nominal_bytes=nominal_path.read_bytes();nom=tomllib.loads(nominal_bytes.decode('utf-8'))
    observations=observation_records(cfg);baseline_sha=check_observation_baseline(observations)
    cfg_sha=digest(cfg);nom_sha=hashlib.sha256(nominal_bytes).hexdigest()
    b=nom['belts'];p=cfg['pitch_mm'];width=cfg['width_mm']
    if not all(positive(b[k]) for k in ('pitch','primary_width','remote_width','j1_length','j2_length','remote_length','remote_center')) or not positive(nom['arm']['L1']):
        raise ValueError('invalid nominal dimensions')
    if not math.isclose(p,b['pitch']*1000,rel_tol=0,abs_tol=1e-9) or any(not math.isclose(width,b[k]*1000,rel_tol=0,abs_tol=1e-9) for k in ('primary_width','remote_width')):
        raise ValueError('nominal comparison mismatch')
    gap_m=nom['geometry']['primary_pitch_circle_clearance_min'];mesh=b['minimum_teeth_in_mesh']
    if not positive(gap_m) or not positive(mesh):raise ValueError('invalid nominal screen thresholds')
    gap=gap_m*1000
    specs={'j1':(b['primary_small_teeth'],b['j1_large_teeth'],b['j1_length']*1000),
           'j2_primary':(b['primary_small_teeth'],b['j2_large_teeth'],b['j2_length']*1000),
           'j2_remote':(b['remote_teeth'],b['remote_teeth'],b['remote_length']*1000)}
    nominal={k:geometry(p,*v,gap,mesh) for k,v in specs.items()}
    remote=nominal['j2_remote']['center_mm']
    for value in (b['remote_center']*1000,nom['arm']['L1']*1000):
        if not math.isclose(remote,value,rel_tol=0,abs_tol=1e-9):raise ValueError('nominal remote center mismatch')
    ratios={}
    for stage,name in (('j1','N1'),('j2_primary','N2')):
        z1,z2,_=specs[stage];ratio=z2/z1;configured=nom['drive'][name]
        if not positive(configured) or not math.isclose(ratio,configured,rel_tol=0,abs_tol=1e-12):raise ValueError('nominal drive ratio mismatch')
        ratios[stage]=dict(teeth_ratio=ratio,configured_ratio=configured)
    # Primary pitch gap target applies to primary stages only.
    nominal['j2_remote']['pitch_gap_screen']=None;nominal['j2_remote']['pitch_circle_gap_margin_mm']=None
    rows=[]
    for key,f in cfg['families'].items():
        for L in f['j1_lengths_mm']:
            if L not in f['observed_lengths_mm'] or any(specs[k][2] not in f['observed_lengths_mm'] for k in ('j2_primary','j2_remote')):
                raise ValueError('unlisted candidate length')
            stages={}
            for k,(z1,z2,base) in specs.items():
                g=geometry(p,z1,z2,L if k=='j1' else base,gap,mesh)
                if k=='j2_remote':g['pitch_gap_screen']=None;g['pitch_circle_gap_margin_mm']=None
                g['center_delta_from_nominal_mm']=g['center_mm']-nominal[k]['center_mm']
                ref=f['pulley_reference']
                g['pulley_tooth_listing']=[dict(teeth=z,status=listing_status(ref,z)) for z in (z1,z2)]
                shift=g['center_delta_from_nominal_mm']
                g['mounting_requirements']=dict(ideal_center_change_mm=shift,ideal_center_change_magnitude_mm=abs(shift),
                    nominal_center_change_needed=not math.isclose(shift,0.,rel_tol=0,abs_tol=1e-9),
                    actual_mount_adjustment_range_mm=None,actual_tensioning_travel_mm=None,
                    actual_mount_clearance_verified=False,
                    required_checks=['shaft/support mounting coordinates','tooth and flange envelope','adjustment and installation travel','assembly tolerance and loaded span clearance'])
                g['actual_pulley_geometry']=None;g['actual_mass_kg']=None;g['actual_inertia_kgm2']=None;g['price_jpy']=None
                stages[k]=g
            rows.append(dict(candidate_id=f'{key}-J1-{L}',family=f['family'],source_url=f['url'],
                stages=stages,reference_pulley_observation=f['pulley_reference'],unknowns=cfg['unknowns'],
                quote_request=quote_schedule(stages,width,p,f'{key}-J1-{L}',f['family'],cfg_sha,nom_sha,baseline_sha),
                supplier_approved=False,physical_gates='OPEN'))
    ids=[x['candidate_id'] for x in rows]
    if len(ids)!=len(set(ids)):raise ValueError('duplicate candidate identity')
    return dict(study_version=VERSION,status='CATALOGUE_GEOMETRY_ONLY_OPEN',source_observation_date=cfg['observation_date'],
                source_revision=cfg['source_revision'],config_sha256=cfg_sha,
                reviewed_observation_baseline_sha256=baseline_sha,baseline_comparison_review=BASELINE_COMPARISON_REVIEW,source_observations=observations,
                nominal_file_sha256=nom_sha,
                nominal_consistency=dict(remote_length_derived_center_mm=remote,configured_remote_center_mm=b['remote_center']*1000,
                    arm_L1_mm=nom['arm']['L1']*1000,primary_ratios=ratios),
                nominal_geometry=nominal,primary_gap_target_mm=gap,ideal_mesh_target=mesh,
                candidates=rows,actual_selected_candidate_id=None,physical_gates='OPEN')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report',type=Path,required=True)
    a=p.parse_args();a.report.write_text(json.dumps(report(),indent=2,allow_nan=False)+'\n')
