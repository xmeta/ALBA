"""Independent catalogue-geometry screen; not a physical design release."""
import argparse
import hashlib
import json
import math
import tomllib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
VERSION='alba-domestic-belt-screen-v1'

def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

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

def report(config_path=ROOT/'config/domestic_belt_candidates.json',nominal_path=ROOT/'config/nominal.toml'):
    cfg=json.loads(config_path.read_text());nom=tomllib.loads(nominal_path.read_text())
    if cfg['schema_version']!='alba-domestic-belt-candidates-v1':raise ValueError('schema mismatch')
    b=nom['belts'];p=cfg['pitch_mm'];width=cfg['width_mm']
    if not math.isclose(p,b['pitch']*1000) or any(not math.isclose(width,b[k]*1000) for k in ('primary_width','remote_width')):
        raise ValueError('nominal comparison mismatch')
    gap=nom['geometry']['primary_pitch_circle_clearance_min']*1000;mesh=b['minimum_teeth_in_mesh']
    specs={'j1':(b['primary_small_teeth'],b['j1_large_teeth'],b['j1_length']*1000),
           'j2_primary':(b['primary_small_teeth'],b['j2_large_teeth'],b['j2_length']*1000),
           'j2_remote':(b['remote_teeth'],b['remote_teeth'],b['remote_length']*1000)}
    nominal={k:geometry(p,*v,gap,mesh) for k,v in specs.items()}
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
                g['pulley_tooth_listing']=[dict(teeth=z,status=('LISTED_REFERENCE_NOT_CONFIRMED_ORDERABLE' if z in ref['listed_required_teeth'] else 'NOT_LISTED_CONFIRM_CUSTOM') if ref else 'NOT_CHECKED') for z in (z1,z2)]
                g['actual_pulley_geometry']=None;g['actual_mass_kg']=None;g['actual_inertia_kgm2']=None;g['price_jpy']=None
                stages[k]=g
            rows.append(dict(candidate_id=f'{key}-J1-{L}',family=f['family'],source_url=f['url'],
                stages=stages,reference_pulley_observation=f['pulley_reference'],unknowns=cfg['unknowns'],
                supplier_approved=False,physical_gates='OPEN'))
    return dict(study_version=VERSION,status='CATALOGUE_GEOMETRY_ONLY_OPEN',source_observation_date=cfg['observation_date'],
                source_revision=cfg['source_revision'],config_sha256=digest(cfg),
                nominal_file_sha256=hashlib.sha256(nominal_path.read_bytes()).hexdigest(),
                nominal_geometry=nominal,primary_gap_target_mm=gap,ideal_mesh_target=mesh,
                candidates=rows,actual_selected_candidate_id=None,physical_gates='OPEN')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report',type=Path,required=True)
    a=p.parse_args();a.report.write_text(json.dumps(report(),indent=2,allow_nan=False)+'\n')
