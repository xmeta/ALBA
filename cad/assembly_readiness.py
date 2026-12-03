"""Manufacturing/procurement planning from candidate-specific assembly evidence.

All counts are design-reference quantities; no purchase, manufacturing, test or
hardware authorization. Fixed listing arithmetic is not a volume quote.
"""
import copy
import math
from fractions import Fraction
from pathlib import Path

from assembly_geometry import _source_case
from integrated_link_allocations import STOCK
from integrated_procurement import observations as validate_observations, line
from integrated_design_intake import gate_rows, DRIVES
from evidence_contract import digest
from transmission_evidence_ledger import read_json

VERSION = 'alba-assembly-readiness-v1'
FILES = dict(integrated='cad_integrated_link_allocations.json',
             belt='cad_evidence_mass_tip.json', cable='cad_tendon_drive_concept.json',
             direct='cad_direct_drive_reference.json', catalogue='cad_motor_catalogue_reference.json',
             spur='cad_webbed_spur_reference.json', coupled='cad_coupled_support_lanes.json',
             procurement='cad_integrated_procurement.json',
             harmonized='cad_harmonized_mechanical_front.json')
LOTS = (1, 10, 100)
CUT_ALLOWANCE_MM = 3  # inherited procurement bookkeeping, not qualified saw kerf
MOVING_IDS = {('upper','two trimmed tubes'), ('fore','two trimmed tubes'),
              ('upper','ring_catalogue_upper'), ('fore','ring_catalogue_fore')}
GATE_EQUIPMENT = {
    'primary_capacity': ['manufacturer sizing tools','torque/speed transducer','guarded drive fixture'],
    'remote_capacity': ['guarded proof-load fixture','load cell','tension instrument or equivalent drive instrumentation'],
    'bond': ['coupon tooling','environmental conditioning','calibrated tensile/shear test machine'],
    'motor': ['runout indicator','radial proof fixture','temperature sensors'],
    'stiffness': ['torque transducer','angular encoder','modal excitation and acquisition'],
    'harness': ['full-stroke flex rig','continuity/data logger','insulation tester'],
    'commutation': ['guarded motor fixture','encoder fault injector','current logger'],
    'carriage': ['guarded carriage fixture','power interruption control','displacement sensor'],
    'collision': ['3D tolerance/sweep analysis','dimensional inspection equipment'],
    'zfl': ['routing fixture','radius gauges','contact and tension inspection'],
    'joint_safety': ['guarded load-retention fixture','brake torque sensor','power interruption control'],
    'tcp': ['loaded TCP metrology','trajectory and settling logger'],
    'electrical': ['dynamometer','DC bus power analyzer','voltage/current acquisition'],
    'thermal': ['loaded duty fixture','temperature acquisition','ambient monitoring'],
}
DRIVE_WORK = {
    'belt': [('belt_and_pulleys','actual compatible tooth profile, width, pitch, flange and installed tension; vendor sizing'),
             ('belt_retention','tensioner, anchor, guard and independent retention drawings')],
    'cable': [('cables_and_drums','actual cable SKU, fatigue/bend data, drum groove and termination drawings'),
              ('cable_pretension','adjuster, guide, anchors, tension/creep/hysteresis procedure')],
    'direct': [('motor_kit','actual motor SKU/rotor-stator drawing, air gap, torque-speed/current and thermal data'),
               ('direct_mount','mount fits, cooling, encoder and holding brake drawings')],
    'spur': [('gearset','tooth geometry, material, heat treatment, backlash, lubrication and mesh capacity'),
             ('pinion_support','pinion shaft/bearings, fits, axial retention and housing'),
             ('spur_motor','catalogue motor kit drawing, torque-speed/current and thermal data')],
}


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def load_sources(directory):
    return {k:read_json(Path(directory)/v) for k,v in FILES.items()}


def _ledger(src):
    rows = src.get('updated_mass_ledger', src.get('mass_ledger'))
    _require(isinstance(rows,list) and rows, 'missing source mass ledger')
    by = {}
    for r in rows:
        key = (r['owner'],r['name'])
        mass = r['mass_kg']
        _require(key not in by and type(mass) in (int,float) and math.isfinite(mass) and mass>=0,
                 'invalid source mass row')
        by[key] = r
    _require(MOVING_IDS <= by.keys(), 'common purchase ledger rows missing')
    return by


def _unpriced(ledger):
    return [dict(owner=k[0],name=k[1],allocated_mass_kg=r['mass_kg'],actual_price_JPY=None)
            for k,r in sorted(ledger.items()) if k not in MOVING_IDS]


def _source_dimensions(parts, parent, obs, ledger):
    stations = [s for s in parent['geometry']['revised_elbow_annular_stations'] if s['name']=='ring_catalogue']
    _require(len(stations)==1,'missing ring station')
    s = stations[0]
    dims = [2*s['ri'],2*s['ro'],s['z1']-s['z0']]
    ring = [sku for sku in ('RE2008UUC0','RE2508UUC0') if obs[sku]['dimensions_mm']==dims]
    _require(len(ring)==1,'ring dimensions not catalogued')
    r = parts['elbow_bearing']
    _require(r['shape']=='ring' and r['axis']=='z' and r['geometry_status']=='SOURCE_MODEL_STOCK'
             and r['dimensions_mm']==[s['ro'],dims[2],s['ri']], 'ring CAD dimensions mismatch')
    _require(math.isclose(sum(ledger[k]['mass_kg'] for k in MOVING_IDS if 'ring_catalogue' in k[1]),
                          .04 if ring[0]=='RE2008UUC0' else .05, rel_tol=1e-10, abs_tol=1e-12),
             'ring allocation mass mismatch')
    cuts = {}
    for link,sku,length in [('upper','CPFT2018RC',parent['geometry']['upper_tube_span_mm']),
                            ('fore','CPFT1816RC',140.)]:
        od, inner, blank = obs[sku]['dimensions_mm']
        _require(0<length and 2*(length+CUT_ALLOWANCE_MM)<=blank,'invalid tube stock')
        for side in ('left','right'):
            c = parts[link+'_tube_'+side]
            _require(c['shape']=='ring' and c['axis']=='x' and c['geometry_status']=='SOURCE_MODEL_STOCK'
                     and c['dimensions_mm']==[od/2,length,inner/2], 'tube CAD dimensions mismatch')
        cuts[sku] = length
    return ring[0],cuts


def _shoulder(sources,obs,parts):
    stocks = [s for s in sources['coupled']['stocks'] if tuple(s['stock_key'])==STOCK]
    _require(len(stocks)==1,'shoulder stock identity')
    rows = [r for r in stocks[0]['rows'] if r['owner']=='bearing']
    expected = {'61903-2RS1':{'J1_lower_bearing','J1_nested_bearing'},
                '61908-2RS1':{'J2_lower_bearing','J2_upper_bearing'}}
    for sku, ids in expected.items():
        group = [r for r in rows if r['sku']==sku]
        _require(len(group)==len(ids) and {r['name'] for r in group}==ids,'shoulder bearing identities')
        for r in group:
            dims = [2*r['ri'],2*r['ro'],r['z1']-r['z0']]
            _require(dims==obs[sku]['dimensions_mm'],'shoulder source dimensions mismatch')
            if 'shoulder' in sources:
                _require(r['name'] in parts, 'missing candidate shoulder CAD bearing')
            if r['name'] in parts:
                c = parts[r['name']]
                _require(c['shape']=='ring' and c['axis']=='z' and c['dimensions_mm']==[r['ro'],dims[2],r['ri']],
                         'shoulder CAD dimensions mismatch')
    _require(len(rows)==4,'unexpected shoulder bearing count')
    return expected


def _lots(line_row,obs):
    out = {}
    sku = line_row['sku']
    cut = line_row['cut_length_mm']
    for n in LOTS:
        nesting = None
        required = line_row['quantity_required']*n
        if cut is not None:
            length = Fraction(obs['dimensions_mm'][2])
            pitch = Fraction(cut)+CUT_ALLOWANCE_MM
            per_blank = int(length//pitch)
            _require(per_blank>0,'stock cut exceeds blank')
            segments = 2*n
            required = (segments+per_blank-1)//per_blank
            full,last = divmod(segments,per_blank)
            nesting = dict(required_segments=segments, segment_length_mm=cut,
                           allowance_per_segment_mm=CUT_ALLOWANCE_MM,
                           blank_length_mm=int(length), segments_per_blank=per_blank,
                           full_blank_count=full, last_blank_segments=last,
                           required_blanks=required,
                           unused_length_after_allowance_mm=float(required*length-segments*pitch),
                           basis='ideal identical cuts, inherited allowance; trim, defects and process yield unverified')
        pack = obs['package_qty']
        packages = (required+pack-1)//pack
        out[str(n)] = dict(lot_robots=n, required_purchase_units=required,
                           packages=packages, units_in_packages=packages*pack,
                           excess_units=packages*pack-required, cut_nesting=nesting,
                           fixed_listing_arithmetic_JPY=packages*obs['price_JPY'],
                           actual_quote_JPY=None, actual_installed_cost_JPY=None,
                           arithmetic_status='LISTING_REFERENCE' if n==1 else 'FIXED_LISTING_EXTRAPOLATION_NOT_QUOTE')
    return out


def _work(package, parts, priced_components, unpriced):
    machining, assembly, inspection = [], [], []
    for cid,c in sorted(parts.items()):
        spec = dict(component_id=cid,role=c['role'],missing_specification=c['missing_geometry'],
                    source=c['source'],geometry_status=c['geometry_status'],
                    modeled_envelope_count=1, actual_work_units=None,
                    estimated_hours=None, quoted_cost_JPY=None)
        if cid not in priced_components or 'tube_' in cid:
            machining.append(dict(spec,operation='resolve fabrication or purchase route; stock/finish drawings required'))
        assembly.append(dict(spec,operation='resolve interfaces, fasteners/fit, assembly and retention method'))
        inspection.append(dict(spec,operation='resolve dimensional, material and interface inspection plan'))
    for x in unpriced:
        machining.append(dict(ledger_identity=[x['owner'],x['name']],
                              allocated_mass_kg=x['allocated_mass_kg'],
                              operation='resolve ledger allocation into manufacturing or procurement BOM',
                              actual_work_units=None,estimated_hours=None,quoted_cost_JPY=None))
    for x in package['assessment']['bom']['functional_rows']:
        assembly.append(dict(function_id=x['id'],role=x['role'],
                             operation='define procurement and integration work package',
                             actual_work_units=None,estimated_hours=None,quoted_cost_JPY=None))
    for key, spec in DRIVE_WORK[package['architecture']]:
        machining.append(dict(drive_work_id=key,missing_specification=spec,
                              actual_work_units=None,estimated_hours=None,quoted_cost_JPY=None))
    return machining,assembly,inspection


def readiness(package, observations, sources):
    """Assess one package against verified source and historical listing observations."""
    obs = validate_observations(observations)
    pr = sources['procurement']
    _require(pr['price_sha256']==digest(observations) and pr['coupled_sha256']==digest(sources['coupled'])
             and pr['front_sha256']==digest(sources['harmonized']), 'procurement source lineage')
    _require(pr['basis']==observations['basis'] and pr['observed_date']==observations['observed_date']
             and pr['observations']==observations['observations'], 'procurement observation mismatch')
    _require(sources['integrated']['coupled_sha256']==pr['coupled_sha256']
             and sources['belt']['coupled_sha256']==pr['coupled_sha256']
             and sources['belt']['integrated_sha256']==digest(sources['integrated']), 'common geometry lineage')
    harm = sources['harmonized']
    for key in ('belt','cable','direct','integrated'):
        _require(harm[key+'_sha256']==digest(sources[key]), 'harmonized source lineage: '+key)
    a,k,cid = package['architecture'],package['source_identity'],package['candidate_id']
    name = 'catalogue' if cid.startswith('catalogue-ro:') else a
    src = _source_case(sources,name,k)
    parent = _source_case(sources,'integrated',k[:2])
    refs = package['engineering_references']
    _require(refs['source_case_digest']==digest(src) and refs['source_integrated_case_digest']==digest(parent),
             'candidate source case lineage')
    geo,assessment = package['geometry'],package['assessment']
    _require(geo['candidate_id']==assessment['candidate_id']==cid and geo['architecture']==assessment['architecture']==a
             and geo['source_identity']==assessment['source_identity']==k
             and assessment['source_sha256']==package['source_sha256']
             and all(geo['source_geometry_matches'].values())
             and geo['physical_gates']==assessment['physical_gates']=='OPEN'
             and geo['hardware_motion_authorized'] is assessment['hardware_motion_authorized'] is False,
             'candidate assessment/geometry mismatch')
    parts = {r['id']:r for r in geo['components']}
    _require(len(parts)==len(geo['components']),'duplicate component')
    _require(set(parts)=={r['id'] for r in assessment['bom']['component_rows']}, 'assessment component coverage')
    ledger = _ledger(src)
    _require(math.isclose(sum(r['mass_kg'] for r in ledger.values()),package['modeled_metrics']['moving_allocation_kg'],
                          rel_tol=1e-10,abs_tol=1e-12),'candidate ledger mass mismatch')
    ring,cuts = _source_dimensions(parts,parent,obs,ledger)
    shoulder = _shoulder(sources,obs,parts)
    lines = [line(obs,ring,1,'elbow bearing',[['upper','ring_catalogue_upper'],['fore','ring_catalogue_fore']])]
    lines += [line(obs,sku,len(ids),'shoulder bearings',sorted(ids)) for sku,ids in sorted(shoulder.items())]
    lines += [line(obs,sku,1,link+' tube blank',[[link,'two trimmed tubes']],cuts[sku])
              for sku,link in [('CPFT2018RC','upper'),('CPFT1816RC','fore')]]
    def bysku(rows):
        _require(isinstance(rows,list) and len(rows)==len({r['sku'] for r in rows}), 'duplicate price lines')
        return {r['sku']:r for r in rows}
    bom = assessment['bom']
    matching = [r for r in pr['cases'] if r['id']==cid]
    unpriced = _unpriced(ledger)
    if bom['cost_status']=='PARTIAL_LISTINGS_ONLY':
        _require(len(matching)==1 and matching[0]['source_identity']==k, 'candidate procurement identity')
        source_price = matching[0]
        _require(bysku(lines)==bysku(source_price['purchase_lines'])==bysku(bom['partial_purchase_lines']),
                 'candidate purchase lines mismatch')
        _require(unpriced==source_price['unpriced_moving_rows']==bom['source_unpriced_moving_rows'],
                 'unpriced source ledger coverage mismatch')
        price_lineage = dict(mode='candidate_specific',source_candidate_id=cid)
    elif bom['cost_status']=='UNMAPPED':
        _require(not matching and bom['partial_purchase_lines'] is None and bom['listed_partial_purchase_JPY'] is None,
                 'unexpected unmapped price')
        # Require exact same common source ledger rows as a priced sibling. The
        # shoulder is separately bound to the common source stock above.
        sibling = _source_case(sources,'belt',k[:2]+['G_tip_compact'])
        sibling_ledger = _ledger(sibling)
        siblings = [r for r in pr['cases'] if r['kind']=='belt' and r['source_identity']==k[:2]+['G_tip_compact']]
        _require(len(siblings)==1 and all(ledger[q]==sibling_ledger[q] for q in MOVING_IDS)
                 and bysku(lines)==bysku(siblings[0]['purchase_lines'])
                 and _unpriced(sibling_ledger)==siblings[0]['unpriced_moving_rows'],
                 'unmapped common item lineage not proven')
        price_lineage = dict(mode='verified_common_items_only',source_candidate_id=siblings[0]['id'])
    else:
        raise ValueError('unexpected cost status')
    for row in lines:
        row['lots'] = _lots(row,obs[row['sku']])
        row['observation'] = copy.deepcopy(obs[row['sku']])
        row['alternative_listings'] = [copy.deepcopy(x) for x in observations['alternatives'] if x['sku']==row['sku']]
        row['actual_fit_verified'] = False
    lots = {str(n):dict(lot_robots=n,partial_fixed_listing_arithmetic_JPY=sum(r['lots'][str(n)]['fixed_listing_arithmetic_JPY'] for r in lines),
                        actual_quote_JPY=None,complete_cost_JPY=None,complete_unit_cost_JPY=None)
            for n in LOTS}
    priced_components={'elbow_bearing','upper_tube_left','upper_tube_right','fore_tube_left','fore_tube_right'}
    priced_components.update(q for ids in shoulder.values() for q in ids)
    manufacturing,assembly,inspection = _work(package,parts,priced_components,unpriced)
    gates = gate_rows(a)
    previous = assessment['physical_tests']
    _require(len(previous)==14 and [r['id'] for r in previous]==[r['id'] for r in gates]
             and all(r['status']=='OPEN' and r['evidence'] is None and r['candidate_id']==cid for r in previous),
             'unexpected physical gate state')
    tests = [dict(r,equipment=GATE_EQUIPMENT[r['id']],equipment_available=None,
                  acceptance_source='results/release_gate_status.txt; Issue #'+str(r['issue']),
                  candidate_equivalent_acceptance_approved=False, test_run=False,
                  actual_result=None, test_cost_JPY=None, equipment_cost_JPY=None,
                  calibration_record=None, measurement_uncertainty=None, approved_test_budget_JPY=None,
                  hazards=list(package['assessment']['failure_modes']),
                  safety_prerequisites=['Independent review of candidate-specific fixture, load limits and retention',
                                        'Guarding, exclusion zone, emergency stop and isolation before energized tests'],
                  candidate_test_procedure=None) for r in previous]
    quotes = [dict(sku=r['sku'],seller=r['observation']['seller'],url=r['observation']['url'],
                   required_lots={n:x['required_purchase_units'] for n,x in r['lots'].items()},
                   requested_information=['stock, lead time, delivery restrictions, lot pricing, tax/shipping',
                                          'dimensioned drawing, tolerances, material and ratings'],
                   sent=False,received_quote=None) for r in lines]
    quotes += [dict(work_id=key,required_specification=spec,supplier=None,sent=False,received_quote=None)
               for key,spec in DRIVE_WORK[a]]
    return dict(version=VERSION,candidate_id=cid,architecture=a,source_identity=copy.deepcopy(k),
                source_case_digest=refs['source_case_digest'],price_lineage=price_lineage,
                procurement_lines=lines,lot_requirements=lots,source_unpriced_moving_rows=unpriced,
                ledger_row_count=len(ledger),priced_moving_row_count=len(MOVING_IDS),
                unpriced_moving_row_count=len(unpriced),source_ledger_coverage_verified=True,
                manufacturing_work=manufacturing,assembly_work=assembly,inspection_work=inspection,
                alternative_parts=[dict(work_id=key,required_specification=spec,approved_SKU=None,
                                        candidate_source_identity=copy.deepcopy(k)) for key,spec in DRIVE_WORK[a]],
                physical_tests=tests,quote_requests=quotes,
                blockers=['Unverified fits/materials and availability; listing observations are not quotes.',
                          'Manufacturing drawings, tolerances, actual quantities and complete BOM missing.',
                          'Processing times, fixtures, inspection/yield and labor costs unquoted.',
                          'All physical gates OPEN; no equipment availability or test results established.'],
                physical_gates='OPEN',hardware_motion_authorized=False,
                procurement_authorized=False,actual_complete_BOM=None,actual_complete_cost_JPY=None)


def report(packages_report, observations, sources):
    _require(packages_report['physical_gates']=='OPEN' and packages_report['hardware_motion_authorized'] is False,
             'research package required')
    expected = {k:digest(sources[k]) for k in ('integrated','belt','cable','direct','catalogue','spur')}
    if 'shoulder' in packages_report['source_geometry_sha256']:
        _require('shoulder' in sources and digest(sources['shoulder'])==digest(sources['coupled']),
                 'shoulder source alias mismatch')
        expected['shoulder'] = digest(sources['shoulder'])
    _require(packages_report['source_geometry_sha256']==expected,'package source lineage')
    packages = packages_report['packages']
    _require(len({p['candidate_id'] for p in packages})==len(packages),'duplicate candidate package')
    return dict(version=VERSION,package_sha256=digest(packages_report),price_sha256=digest(observations),
                candidates=[readiness(p,observations,sources) for p in packages],
                physical_gates='OPEN',hardware_motion_authorized=False,
                procurement_authorized=False,actual_complete_cost_JPY=None)
