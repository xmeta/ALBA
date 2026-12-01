"""Mass/section trade study; same ideal cantilever load path as elbow_stack.
No structural acceptance or procurement approval. Units mm, N, kg, MPa.
"""
import argparse
from dataclasses import asdict, dataclass
import itertools
import json
import math
from pathlib import Path
from envelope import ROOT, load_model
from elbow_stack import report as baseline_report, annular_mass
from refine_layout import CANDIDATES

SKF_CATALOG='https://cdn.skfmediahub.skf.com/api/public/0901d1968063464b/pdf_preview_medium/0901d1968063464b_pdf_preview_medium.pdf#page=61'
SKF_W='https://www.skf.com/in/products/rolling-bearings/ball-bearings/deep-groove-ball-bearings/productid-W%2061904'
@dataclass(frozen=True)
class Bearing:
    name:str; bore_mm:float; od_mm:float; width_mm:float; C_N:float; C0_N:float
    catalog_mass_kg:float; allocated_mass_kg:float; source:str; revision:str

# SKF Japanese rolling bearing catalogue printed p.354 / PDF p.61; exact
# sealed designations. Do not mix C values from stainless and bearing steel.
BEARINGS=(Bearing('61804-2RS1',20,32,7,4030,2320,.018,.020,SKF_CATALOG,'printed p.354; edition not established'),
          Bearing('61903-2RS1',17,30,7,4620,2550,.017,.020,SKF_CATALOG,'printed p.354; edition not established'),
          Bearing('61803-2RS1',17,26,5,2030,1270,.0082,.009,SKF_CATALOG,'printed p.354; edition not established'))
BASE_BEARING=Bearing('W 61904',20,37,9,5530,3650,.0364,.040,SKF_W,'live product page; revision not stated')
ACCESSED='2026-12-01'

# Explicit exploratory filters, NOT material allowables or bearing safety factors.
RESERVE_KG=.020
MIN_RADIAL_RATIO=2.
STRESS_SCREEN_MPA=150.
MIN_WALL_MM=1.5


def evaluate(m,b,spacing,shaft_id):
    return _evaluate(m,b,spacing,shaft_id,baseline_report(m))


def _evaluate(m,b,spacing,shaft_id,base):
    if b not in BEARINGS: raise ValueError('unsupported bearing')
    if spacing not in (20,24,30) or shaft_id not in (12,14,16): raise ValueError('unsupported trade point')
    if (b.bore_mm-shaft_id)/2<MIN_WALL_MM: raise ValueError('thin shaft wall')
    offset=CANDIDATES['reduced_chord_and_offset'].forearm_z_mm
    half=spacing/2+b.width_mm/2+1.5
    root=-max(half+7.,m.belts.remote_width*500+4.+3.)
    end=spacing/2+b.width_mm/2+2.
    hub_r=b.od_mm/2+3.; rim_inner=31.; rim_outer=34.5
    if not (end<offset and half<offset and hub_r<rim_inner): raise ValueError('incompatible axial/radial stations')
    alu=2810.; steel=7850.; r=b.bore_mm/2
    mass={'bearings':2*b.allocated_mass_kg,
          'shaft':annular_mass(r,shaft_id/2,end-root,steel),
          'hub':annular_mass(hub_r,b.od_mm/2,2*half,alu),
          'rim':annular_mass(rim_outer,rim_inner,m.belts.remote_width*1000,alu),
          'web':annular_mass(rim_inner,hub_r,2.5,alu),
          'adapter':annular_mass(hub_r,r+1.,offset-half,alu),
          'inserts':2*annular_mass(8.8,6.,m.bond.bond_overlap_mm,alu)}
    subtotal=sum(mass.values()); budget=base['mass']['available_combined_elbow_budget_kg']
    # Maximum of sampled force magnitudes for the two declared trajectories.
    f=max(x['sampled_distal_resultant_N'] for x in base['loads']); proof=m.belts.remote_proof_reaction
    a=-spacing/2; z_b=spacing/2
    R=[proof/2+f*abs((z_b-offset)/spacing),proof/2+f*abs((offset-a)/spacing)]
    M=(proof*abs(root)+f*abs(offset-root))/1000
    I=math.pi/64*(b.bore_mm**4-shaft_id**4)*1e-12
    stress=M*r/1000/I/1e6
    ratio=b.C0_N/max(R)
    flags={'mass_with_reserve':subtotal+RESERVE_KG<=budget,'radial_ratio':ratio>=MIN_RADIAL_RATIO,'nominal_bending':stress<=STRESS_SCREEN_MPA}
    return dict(bearing=b.name,spacing_mm=spacing,shaft_id_mm=shaft_id,shaft_wall_mm=(b.bore_mm-shaft_id)/2,
                root_z_mm=root,shaft_end_z_mm=end,hub_half_mm=half,components_kg=mass,subtotal_kg=subtotal,
                budget_remaining_after_reserve_kg=budget-subtotal-RESERVE_KG,radial_reactions_N=R,C0_over_radial_screen=ratio,
                root_bending_Nm=M,unnotched_stress_MPa=stress,shaft_EI_Nm2=200e9*I,
                exploratory_filters=flags,all_exploratory_filters=all(flags.values()))


def report(m):
    base=baseline_report(m)
    cases=[_evaluate(m,b,s,d,base) for b,s,d in itertools.product(BEARINGS,(20,24,30),(12,14,16)) if (b.bore_mm-d)/2>=MIN_WALL_MM]
    return dict(status='TRADE_SCREEN_ONLY_OPEN',accessed=ACCESSED,catalogue=[asdict(b) for b in (BASE_BEARING,*BEARINGS)],
                baseline_catalogue_mass_delta_two_kg=2*(BASE_BEARING.allocated_mass_kg-BASE_BEARING.catalog_mass_kg),
                baseline_subtotal_kg=base['mass']['subtotal_kg'],budget_kg=base['mass']['available_combined_elbow_budget_kg'],
                assumed_reserve_kg=RESERVE_KG,assumed_radial_ratio_threshold=MIN_RADIAL_RATIO,assumed_unnotched_stress_threshold_MPa=STRESS_SCREEN_MPA,
                case_count=len(cases),passing_count=sum(x['all_exploratory_filters'] for x in cases),cases=cases,
                scope='Same ideal cantilever point loads and omitted load paths as elbow_stack. Screening thresholds and reserve are hypotheses, not qualification. Actual tooth/flange, bridge, retention, bearing fit/preload, material fatigue, cable/encoder, balancer guide forces and real tolerances remain OPEN. No nominal design changed.')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--report',type=Path,default=ROOT/'results/cad_lightweight_elbow.json');args=ap.parse_args()
    args.report.write_text(json.dumps(report(load_model(ROOT/'config/nominal.toml')),indent=2)+'\n')
