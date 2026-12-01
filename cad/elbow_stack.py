"""Dimensioned elbow section and conditional load/mass screen, NOT released CAD."""
import argparse
from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path
import numpy as np
from envelope import ROOT, load_model
from refine_layout import CANDIDATES, forearm_resultants
from scope import validate_scope
from alba2_model import simulate_corotation
from mass_budget import ledger


@dataclass(frozen=True)
class Stack:
    # SKF W 61904 catalogue envelope (not procurement freeze).
    bearing_bore_mm: float = 20.
    bearing_od_mm: float = 37.
    bearing_width_mm: float = 9.
    bearing_C0_N: float = 3650.
    bearing_mass_proxy_kg: float = .040
    bearing_spacing_mm: float = 30.
    shaft_id_mm: float = 12.
    shaft_root_z_mm: float = -28.
    shaft_end_z_mm: float = 24.
    hub_radius_mm: float = 21.5
    hub_half_mm: float = 21.
    rim_inner_mm: float = 31.
    rim_outer_mm: float = 34.5
    web_width_mm: float = 2.5
    adapter_bore_radius_mm: float = 13.
    insert_radius_mm: float = 8.8
    insert_bore_radius_mm: float = 6.
    insert_overlap_mm: float = 40.
    steel_density_kg_m3: float = 7850.
    aluminium_density_kg_m3: float = 2810.


def annular_mass(ro,ri,length,rho):
    if not (0 <= ri < ro and length > 0 and rho > 0):
        raise ValueError('invalid annular solid')
    return math.pi*(ro*ro-ri*ri)*length*1e-9*rho


def validate_stack(m,s):
    validate_scope(m)
    if not all(math.isfinite(x) for x in asdict(s).values()):
        raise ValueError('nonfinite stack')
    # Lock bearing catalogue data, and the structural/material assumptions used here.
    for key in ('bearing_bore_mm','bearing_od_mm','bearing_width_mm','bearing_C0_N',
                'bearing_mass_proxy_kg','steel_density_kg_m3','aluminium_density_kg_m3'):
        if getattr(s,key)!=getattr(Stack(),key): raise ValueError('unsupported catalogue/material proxy: '+key)
    z=CANDIDATES['reduced_chord_and_offset'].forearm_z_mm
    pitch_r=m.belts.remote_teeth*m.belts.pitch*1000/(2*math.pi)
    width=m.belts.remote_width*1000
    flange_half=width/2+4
    seat_end=s.bearing_spacing_mm/2+s.bearing_width_mm/2
    if not (0<s.shaft_id_mm<s.bearing_bore_mm and s.bearing_spacing_mm>s.bearing_width_mm
            and s.hub_half_mm>=seat_end+1 and s.shaft_root_z_mm<=-s.hub_half_mm-3
            and s.shaft_end_z_mm>=seat_end and s.shaft_end_z_mm<z
            and s.hub_half_mm<z and s.shaft_root_z_mm<=-flange_half-3
            and s.hub_radius_mm>=s.bearing_od_mm/2+3
            and s.hub_radius_mm<s.rim_inner_mm<s.rim_outer_mm<pitch_r
            and 0<s.web_width_mm<=width
            and s.bearing_bore_mm/2<s.adapter_bore_radius_mm<s.hub_radius_mm
            and 0<s.insert_bore_radius_mm<s.insert_radius_mm<9
            and s.insert_overlap_mm==m.bond.bond_overlap_mm
            and s.insert_overlap_mm< m.arm.L1*1000-2*CANDIDATES['reduced_chord_and_offset'].spar_trim_mm):
        raise ValueError('incompatible elbow section dimensions')
    return {'bearing_centres_mm':[-s.bearing_spacing_mm/2,s.bearing_spacing_mm/2],
            'bearing_outer_axial_limits_mm':[-seat_end,seat_end],
            'hub_axial_limits_mm':[-s.hub_half_mm,s.hub_half_mm],
            'root_face_z_mm':s.shaft_root_z_mm,'forearm_plane_z_mm':z,
            'hub_wall_mm':s.hub_radius_mm-s.bearing_od_mm/2,
            'hub_to_root_face_gap_mm':-s.hub_half_mm-s.shaft_root_z_mm,
            'wrap_to_root_face_gap_mm':-flange_half-s.shaft_root_z_mm,
            'rim_to_pitch_mm':pitch_r-s.rim_outer_mm,
            'insert_radial_bondline_mm':9-s.insert_radius_mm}


def remote_torque_corotation(m,payload,q,ddq):
    """Distal rigid-body torque, not motor residual: no rotor/base hub inertia.

    At phi1=phi2 in absolute coordinates, Coriolis term is zero. The shoulder
    balancer adds torque upstream of the remote belt, not at the elbow.
    Belt inertia/loss, payload COM offset and friction are omitted.
    """
    a=m.arm; mt=payload+a.tool_mass
    return ((a.I2+a.m2*a.c2**2+mt*a.L2**2+a.m2*a.L1*a.c2+mt*a.L1*a.L2)*np.asarray(ddq)
            +9.81*(a.m2*a.c2+mt*a.L2)*np.cos(q))


def report(m,s=Stack()):
    geo=validate_stack(m,s); l=CANDIDATES['reduced_chord_and_offset']
    # Simple uniform, unnotched hollow section at the assumed cantilever root.
    # Belt proof and distal resultant are independently summed in magnitude.
    ro=s.bearing_bore_mm/2000; ri=s.shaft_id_mm/2000
    I=math.pi/4*(ro**4-ri**4); area=math.pi*(ro**2-ri**2)
    z0=s.shaft_root_z_mm/1000; z=l.forearm_z_mm/1000
    r=m.belts.remote_teeth*m.belts.pitch/(2*math.pi)
    rows=[]
    for payload,T in [(3.,.5),(5.,.65)]:
        _,q,dq,ddq,_=simulate_corotation(m,payload,60.,T)
        F=forearm_resultants(m,payload,q,dq,ddq)
        Fmax=float(np.max(np.linalg.norm(F,axis=1)))
        proof=m.belts.remote_proof_reaction
        a,b=-s.bearing_spacing_mm/2000,s.bearing_spacing_mm/2000
        # Same point-load idealization as refine_layout; independent proof sum.
        RA=proof/2+Fmax*abs((b-z)/(b-a)); RB=proof/2+Fmax*abs((z-a)/(b-a))
        M=proof*abs(z0)+Fmax*abs(z-z0)
        tau=remote_torque_corotation(m,payload,q,ddq)
        te=float(np.max(np.abs(tau)))/r
        static_tau=float(remote_torque_corotation(m,payload,0.,0.))
        rows.append({'payload_kg':payload,'move_s':T,'sampled_distal_resultant_N':Fmax,
                     'sampled_remote_torque_peak_Nm':float(np.max(np.abs(tau))),
                     'horizontal_static_remote_torque_Nm':static_tau,
                     'horizontal_static_effective_tension_N':static_tau/r,
                     'sampled_effective_tension_peak_N':te,
                     'independent_belt_proof_plus_sampled_radial_reactions_N':[RA,RB],
                     'C0_over_radial_screen_only':s.bearing_C0_N/max(RA,RB),
                     'root_bending_moment_screen_Nm':M,
                     'unnotched_root_bending_stress_screen_MPa':M*ro/I/1e6,
                     'root_mean_section_shear_screen_MPa':(proof+Fmax)/area/1e6})
    # Non-overlapping annular proxies: hub sleeve, rim, radial web, adapter,
    # stationary spindle and internal inserts. Real teeth, retainers, bridge,
    # fasteners, encoder, fillets and shaft shoulders are NOT represented.
    width=m.belts.remote_width*1000; z=l.forearm_z_mm
    alu=s.aluminium_density_kg_m3; steel=s.steel_density_kg_m3
    masses={
        'two_bearings_assumed':2*s.bearing_mass_proxy_kg,
        'stationary_spindle_proxy':annular_mass(s.bearing_bore_mm/2,s.shaft_id_mm/2,s.shaft_end_z_mm-s.shaft_root_z_mm,steel),
        'rotating_hub_sleeve_proxy':annular_mass(s.hub_radius_mm,s.bearing_od_mm/2,2*s.hub_half_mm,alu),
        'tooth_rim_annulus_proxy':annular_mass(s.rim_outer_mm,s.rim_inner_mm,width,alu),
        'radial_web_proxy':annular_mass(s.rim_inner_mm,s.hub_radius_mm,s.web_width_mm,alu),
        'offset_adapter_proxy':annular_mass(s.hub_radius_mm,s.adapter_bore_radius_mm,z-s.hub_half_mm,alu),
        'two_upper_internal_inserts_proxy':2*annular_mass(s.insert_radius_mm,s.insert_bore_radius_mm,s.insert_overlap_mm,alu)}
    old=ledger(m)
    # Compare combined allocations rather than double-counting old elbow set.
    allocated=sum(x['mass_kg'] for x in old if (x['owner'],x['name']) in {
        ('upper','tip block/insert'),('fore','root block/insert'),('fore','elbow pulley/hub/bearing rotating set')})
    existing=sum(x['mass_kg'] for x in old if x['owner'] in ('upper','fore'))
    subtotal=sum(masses.values()); budget=m.arm.moving_arm_mass_target-(existing-allocated)
    return {'status':'SECTION_SCREEN_ONLY_OPEN','stack_mm_and_assumptions':asdict(s),'section':geo,
            'loads':rows,'mass':{'component_proxy_kg':masses,'subtotal_kg':subtotal,
                'previous_combined_elbow_allocation_kg':allocated,'available_combined_elbow_budget_kg':budget,
                'substitution_sensitivity_kg':existing-allocated+subtotal,
                'remaining_mass_budget_kg':budget-subtotal},
            'omitted':['actual tooth profile/flanges and bearing catalogue mass','root bridge/forearm attachment, shaft shoulders, fasteners, spacers, bearing fits/preload, encoder','shaft fatigue, local stress, thrust, housing deformation, bearing life','base balancer force/guide reactions, belt installation tension, relative belt motion and friction','end-block/bond load transfer, full 3D collision and tolerances'],
            'scope':'Ideal radial reactions and uniform cantilever section under independent proof + sampled co-rotation distal force. Not comprehensive bearing loads, a strength approval, a certified bound or a mass lower bound. Balancer is upstream; remote belt carries total distal torque even when motor holding torque is reduced.'}


def section_scad(m,s=Stack()):
    validate_stack(m,s); z=CANDIDATES['reduced_chord_and_offset'].forearm_z_mm
    w=m.belts.remote_width*1000; b=s.bearing_spacing_mm/2; bw=s.bearing_width_mm
    # Local coaxial solids; exclude attachment bridge, mounting details and actual teeth.
    # cutaway makes intended nesting visible. Dimensions mm.
    out=['// Elbow local section proxies, mm. Not fabrication CAD.', '$fn=96;',
         'module ring(ro,ri,z0,z1){ difference(){translate([0,0,z0]) cylinder(r=ro,h=z1-z0); translate([0,0,z0-0.01]) cylinder(r=ri,h=z1-z0+0.02);}}',
         'module cutaway(){ intersection(){children();translate([-100,0,-100]) cube([200,100,200]);}}']
    def ring(color,ro,ri,z0,z1): out.append(f'color("{color}") cutaway() ring({ro:.6f},{ri:.6f},{z0:.6f},{z1:.6f});')
    ring('DimGray',s.bearing_bore_mm/2,s.shaft_id_mm/2,s.shaft_root_z_mm,s.shaft_end_z_mm)
    for c in (-b,b): ring('Silver',s.bearing_od_mm/2,s.bearing_bore_mm/2,c-bw/2,c+bw/2)
    ring('RoyalBlue',s.hub_radius_mm,s.bearing_od_mm/2,-s.hub_half_mm,s.hub_half_mm)
    ring('Orange',s.rim_outer_mm,s.rim_inner_mm,-w/2,w/2)
    ring('RoyalBlue',s.rim_inner_mm,s.hub_radius_mm,-s.web_width_mm/2,s.web_width_mm/2)
    ring('SteelBlue',s.hub_radius_mm,s.adapter_bore_radius_mm,s.hub_half_mm,z)
    return '\n'.join(out)+'\n'


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--report',type=Path,default=ROOT/'results/cad_elbow_stack.json')
    ap.add_argument('--scad',type=Path,default=ROOT/'cad/elbow_stack_section.scad')
    args=ap.parse_args();m=load_model(ROOT/'config/nominal.toml')
    args.report.write_text(json.dumps(report(m),indent=2)+'\n')
    args.scad.write_text(section_scad(m))

if __name__=='__main__': main()
