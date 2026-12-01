"""Catalogue abutment dimension sensitivity for the two SKF variants.
Ideal annular envelopes; neither selected fit nor verified seal clearance.
"""
import argparse
from dataclasses import replace,asdict
from itertools import combinations
import json
import math
from pathlib import Path
from elbow_retention import ROOT,Annulus,interface,report as retention_report,manifest
from evidence_contract import digest

VERSION='alba-skf-abutment-spacer-v2'
# Exact non-W designations. Both dated SKF-generated sheets are reseller mirrors.
CATALOGUE={
    '61903-2RS1':dict(d=17.,D=30.,B=7.,da_min=19.,da_max=19.3,Da_max=28.,ra_max=.3,
        evidence_kind='SKF-generated PDF 2023-09-17 pp2-3; MonotaRO mirror and reseller tables',
        catalogue_tolerance_class='Normal',C_N=4620,C0_N=2550,catalog_mass_kg=.017,
        sources=['https://media.monotaro.id/mid02/docs/62a4acd788a6e8356f093f9332af204e.pdf#page=2',
                 'https://www.ikh.fi/en/deep-groove-ball-bearing-17x30x7-skf-skf61903-2rs1',
                 'https://www.simplybearings.co.uk/products/61903-2rs1-skf']),
    '61804-2RS1':dict(d=20.,D=32.,B=7.,da_min=22.,da_max=23.6,Da_max=30.,ra_max=.3,
        evidence_kind='SKF-generated PDF dated 2022-04-26 pp1-2; TME mirror',
        catalogue_tolerance_class='Normal',C_N=4030,C0_N=2320,catalog_mass_kg=.018,
        sources=['https://www.tme.eu/Document/f5760a97fb26067772ef3487085b4fb6/61804-2RS1.pdf#page=1'])}
# Sensitivity, NOT a manufacturing tolerance allocation. Housing lower
# diameter limit and seal envelope are not given in these sources.
DIAMETER_DEBIT=.05
FILLET=.2
FILLET_DEBIT=.05

def dimensions(cat,da,Da,ra):
    vals=(da,Da,ra)
    if not all(math.isfinite(v) for v in vals) or not cat['d']<da<Da<cat['D'] or ra<0:
        raise ValueError('invalid abutment dimensions')
    margins=dict(shaft_min_mm=da-DIAMETER_DEBIT-cat['da_min'],
                 shaft_max_mm=cat['da_max']-da-DIAMETER_DEBIT,
                 housing_max_mm=cat['Da_max']-Da-DIAMETER_DEBIT,
                 fillet_max_mm=cat['ra_max']-ra-FILLET_DEBIT)
    return dict(margins=margins,passes_listed_limits=min(margins.values())>=-1e-12,
                housing_min_mm=None,seal_clearance_mm=None)

def evaluate(c):
    cat=CATALOGUE[c['bearing']]
    rows=[Annulus(**{k:a[k] for k in ('name','owner','ri','ro','z0','z1','density')}) for a in c['stations']]
    by={a.name:a for a in rows}
    left,right=by['bearing_negative'],by['bearing_positive']
    if any((a.ri,a.ro,a.z1-a.z0)!=(cat['d']/2,cat['D']/2,cat['B']) for a in (left,right)):
        raise ValueError('catalogue envelope mismatch')
    # Use mid-range shaft diameter; approach listed housing maximum with
    # 0.1 mm nominal margin. No inferred minimum housing diameter.
    da=(cat['da_min']+cat['da_max'])/2;Da=cat['Da_max']-.1
    old=[a for a in rows if a.name.startswith(('inner_collar_','outer_lip_'))]
    revised=[replace(a,ro=da/2) if a.owner=='upper' else replace(a,ri=Da/2) for a in old]
    spacers=[Annulus('inner_spacer','upper',cat['d']/2,da/2,left.z1,right.z0,7850.),
             Annulus('outer_spacer','fore',Da/2,cat['D']/2,left.z1,right.z0,2810.)]
    final=[a for a in rows if a not in old]+revised+spacers
    pairs=[interface(a,b) for a,b in combinations(final,2)]
    owners={a.name:a.owner for a in final}
    # Contact between fixed and rotating occupied solids cannot be treated
    # as an intended attachment. Bearing envelopes are excluded from this
    # check (they intentionally bridge both owners, internal ring geometry unknown).
    conflicts=[p for p in pairs if {owners[n] for n in p['pair']}=={'upper','fore'} and p['status']!='DISJOINT']
    overlaps=[p for p in pairs if p['status']=='POSITIVE_VOLUME_OVERLAP']
    lookup={frozenset(p['pair']):p for p in pairs}
    faces=[]
    for side in ('negative','positive'):
        for ring,outer in (('inner','collar'),('outer','lip')):
            for stop in (f'{ring}_{outer}_{side}',f'{ring}_spacer'):
                p=lookup[frozenset((f'bearing_{side}',stop))]
                faces.append(dict(bearing=f'bearing_{side}',stop=stop,status=p['status'],area_mm2=p['axial_face_area_mm2']))
    oldmass=sum(a.mass() for a in old);newmass=sum(a.mass() for a in revised+spacers)
    return dict(bearing=c['bearing'],parent_concept_id=c['parent_concept_id'],parent_design_key=c['parent_design_key'],
                nominal_dimensions_mm=dict(da=da,Da=Da,ra=FILLET),
                prior_outward_diameter_screen=dimensions(cat,cat['d']+2,cat['D']-2,FILLET),
                proposed_diameter_screen=dimensions(cat,da,Da,FILLET),
                spacer_span_mm=right.z0-left.z1,
                stations=[{**asdict(a),'solid_mass_kg':a.mass()} for a in final],interfaces=pairs,
                proposed_faces=faces,cross_owner_contacts=conflicts,positive_overlaps=overlaps,
                status='CROSS_OWNER_CONTACT_REDESIGN' if conflicts or overlaps else 'GEOMETRY_ONLY_OPEN',
                prior_stock_mass_kg=oldmass,proposed_stock_mass_kg=newmass,
                increment_vs_prior_stock_kg=newmass-oldmass,physical_gates='OPEN')

def report(evidence_dir):
    parent=retention_report(evidence_dir)
    return dict(study_version=VERSION,status='ABUTMENT_SENSITIVITY_ONLY_OPEN',
                accessed='2026-12-01',catalogue=CATALOGUE,
                parent_manifest=manifest(parent),
                assumptions=dict(diameter_debit_mm=DIAMETER_DEBIT,fillet_debit_mm=FILLET_DEBIT,
                    assumed_fillet_mm=FILLET,fillets_modeled=False,actual_fit_and_seal_verified=False),
                candidates=[evaluate(c) for c in parent['candidates'] if c['bearing'] in CATALOGUE],
                excluded=[dict(bearing='RE 3010',reason='different clamp architecture; unchanged, not compared')],
                limitations=['Nominal catalogue diameter comparisons only; no seal envelope or actual tolerance stack.',
                    'The full inward spacers are stock hypotheses, not attached or preloaded rings.',
                    'Cross-owner ideal contact is a redesign flag, not a measured collision.',
                    'No mass booked to integrated model; no hardware or procurement approval.'])

def output_manifest(result):
    return dict(study_version=VERSION,parent_report_sha256=result['parent_manifest']['canonical_report_sha256'],
                catalogue_sha256=digest(result['catalogue']),canonical_report_sha256=digest(result))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence-dir',type=Path,default=ROOT/'results')
    p.add_argument('--report',type=Path,required=True)
    p.add_argument('--manifest',type=Path,required=True)
    a=p.parse_args();result=report(a.evidence_dir)
    a.report.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    a.manifest.write_text(json.dumps(output_manifest(result),indent=2,allow_nan=False)+'\n')
