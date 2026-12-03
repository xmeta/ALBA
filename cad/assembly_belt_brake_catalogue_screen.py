"""Catalogue-only direct load-side holding screen; not a brake selection."""
import copy
import math
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'optimization'))
from evidence_contract import digest

CATALOGUE = (
    dict(model='SL 50012A00-0001',url='https://www.kendrion.com/en/productfinder/group/product/brakes/sl-50012a00-0001',
         static_Nm=11.,switching_energy_J=1150.,emergency_stop_count=200,
         voltage_V=24.,coil_W=25.,outer_mm=127.,inner_mm=63.,axial_mm=29.3,
         hub_mm=55.,mass_kg=None,observed_date_JST='2026-12-04'),
    dict(model='KS 10110A00-0001',url='https://www.kendrion.com/en/productfinder/group/product/brakes/ks-10110a00-0001',
         static_Nm=16.,switching_energy_J=600.,emergency_stop_count=500,
         voltage_V=24.,coil_W=20.8,outer_mm=102.,inner_mm=27.,axial_mm=43.,
         hub_mm=12.,mass_kg=1.9,observed_date_JST='2026-12-04'),
)


def screen(report):
    parent,=report['mechanism_studies']['belt']['layouts']
    if parent['actual_feasibility']!='unknown' or parent['physical_gates']!='OPEN' or parent['hardware_motion_authorized'] is not False:
        raise ValueError('research scope required')
    req=parent['retention']['modeled_requirements']
    if sorted(r['payload_kg'] for r in req)!=[3.,5.]: raise ValueError('payload coverage')
    gates=copy.deepcopy(parent['physical_tests'])
    if len(gates)!=14 or any(r['status']!='OPEN' for r in gates): raise ValueError('physical gate coverage')
    stator,=[p for p in parent['geometry']['components'] if p['id']=='hold_elbow_stator']
    diameter=2*stator['dimensions_mm'][0]
    rows=[]
    for entry in CATALOGUE:
        demand=[]
        for r in req:
            elbow=r['static_relative_elbow_hold_Nm']; shoulder=r['static_relative_shoulder_hold_Nm']
            fixed=r['fixed_shoulder_elbow_kinetic_plus_gravity_reference_J']; whole=r['whole_kinetic_plus_gravity_reference_J']
            if not all(type(x) in (int,float) and math.isfinite(x) and x>0 for x in (elbow,shoulder,fixed,whole)):
                raise ValueError('invalid reference demand')
            demand.append(dict(payload_kg=r['payload_kg'],static_elbow_Nm=elbow,static_shoulder_Nm=shoulder,
                fixed_shoulder_elbow_energy_reference_J=fixed,whole_energy_reference_J=whole,
                catalogue_elbow_static_ratio=entry['static_Nm']/elbow,
                catalogue_shoulder_static_ratio=entry['static_Nm']/shoulder,
                catalogue_fixed_shoulder_elbow_energy_ratio=entry['switching_energy_J']/fixed,
                catalogue_whole_energy_reference_ratio=entry['switching_energy_J']/whole,
                actual_safety_factor=None,actual_energy_capacity_J=None))
        rows.append(dict(catalogue=copy.deepcopy(entry),catalogue_source_digest=digest(entry),
            demand_comparison=demand,existing_elbow_stator_stock_diameter_mm=diameter,
            catalogue_outer_diameter_delta_mm=entry['outer_mm']-diameter,
            actual_rotor_stator_mass_partition=None,actual_installed_fit=None,actual_capacity=None,
            actual_engagement_s=None,actual_complete_BOM=None,actual_complete_cost_JPY=None,
            RFQ=dict(sent=False,lots={str(n):dict(actual_quantity=None,actual_quote_JPY=None) for n in (1,10,100)},
                required_specification='Mounting drawing, rotor/stator mass and inertia, switching time, permissible energy vs duty and temperature, brake control, independent failure containment, actual interface fit and proof test')))
    return dict(parent_candidate_id=parent['candidate_id'],parent_digest=digest(parent),catalogue_screen=rows,
        physical_tests=gates,actual_feasibility='unknown',physical_gates='OPEN',hardware_motion_authorized=False,
        procurement_authorized=False,release_authority=False,finite_mechanical_observations=[],
        scope='Direct 1:1 load-side comparison with parent reference demands, not installed capacity or safety factors. Existing 100mm stator stock is not available assembly envelope. Added brake mass, joint inertia, actual fault speed, dynamic torque, heat and actual installation not closed. No design IDs added.')
