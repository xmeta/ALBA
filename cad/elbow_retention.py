"""Coaxial axial-stack and retention concept screen; no fastener/fit approval.
All lengths mm, mass kg. Bearing envelopes are occupied packaging volumes,
not solid bearing geometry. No change to integrated dynamics or mass ledger.
"""
import argparse
from dataclasses import asdict,dataclass
from itertools import combinations
import json
import math
from pathlib import Path
import sys
from envelope import ROOT,load_model
from integrated_elbow import report as integrated_report
sys.path.insert(0,str(ROOT/'optimization'))
from evidence_contract import VERSION,load_evidence,case_key,digest,_read,_compare

STUDY_VERSION='alba-elbow-retention-v1'

@dataclass(frozen=True)
class Annulus:
    name:str
    owner:str
    ri:float
    ro:float
    z0:float
    z1:float
    density:float|None
    def __post_init__(self):
        if not (self.owner in ('upper','fore','bearing') and all(map(math.isfinite,(self.ri,self.ro,self.z0,self.z1))) and 0<=self.ri<self.ro and self.z0<self.z1):
            raise ValueError('invalid annular station')
        if self.density is not None and not (math.isfinite(self.density) and self.density>0):
            raise ValueError('invalid density')
    def mass(self):
        return None if self.density is None else math.pi*(self.ro**2-self.ri**2)*(self.z1-self.z0)*1e-9*self.density

def interface(a,b):
    """Exact intersection of coaxial ideal annuli; no tolerances or teeth."""
    ri=max(a.ri,b.ri);ro=min(a.ro,b.ro)
    dz=min(a.z1,b.z1)-max(a.z0,b.z0)
    dr=ro-ri
    area=math.pi*(ro**2-ri**2) if dr>0 else 0.
    volume=area*dz if dz>0 else 0.
    if dz>0 and dr>0: status='POSITIVE_VOLUME_OVERLAP'
    elif dz==0 and dr>0: status='AXIAL_FACE_CONTACT'
    elif dr==0 and dz>0: status='RADIAL_SURFACE_CONTACT'
    elif dr==0 and dz==0: status='EDGE_CONTACT'
    else: status='DISJOINT'
    return dict(pair=[a.name,b.name],radial_interval_overlap_mm=dr,axial_interval_overlap_mm=dz,
                status=status,intersection_volume_mm3=volume,
                axial_face_area_mm2=area if status=='AXIAL_FACE_CONTACT' else 0.)

def stations(seed,case,cat,width):
    rows=[];add=lambda name,owner,ri,ro,z0,z1,rho:rows.append(Annulus(name,owner,ri,ro,z0,z1,rho))
    alu=2810.;steel=7850.;offset=30.
    bearing=seed['design_key']['bearing'];paired=bearing!='RE 3010'
    if paired:
        r=cat['bore_mm']/2;R=cat['od_mm']/2;h=R+3;half=case['hub_half_mm'];root=case['root_z_mm']
        add('shaft','upper',case['shaft_id_mm']/2,r,root,case['shaft_end_z_mm'],steel)
        add('hub','fore',R,h,-half,half,alu)
        add('adapter','fore',r+1,h,half,offset,alu)
        s=case['spacing_mm']/2;b=cat['width_mm']/2
        # Four 1 mm radial-width, 1.5 mm axial-thickness contact proposals.
        # These are separate collars/lips, not a selected bearing abutment.
        for name,c in (('negative',-s),('positive',s)):
            add('bearing_'+name,'bearing',r,R,c-b,c+b,None)
        for name,z,side in (('negative',-s-b,-1),('positive',s+b,1)):
            z0,z1=sorted((z,z+side*1.5))
            add('inner_collar_'+name,'upper',r,r+1,z0,z1,steel)
            add('outer_lip_'+name,'fore',R-1,R,z0,z1,alu)
    else:
        r=cat['d']/2;R=cat['D']/2;h=R+2.5;z=case['ring_z_mm'];b=cat['B']/2
        root=min(-19.5,z-b-3)
        add('steel_stub','upper',r-3,r,root,z+b+2,steel)
        add('ring_catalogue','bearing',r,R,z-b,z+b,None)
        add('outer_seat','fore',R,h,z-b,z+b,alu)
        for name,a,c in (('negative',z-b-2,z-b),('positive',z+b,z+b+2)):
            add('inner_clamp_'+name,'upper',r,cat['ds_max']/2,a,c,steel)
            add('outer_clamp_'+name,'fore',cat['Dh_min']/2,h,a,c,alu)
        add('rotor_extension','fore',R,h,z+b+2,offset,alu)
    z=0. if paired else case['ring_z_mm']
    add('rim','fore',31.,34.5,-width/2,width/2,alu)
    add('web','fore',h,31.,z-1.25,z+1.25,alu)
    return rows

def evaluate(seed,case,cat,width):
    rows=stations(seed,case,cat,width)
    by={a.name:a for a in rows}
    contacts=[interface(a,b) for a,b in combinations(rows,2)]
    # Required faces against each bearing envelope: axial capture in both
    # directions for both rings. The opposite face on the inward SKF side
    # needs another shoulder/spacer; it is NOT represented by these proposals.
    if seed['design_key']['bearing']=='RE 3010':
        req=[('ring_catalogue',f'{ring}_clamp_{side}') for ring in ('inner','outer') for side in ('negative','positive')]
        missing=[]
    else:
        req=[('bearing_'+side,f'{ring}_{kind}_{side}') for side in ('negative','positive') for ring,kind in (('inner','collar'),('outer','lip'))]
        missing=[f'{ring}_ring_{side}_inward_axial_stop' for ring in ('inner','outer') for side in ('negative','positive')]
    faces=[]
    for a,b in req:
        f=interface(by[a],by[b]);faces.append(dict(bearing=a,retention=b,contact=f['status'],envelope_face_area_mm2=f['axial_face_area_mm2']))
    new=[a for a in rows if a.name.startswith(('inner_collar_','outer_lip_'))]
    # Verify original annular allocations: exclude inserts and bearing mass
    # split, sum the explicit solids by their parent ledger keys.
    mass_by={}
    for a in rows:
        if a.density is None or a in new:continue
        k=a.name
        if k.startswith('inner_clamp_'):k='two_inner_clamp_shoulders'
        if k.startswith('outer_clamp_'):k='two_outer_clamp_shoulders'
        mass_by[k]=mass_by.get(k,0.)+a.mass()
    expected={k:v for k,v in case['components_kg'].items() if k not in ('inserts','bearings','ring_catalogue')}
    if mass_by.keys()!=expected.keys() or any(not math.isclose(v,expected[k],rel_tol=1e-10,abs_tol=1e-12) for k,v in mass_by.items()):
        raise ValueError('parent annular allocation mismatch')
    return dict(parent_concept_id=seed['concept_id'],bearing=seed['design_key']['bearing'],
                stations=[{**asdict(a),'solid_mass_kg':a.mass()} for a in rows],
                pair_count=len(contacts),interfaces=contacts,
                positive_overlap_pairs=[p['pair'] for p in contacts if p['status']=='POSITIVE_VOLUME_OVERLAP'],
                proposed_capture_faces=faces,missing_inward_stops=missing,
                parent_solid_mass_kg=sum(mass_by.values()),added_retention_stock_kg=sum(a.mass() for a in new),
                load_path=[['upper_tubes','inserts','posts','upper_bridge', 'shaft_or_stub','bearing_inner'],
                           ['bearing_outer','hub_or_seat','adapter_or_extension','fore_bridge','fore_tubes']],
                unresolved=['bearing ring-specific shoulder/abutment dimensions and seal clearance',
                            'collar/lip or clamp fastening, anti-rotation, preload and tolerance stack',
                            'insert/post/bridge and fore tube connections; no joint stiffness or strength',
                            'rotor web/rim attachment and actual belt teeth',
                            'external and moving annular-stack interference, loads and fatigue'],
                physical_gates='OPEN')

def report(evidence_dir):
    """Validate the incoming inputs, then compute only from reviewed snapshots.

    Use the locked nominal configuration and all four source contracts.
    Reconstruct the integrated parent independently of the incoming JSON.
    Both the tracked parent and incoming parent must match; tolerate only
    the existing numeric regeneration tolerance, never ID/key/schema drift.
    """
    evidence_dir=Path(evidence_dir)
    sources,provenance=load_evidence(evidence_dir)
    integrated=_read(ROOT/'results/cad_integrated_elbow.json')
    incoming=_read(evidence_dir/'cad_integrated_elbow.json')
    _compare(integrated,incoming,'incoming integrated parent')
    rebuilt=integrated_report(load_model(ROOT/'config/nominal.toml'),evidence_dir)
    # Python tuples in generated reports become JSON arrays.
    rebuilt=json.loads(json.dumps(rebuilt,allow_nan=False))
    _compare(integrated,rebuilt,'reconstructed integrated parent')
    out=[]
    for seed in integrated['candidates']:
        key=seed['design_key'];kind='moment' if 'ring_z_mm' in key else 'cantilever'
        source=sources[kind]
        case,= [v for v in source['cases'] if case_key(kind,v)==key]
        cat,= [v for v in source['catalogue'] if v['name']==key['bearing']]
        row=evaluate(seed,case,cat,25.)
        row.update(parent_design_key=key,parent_id=seed['parent_id'],
                   parent_source_sha256=provenance[kind]['canonical_snapshot_sha256'])
        out.append(row)
    if [x['bearing'] for x in out]!=['61903-2RS1','61804-2RS1','RE 3010']:
        raise ValueError('unexpected seed population')
    return dict(status='AXIAL_STACK_CONCEPT_ONLY_OPEN',study_version=STUDY_VERSION,
                comparison_contract=VERSION,integrated_parent_sha256=digest(integrated),
                source_provenance=provenance,belt_rim_width_mm=25.,candidates=out,
                limitations=['Coaxial pairs only; bearing envelopes do not resolve inner/outer ring geometry.',
                             'Face contact is not a structural connection. Missing inward stops are explicit.',
                             'Added masses are separate stock sensitivities, not integrated moving mass or a mass lower bound.',
                             'No release, cost, manufacturing or procurement authority.'])

def manifest(result):
    return dict(study_version=STUDY_VERSION,comparison_contract=VERSION,
                integrated_parent_sha256=result['integrated_parent_sha256'],
                source_provenance=result['source_provenance'],
                canonical_report_sha256=digest(result))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence-dir',type=Path,default=ROOT/'results')
    p.add_argument('--report',type=Path,required=True)
    p.add_argument('--manifest',type=Path,required=True)
    a=p.parse_args()
    result=report(a.evidence_dir)
    a.report.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    a.manifest.write_text(json.dumps(manifest(result),indent=2,allow_nan=False)+'\n')
