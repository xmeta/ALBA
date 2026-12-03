"""ILM mount-to-link reaction stock and conditional stiffness/thermal sensitivity.

No installed capacity or fit inferred from nominal stock. The complete motor
kit envelope is not a resolved rotor/stator geometry.
"""
import copy
import math
from pathlib import Path
from assembly_attachment_study import part, mass_rows, rfqs, snapshot
from assembly_geometry import ROOT, _source_case
from assembly_ilm_mount_dynamics import retention, support_force_reference
from assembly_refinement import ilm_electrical, ilm_partition
from assembly_improved_comparison import require, finite
from envelope import load_model
from integrated_elbow import model_from_rows
from harmonized_mechanical_front import tracks, canonical_boxes
from four_architecture_front import evaluate
from direct_drive_reference import summarize
from motor_catalogue_reference import reference
from evidence_contract import digest
import tomllib


def annular_reference(ro, ri, h, torque, force, E, G, conductivity):
    """Ideal uniform annulus; excludes interfaces, stress concentrations and contacts."""
    require(all(finite(x) and x>0 for x in (ro,ri,h,E,G,conductivity))
            and ro>ri and all(finite(x) and x>=0 for x in (torque,force)), 'invalid annulus')
    a,b,L=ro/1000,ri/1000,h/1000
    A=math.pi*(a*a-b*b); J=math.pi*(a**4-b**4)/2; I=J/2
    return dict(section_area_m2=A,polar_m4=J,
        ideal_torsional_stiffness_Nm_rad=G*J/L,
        ideal_twist_rad=torque*L/(G*J),
        ideal_torsion_shear_MPa=torque*a/J/1e6,
        single_cantilever_radial_stiffness_N_m=3*E*I/L**3,
        single_cantilever_radial_displacement_m=force*L**3/(3*E*I),
        single_cantilever_bending_MPa=force*L*a/I/1e6,
        ideal_axial_thermal_resistance_K_W=L/(conductivity*A),
        ideal_radial_thermal_resistance_K_W=math.log(a/b)/(2*math.pi*conductivity*L),
        actual_stiffness_Nm_rad=None,actual_temperature_C=None)


def bridge_parts(g, flange_radius):
    by={x['id']:x for x in g['components']}
    housing=by['ilm_housing_stock_proposal']; sleeve=by['ilm_shaft_sleeve_stock_proposal']
    root=by['link_upper_bridge']; fore=by['elbow_rotor_extension']
    require(housing['dimensions_mm']==[61.5,52.4,57.5] and
            sleeve['dimensions_mm']==[37.,54.2,32.] and
            fore['dimensions_mm']==[20.5,27.,18.], 'mount source geometry')
    require(flange_radius in (65.,70.),'flange hypothesis')
    # Housing flange meets the existing housing end face; output ring closes
    # the 11.5 mm radial gap between sleeve and existing rotor extension.
    bottom=-housing['dimensions_mm'][1]/2
    top=sleeve['dimensions_mm'][1]/2
    zfore=fore['reference_center_mm'][2]+fore['dimensions_mm'][1]/2
    upper_bottom=root['reference_center_mm'][2]-root['dimensions_mm'][2]/2
    h=zfore-top
    require(h>0 and upper_bottom>bottom,'axial interface')
    parts=[part('ilm_reaction_flange','upper','ring',[240.,0.,bottom-3.],
                [flange_radius,6.,57.5],
                'Housing flange face/fasteners, thermal contact, actual material and fit unknown'),
           part('ilm_output_bridge','fore','ring',[240.,0.,(top+zfore)/2],
                [37.,h,18.],
                'Output bridge annulus; sleeve and rotor extension contact/fasteners, bearing clearance and runout unknown')]
    contacts=[['ilm_reaction_flange','ilm_housing_stock_proposal'],
              ['ilm_output_bridge','ilm_shaft_sleeve_stock_proposal'],
              ['ilm_output_bridge','elbow_rotor_extension'],
              ['ilm_output_bridge','link_fore_bridge']]
    # Paired stock pads, symmetric in y, bridge flange to existing upper
    # reaction structure. Gross stock sum (not Boolean union or finished mass).
    for sign in (-1,1):
        name='ilm_reaction_pad_'+str(sign)
        parts.append(part(name,'upper','box',[195.,sign*18.,(bottom-6.+upper_bottom)/2],
            [20.,8.,upper_bottom-(bottom-6.)],
            'Machine mating seats and bolt holes; verify motor envelope clearance and load transfer'))
        contacts.extend([[name,'ilm_reaction_flange'],[name,'link_upper_bridge']])
    return parts,contacts


def generate(report,sources,directory):
    old=report['next_design_studies']['ilm']
    variant,=[v for v in report['improved_cad']['variants'] if 'mount_study' in v]
    g=variant['mount_study']['geometry']
    require(old['mount_geometry_digest']==digest(g),'ILM geometry lineage')
    seed,=[p for p in report['packages'] if p['architecture']=='direct']
    motor=report['drive_improvements']['direct_large_motor_sensitivity']['motor']
    parent=_source_case(sources,'belt',seed['source_identity'][:2]+['G_tip_compact'])
    model=load_model(ROOT/'config/nominal.toml')
    with (ROOT/'config/nominal.toml').open('rb') as f: cfg=tomllib.load(f)
    motion=canonical_boxes(parent); prepared=tracks()
    results=[]
    for radius in (65.,70.):
        parts,contacts=bridge_parts(g,radius); added=mass_rows(parts)
        cid=old['study_id']+'|bridge-stock-v1:'+str(radius)
        geometry=copy.deepcopy(g); geometry['candidate_id']=old['study_id']
        snap=snapshot(geometry,cid,parts,contacts,Path(directory)/str(int(radius)))
        cases=[]
        for source in old['cases']:
            fraction=float(source['scenario_id'].rsplit('=',1)[1])
            require(fraction in (.20,.25),'invalid rotor fraction')
            ledger=copy.deepcopy(source['mass_ledger'])+added
            require(len({(r['owner'],r['name']) for r in ledger})==len(ledger),'duplicate ledger')
            alt,u,f=model_from_rows(model,ledger)
            m=summarize(alt,'relative',parent)['metrics']
            common,detail=evaluate(model,ledger,dict(upper_mass_com_I=list(u),fore_mass_com_I=list(f)),prepared,motion)
            require(math.isclose(common['moving_allocation_kg']-source['after_common']['moving_allocation_kg'],
                sum(r['mass_kg'] for r in added),abs_tol=1e-10),'stock mass mismatch')
            force=support_force_reference(alt,motion)
            T=m['stop_output_torque_triangle_Nm'][1]; F=force['max_witness']['planar_distal_force_triangle_N']
            electrical=ilm_electrical(m,ilm_partition(motor,fraction))
            sensitivity=[]
            # Explicit material hypotheses, not a material grade or measured K.
            for E,G,k in ((60e9,23e9,100.),(70e9,26e9,160.)):
                refs={p['id']:annular_reference(p['dimensions_mm'][0],p['dimensions_mm'][2],
                    p['dimensions_mm'][1],T,F,E,G,k)
                    for p in [*parts,*[p for p in g['components'] if p['id'] in ('ilm_housing_stock_proposal','ilm_shaft_sleeve_stock_proposal')]]
                    if p['shape']=='ring'}
                ideal=1/sum(1/r['ideal_torsional_stiffness_Nm_rad'] for r in refs.values())
                sensitivity.append(dict(E_Pa=E,G_Pa=G,thermal_conductivity_W_m_K=k,
                    annuli=refs,ideal_series_annuli_stiffness_Nm_rad=ideal,
                    ideal_series_twist_rad=T/ideal,actual_assembled_stiffness_Nm_rad=None,
                    actual_TCP_error_m=None,actual_contact_thermal_resistance_K_W=None,
                    actual_temperature_C=None))
            cases.append(dict(scenario_id=cid+'|rotor_fraction='+str(fraction),
                source_scenario_id=source['scenario_id'],source_case_digest=digest(source),
                before_common=source['after_common'],after_common=common,common_comparison_detail=detail,
                mass_ledger=ledger,modeled_link_mass_com_inertia=[u,f],modeled_metrics=m,
                scalar_reference=reference(m,motor),electrical_sensitivity=electrical,
                distal_support_force_reference=force,retention=retention(u,f,m,cfg),
                structural_sensitivity=sensitivity,actual_feasibility='unknown'))
        results.append(dict(candidate_id=cid,parent_candidate_id=old['study_id'],
            parent_study_digest=digest(old),source_mount_geometry_digest=digest(g),
            stock_mass_ledger=added,stock_mass_scope='Gross separate stock, no union/holes/fasteners; overlaps not excused',
            former_radial_gap_mm=variant['mount_study']['sleeve_to_existing_output_radial_gap_mm'],
            nominal_output_bridge_radial_span_mm=[18.,37.],
            cases=cases,RFQs=rfqs(parts),proposed_contacts=contacts,
            assembly_order=['Inspect housing/sleeve datum','Fit reaction flange and pads','Fit output bridge to sleeve and rotor extension','Verify motor clearance, actual fasteners and runout','Review independent holding and containment'],
            reaction_path=['direct_motor_kit','ilm_housing_stock_proposal','ilm_reaction_flange','ilm_reaction_pad_-1','ilm_reaction_pad_1','link_upper_bridge'],
            output_path=['ilm_shaft_sleeve_stock_proposal','ilm_output_bridge','elbow_rotor_extension','link_fore_bridge'],
            actual_complete_BOM=None,actual_complete_cost_JPY=None,actual_feasibility='unknown',
            physical_gates='OPEN',hardware_motion_authorized=False,procurement_authorized=False,
            **snap))
    return dict(layouts=results,release_authority=False)
