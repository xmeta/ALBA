"""Compare ideal adapter reliefs, not released geometry or strength.
All lengths mm. Separate pairwise radial/axial sensitivity budgets.
"""
import argparse
from dataclasses import asdict,replace
from itertools import combinations
import json
import math
from pathlib import Path
from elbow_retention import ROOT,Annulus,interface
from elbow_abutment import report as abutment_report,output_manifest as abutment_manifest
from evidence_contract import digest

VERSION='alba-adapter-relief-v2'
RADIAL_DEBIT=.25
AXIAL_DEBIT=.25
TARGET=.50
RELIEF=.75
MODES=('original','through_bore','local_counterbore','axial_setback')

def gap(a,b,radial_debit=RADIAL_DEBIT,axial_debit=AXIAL_DEBIT):
    """Coaxial ideal solid distance, conservative after hypothetical debits.
    No bearing envelopes, tilt, eccentricity or deformation model.
    """
    if not all(math.isfinite(x) and x>=0 for x in (radial_debit,axial_debit)):
        raise ValueError('invalid pairwise debit')
    dr=max(a.ri-b.ro,b.ri-a.ro,0.)
    dz=max(a.z0-b.z1,b.z0-a.z1,0.)
    return dict(pair=[a.name,b.name],radial_gap_mm=dr,axial_gap_mm=dz,
                raw_gap_mm=math.hypot(dr,dz),
                residual_gap_mm=math.hypot(max(dr-radial_debit,0.),max(dz-axial_debit,0.)))

def shape(a,collar,mode,relief=RELIEF):
    if not math.isfinite(relief) or relief<=0:raise ValueError('invalid relief')
    bore=collar.ro+relief
    if mode=='original':return [a]
    if mode=='through_bore':return [replace(a,ri=bore)]
    if mode=='local_counterbore':
        return [replace(a,name='adapter_relief',ri=bore,z1=a.z0+relief),
                replace(a,name='adapter_body',z0=a.z0+relief)]
    if mode=='axial_setback':return [replace(a,z0=a.z0+relief)]
    raise ValueError('unknown adapter relief')

def area(a):return math.pi*(a.ro**2-a.ri**2)
def polar(a):return math.pi/2*(a.ro**4-a.ri**4)

def evaluate(c,mode,relief=RELIEF,radial_debit=RADIAL_DEBIT,axial_debit=AXIAL_DEBIT):
    rows=[Annulus(**{k:a[k] for k in ('name','owner','ri','ro','z0','z1','density')}) for a in c['stations']]
    by={a.name:a for a in rows}
    original=by['adapter']
    sections=shape(original,by['inner_collar_positive'],mode,relief)
    final=[a for a in rows if a!=original]+sections
    pairs=[interface(a,b) for a,b in combinations(final,2)]
    cross=[gap(a,b,radial_debit,axial_debit) for a,b in combinations(final,2) if {a.owner,b.owner}=={'upper','fore'}]
    owners={a.name:a.owner for a in final}
    contacts=[p for p in pairs if {owners[n] for n in p['pair']}=={'upper','fore'} and p['status']!='DISJOINT']
    overlaps=[p for p in pairs if p['status']=='POSITIVE_VOLUME_OVERLAP']
    connections=[interface(by['hub'],sections[0])]+[interface(a,b) for a,b in zip(sections,sections[1:])]
    connected=all(p['status']=='AXIAL_FACE_CONTACT' and p['axial_face_area_mm2']>0 for p in connections) and sections[-1].z1==original.z1
    residual=min(p['residual_gap_mm'] for p in cross)
    min_area=min(map(area,sections));min_J=min(map(polar,sections))
    key=dict(parent_concept_id=c['parent_concept_id'],parent_study_digest=digest(c),mode=mode,
             relief_mm=relief,radial_debit_mm=radial_debit,axial_debit_mm=axial_debit,target_mm=TARGET)
    return dict(relief_id='adapter-'+digest(key),design_key=key,bearing=c['bearing'],mode=mode,
                stations=[asdict(a) for a in final],
                sections=[{**asdict(a),'mass_kg':a.mass()} for a in sections],
                adapter_mass_kg=sum(a.mass() for a in sections),
                adapter_removed_stock_kg=original.mass()-sum(a.mass() for a in sections),
                min_section_area_mm2=min_area,min_section_polar_J_mm4=min_J,
                area_ratio=min_area/area(original),polar_J_ratio=min_J/polar(original),
                # Uniform material, pure torsion, ignoring stress concentrations.
                torsional_compliance_ratio=sum((a.z1-a.z0)/polar(a) for a in sections)/((original.z1-original.z0)/polar(original)) if connected else None,
                cross_owner_pairs=cross,raw_min_gap_mm=min(p['raw_gap_mm'] for p in cross),
                residual_min_gap_mm=residual,residual_target_margin_mm=residual-TARGET,
                limiting_pairs=[p['pair'] for p in cross if math.isclose(p['residual_gap_mm'],residual,rel_tol=0.,abs_tol=1e-12)],
                cross_owner_contacts=contacts,positive_overlaps=overlaps,
                hub_and_segment_interfaces=connections,axial_envelope_path_continuous=connected,
                passes_local_sensitivity=not contacts and not overlaps and connected and residual>=TARGET-1e-12,
                physical_gates='OPEN')

def report(evidence_dir):
    parent=abutment_report(evidence_dir)
    return dict(study_version=VERSION,status='ADAPTER_RELIEF_SENSITIVITY_ONLY_OPEN',
                parent_manifest=abutment_manifest(parent),
                assumptions=dict(radial_debit_mm=RADIAL_DEBIT,axial_debit_mm=AXIAL_DEBIT,
                    residual_target_mm=TARGET,relief_mm=RELIEF,actual_tolerance_budget=False),
                cases=[evaluate(c,mode) for c in parent['candidates'] for mode in MODES],
                limitations=['Ideal coaxial annuli only. Bearing internal ring/seal geometry excluded from cross-owner gap.',
                    'Separate radial and axial pairwise separation debits are exploratory, not actual manufacturing or running clearances.',
                    'Area, polar moment and pure torsional compliance are ideal section proxies. No notch, material strength, hub/bridge fastening or service-load verification.',
                    'Axial setback intentionally breaks hub face contact; a smaller gap flag alone is not sufficient.',
                    'No stock saving booked to integrated mass; no candidate selection, cost or hardware approval.'])

def manifest(result):
    return dict(study_version=VERSION,parent_report_sha256=result['parent_manifest']['canonical_report_sha256'],
                canonical_report_sha256=digest(result))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence-dir',type=Path,default=ROOT/'results')
    p.add_argument('--report',type=Path,required=True)
    p.add_argument('--manifest',type=Path,required=True)
    a=p.parse_args();r=report(a.evidence_dir)
    a.report.write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
    a.manifest.write_text(json.dumps(manifest(r),indent=2,allow_nan=False)+'\n')
