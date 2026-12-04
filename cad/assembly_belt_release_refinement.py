"""Detailed nominal clamp seating and release guide; no rated brake."""
import copy
import math
from pathlib import Path
from assembly_joint_frame_refinement import setup
from assembly_attachment_study import part
from assembly_mechanism_mounts import updated_ledger, brake_demand
from assembly_geometry import ROOT, _source_case
from assembly_improved_comparison import modified_retention, require
from envelope import load_model
from integrated_elbow import model_from_rows
from harmonized_mechanical_front import tracks, canonical_boxes
from four_architecture_front import evaluate


def detail_parts(base):
    by={p['id']:p for p in base['geometry']['components']}; parts=[]; contacts=copy.deepcopy(base['proposed_contacts'])
    # The old hub occupied rotor material and the two lining proxies occupied
    # the aluminum faces. Replace those volumes with separate nominal stock.
    require(by['hold_elbow_rotor']['dimensions_mm']==[30.,6.,15.] and by['hold_hub_stock']['dimensions_mm']==[21.,6.,15.],'hub parent stock')
    require(by['hold_elbow_stator']['dimensions_mm']==[50.,5.,22.] and by['hold_pressure_plate']['dimensions_mm']==[30.,4.,22.],'lining parent stock')
    parts.extend([part('hold_elbow_rotor','fore','ring',[240.,0.,54.],[30.,6.,21.],'Rotor annulus with nominal hub bore; actual key, hub locking and fit unqualified'),
                  part('hold_elbow_stator','upper','ring',[240.,0.,48.25],[50.,4.5,22.],'Fixed face relieved by 0.5 mm for lining; actual lining fit and attachment unknown'),
                  part('hold_pressure_plate','upper','ring',[240.,0.,59.25],[30.,3.5,22.],'Pressure face relieved by 0.5 mm for lining; actual fit and attachment unknown')])
    for s in (-1,1):
        tag=str(s); y=s*42.
        require(by['hold_spring_stock_'+tag]['dimensions_mm']==[5.,11.,2.] and by['hold_guide_'+tag]['dimensions_mm']==[1.8,15.,0.],'spring guide parent stock')
        parts.extend([
            part('hold_spring_stock_'+tag,'upper','ring',[240.,y,67.],[5.,10.,2.],'Spring space between seat z62 and cap z72; actual coil, solid height, fatigue and mass unknown',False),
            part('hold_guide_'+tag,'upper','ring',[240.,y,68.5],[1.8,19.,0.],'Extended moving guide/pull-rod stock; actual pin strength and release attachment unknown'),
            part('hold_spring_seat_'+tag,'upper','ring',[240.,y,61.5],[6.,1.,2.2],'Lower spring seat stock; actual washer retention, pin hole, hardness and flatness unknown'),
            part('hold_guide_bush_'+tag,'upper','ring',[240.,y,74.],[2.1,4.,1.9],'Bushing in 4.4 mm cap bore; nominal radial gaps only, real retention/fit unknown'),
            part('hold_guide_bush_flange_'+tag,'upper','ring',[240.,y,76.5],[4.,1.,1.9],'Bushing flange at cap upper face; fit, fatigue, actual material unknown'),
            part('hold_release_stock_'+tag,'upper','ring',[240.,y,80.],[7.,6.,2.2],'Shifted release actuator envelope preserves height, actual force, stroke, response, mass and heating unknown',False)])
        contacts.extend([[f'hold_spring_seat_{tag}',f'hold_pressure_wing_{tag}'],[f'hold_spring_seat_{tag}',f'hold_spring_stock_{tag}'],
            [f'hold_guide_bush_{tag}',f'hold_cap_stock_{tag}'],[f'hold_guide_bush_flange_{tag}',f'hold_cap_stock_{tag}'],
            [f'hold_guide_bush_{tag}',f'hold_guide_bush_flange_{tag}'],[f'hold_guide_bush_{tag}',f'hold_guide_{tag}'],
            [f'hold_guide_bush_flange_{tag}',f'hold_guide_{tag}'],[f'hold_guide_{tag}',f'hold_release_stock_{tag}'],
            [f'hold_guide_bush_flange_{tag}',f'hold_release_stock_{tag}']])
    return parts,contacts


def generate(report,sources,directory):
    base,=report['clearance_studies']['belt']['layouts']; parts,contacts=detail_parts(base)
    row=setup(base,parts,contacts,Path(directory)/'belt_release_seat','|release-seat-v1')
    ledger=updated_ledger(base['mass_ledger'],row['replaced_ids'],parts); model=load_model(ROOT/'config/nominal.toml')
    seed,=[p for p in report['packages'] if p['architecture']=='belt']; src=_source_case(sources,'belt',seed['source_identity'][:2]+['G_tip_compact'])
    _,u,f=model_from_rows(model,ledger)
    common,detail=evaluate(model,ledger,dict(upper_mass_com_I=list(u),fore_mass_com_I=list(f)),tracks(),canonical_boxes(src))
    require(detail['matched_cycle_count']==24 and detail['stop_count']==192,'common coverage')
    ret=modified_retention('belt',[u,f],u[0]+f[0]); demands=[]
    for r in ret['modeled_requirements']:
        for mu in (.1,.2,.3):
            d=brake_demand(r['static_relative_elbow_hold_Nm'],22.,30.,mu)
            for rate in (10.,50.,100.):
                for travel in (.25,.5,1.):
                    force=d['clamp_force_N']/2; release=force+rate*travel
                    demands.append(dict(payload_kg=r['payload_kg'],**d,assumed_rate_N_mm=rate,assumed_release_travel_mm=travel,
                        per_spring_static_N=force,per_spring_release_N=release,assumed_equal_load_sharing=True,
                        compressed_space_mm=10.-travel,assumed_preload_compression_mm=force/rate,
                        implied_unloaded_length_mm=10.+force/rate,nominal_guide_axial_traction_MPa=release/(math.pi*1.8**2),
                        actual_spring_solid_height_mm=None,actual_spring_force_N=None,actual_release_force_N=None,
                        actual_dynamic_force_N=None,actual_engagement_time_s=None,actual_heat_capacity_J=None,actual_life_cycles=None,
                        energy_reference_J=r['fixed_shoulder_elbow_kinetic_plus_gravity_reference_J']))
    row.update(architecture='belt',mass_ledger=ledger,modeled_link_mass_com_inertia=[u,f],before_common=base['stock_only_common_metrics'],
        stock_only_common_metrics=common,common_comparison_detail=detail,retention=ret,spring_sensitivity=demands,
        nominal_release_geometry=dict(spring_space_mm=10.,seat_height_mm=1.,guide_diameter_mm=3.6,bushing_bore_mm=3.8,
            bushing_OD_mm=4.2,cap_bore_mm=4.4,guide_radial_gap_mm=.1,bushing_cap_radial_gap_mm=.1,
            actual_dynamic_clearance_mm=None,actual_tolerance_stack_mm=None,actual_sliding_friction=None,actual_release_travel_mm=None,
            actual_engagement_time_s=None,actual_fastener_capacity_N=None),
        elbow_load_path=['link_fore_bridge','hold_output_spacer','hold_hub_stock','hold_elbow_rotor','hold_lining_lower / hold_lining_upper',
            'hold_elbow_stator / hold_pressure_plate','hold_pressure_wing_±1','hold_spring_seat_±1 / spring / cap / frame','hold_elbow_post_±1','hold_elbow_root_±1','link_upper_bridge'],
        shoulder_load_path=copy.deepcopy(base['shoulder_load_path']),assembly_order=['Fit relieved rotor/hub; actual keyed fit unqualified',
            'Fit lining and relieved reaction faces','Fit seat, bushing and pull rod; qualify sliding/retention and spring','Fit shifted release and cap; qualify stroke, fault response and containment'],
        mass_scope='Aluminum stock only; removed nominal overlapping hub and lining-face allocation, real spring/lining/actuator/fastener/bushing material and mass unqualified.',
        actual_spring_rate_N_mm=None,actual_preload_N=None,actual_release_force_N=None,actual_engagement_time_s=None,actual_life_cycles=None,
        actual_dynamic_capacity=None,actual_friction_coefficient=None)
    return dict(layouts=[row],release_authority=False)
