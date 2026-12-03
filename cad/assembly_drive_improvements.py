"""Source-linked drive alternatives; no actual qualification or installed front.

Cable alternatives change the modeled drum and translating cable inventory,
then recompute the rigid load triangles using the original 194 conditions.
New radius cases are explicitly separate from the 792 existing candidates.
"""
import itertools
import math
from dataclasses import replace
from pathlib import Path
from assembly_geometry import _source_case, build, write_cad, validate_mesh
from integrated_elbow import model_from_rows, ring_allocation
from tendon_drive_concept import boxes, load_reference
from envelope import ROOT, load_model
from motor_catalogue_reference import observations, reference
from direct_drive_reference import summarize, INTERFACE
from evidence_contract import digest
from spur_supported_packaging import package as support_package, support_reference
from positive_offset_spur import refined_inventory, extension, shaft_stock, local_screen
from spur_support_evidence import observations as support_observations, cartridge, local_check, radial_reference, face_reference
from supported_spur_allocation import support_rows
from harmonized_mechanical_front import tracks, canonical_boxes
from spur_elbow_reference import normal, stop
from webbed_spur_reference import mesh_reference
from four_architecture_front import evaluate
from robust_pareto import rank, ISSUE_GROUPS
from assembly_refinement import ilm_partition, ilm_electrical

TARGET=5000.
RADII=(35.01408748021698,50.,62.5,75.,90.)
FACTORS=(.75,1.,1.25)
SERIES=(10000.,20000.)

def validate_cable_observations(cables):
    """Validate the frozen catalogue transcription, not supplier authenticity."""
    expected={'SE000031':(2,2768,.017),'SE000033':(3,4690,.0342),
              'SE000034':(4,8340,.0609),'SE000035':(5,13000,.0952),
              'SE000036':(6,18800,.138)}
    if cables['schema']!='alba-cable-catalogue-leads-v1' or any(
        cables[k] is not None for k in ('actual_EA','actual_bending_fatigue',
                                      'actual_termination_capacity','actual_landed_cost_JPY')):
        raise ValueError('cable evidence')
    rows=cables['observations']
    observed={r['sku']:(r['diameter_mm'],r['minimum_breaking_force_N'],r['mass_kg_per_m']) for r in rows}
    if len(rows)!=len(expected) or observed!=expected:
        raise ValueError('cable catalogue transcription')
    if cables['construction']!='AISI 316, 6x19 WSC, uncoated':
        raise ValueError('cable construction')
    g=cables['separate_reference']
    if g['nominal_area_modulus_Pa']!=47500000000 or g['recommended_pulley_diameter_ratio']!=25:
        raise ValueError('separate 7x19 reference')


def cable_case(seed, source, parent, stock, radius, model, guide):
    d=stock['diameter_mm']; r=radius/1000
    g=source['geometry']; h=g['drum_annuli'][1]['ri']
    floor=radius-d/2; inner=floor-g['shell_wall_mm']
    if inner<=h: raise ValueError('drum web')
    annuli=[]
    for a in g['drum_annuli']:
        a=dict(a)
        if a['name']=='cable_drum_shell': a.update(ri=inner,ro=floor)
        elif a['name']=='cable_drum_web': a.update(ri=h,ro=inner)
        else:
            sign=-1 if '_-1_' in a['name'] else 1
            z=sign*6
            lo,hi=(z-d/2-1.5,z-d/2) if a['name'].endswith('lower') else (z+d/2,z+d/2+1.5)
            a.update(ri=floor,ro=radius+d/2+1,z0=lo,z1=hi)
        annuli.append(a)
    L=g['straight_span_m']+2*r*math.radians(g['neutral_wrap_deg'])
    M=2*L*stock['mass_kg_per_m']
    removed={a['name'] for a in g['drum_annuli']}|{'opposed_cable_pair','cable_output_anchor_allocation'}
    rows=[dict(x) for x in source['updated_mass_ledger'] if x['name'] not in removed]
    for a in annuli:
        kg=math.pi*(a['ro']**2-a['ri']**2)*(a['z1']-a['z0'])*a['density']*1e-9
        rows.append(ring_allocation(a['name'],'fore',kg,0.,a['ro'],a['ri']))
    rows.append(ring_allocation('cable_output_anchor_allocation','fore',g['output_anchor_allocation_kg'],0.,radius,radius))
    rows.append(dict(name='opposed_cable_pair',owner='upper',mass_kg=M,x_m=.12,I_com_kgm2=M*(.24**2/12+r*r),basis='translating mass proxy'))
    alt,u,f=model_from_rows(model,rows)
    ex=parent['reconciliation']['modeled_extra_inertia_kgm2']
    alt=replace(alt,drive=replace(model.drive,extra_inertia1=ex[0],extra_inertia2=ex[1]))
    loads=[load_reference(alt,b) for b in boxes(parent)]
    Q=max(x['torque_triangle_Nm'] for x in loads); F=max(x['distal_force_triangle_N'] for x in loads)
    low=25.; preload=low+Q/(2*r)
    high=preload+Q/(2*r)
    # Equal stiffness and fixed mean tension; either cable is the high side.
    # No tensioner or actual pretension stability is implied.
    # Effective modulus already uses nominal circle area. No extra fill factor.
    EA=guide['nominal_area_modulus_Pa']*math.pi*(d/1000)**2/4
    conditions=[]
    for factor,ks in itertools.product(FACTORS,SERIES):
        K=2*EA*factor*r*r/L
        total=1/(1/K+1/ks)
        conditions.append(dict(EA_factor_assumption=factor,other_series_K_Nm_rad_assumption=ks,
                               rope_only_K_Nm_rad=K,combined_K_Nm_rad=total,reference_met=total>=TARGET))
    cid=seed['candidate_id']+'|rope-study-v1:'+stock['sku']+':R'+str(radius)
    return dict(id=cid,parent_candidate_id=seed['candidate_id'],stock=stock,pitch_radius_mm=radius,
                shell_wall_mm=g['shell_wall_mm'],lane_centers_mm=[-6.,6.],
                drum_annuli=annuli,single_cable_length_m=L,total_cable_length_m=2*L,
                modeled_moving_mass_kg=u[0]+f[0],modeled_link_mass_com_inertia=[u,f],
                modeled_cable_mass_kg=M,mass_ledger=rows,load_conditions=len(loads),
                max_modeled_torque_Nm=Q,distal_force_triangle_N=F,
                assumed_min_span_tension_N=low,high_span_tension_N=high,
                fixed_mean_pretension_reference_N=preload,
                tension_range_each_span_N=[low,high],
                actual_pretension_stability=None,
                pretension_scope='Fixed mean tension, equal effective stiffness, signed torque reverses high/low side. No actual tensioner, friction or wrap guarantee.',
                modeled_drum_radial_tension_sum_N=low+high,
                modeled_force_plus_tension_triangle_N=F+low+high,
                breaking_force_to_high_tension_ratio=stock['minimum_breaking_force_N']/high,
                diameter_ratio=2*radius/d,diameter_guidance_met=2*radius/d>=guide['recommended_pulley_diameter_ratio'],
                # Original axial guide layout is retained; no proof of winding and contact.
                modeled_lane_geometry_screen=all(a['z0']>=-10 and a['z1']<=18.5 for a in annuli)
                  and d+3<=12 and 2*radius<240,
                stiffness_scenarios=conditions,all_scenario_stiffness_reference_met=all(x['reference_met'] for x in conditions),
                full_cost_JPY=None,actual_EA=None,actual_fit=None,actual_feasibility='unknown',
                lots={str(n):dict(robot_count=n,cables=2*n,minimum_modeled_length_m=2*n*L,
                                   drums=2*n,terminations=4*n,quoted_price_JPY=None) for n in (1,10,100)},
                required_evidence=['exact SKU EA/pretension and constructional stretch','dynamic groove diameter and fatigue','termination proof and strength','drum web/hub and support load verification','recompute complete drive and collision after actual parts','formal length/lot quote'])


def cable_preview(seed, variant, directory):
    import copy
    g=copy.deepcopy(seed['geometry']); g['candidate_id']=variant['id']
    g['source_identity']=[*seed['source_identity'],variant['id']]
    g['modeled_link_mass_com_inertia']=variant['modeled_link_mass_com_inertia']
    g['source_geometry_matches']['drive']=False
    g['limitations'].append('New analytical drum/straight rope stock; wraps, terminations, guards and clearance unresolved.')
    by={a['name']:a for a in variant['drum_annuli']}
    r=variant['pitch_radius_mm']; d=variant['stock']['diameter_mm']; wall=variant['shell_wall_mm']
    for c in g['components']:
        name=c['id']
        if name.startswith('cable_cable_'):
            a=by[name[len('cable_'):]]
            c['center_mm'][2]=(a['z0']+a['z1'])/2
            c['dimensions_mm']=[a['ro'],a['z1']-a['z0'],a['ri']]
        elif name=='cable_drum_shoulder':
            c['dimensions_mm']=[r-d/2,28.5,r-d/2-wall]
        elif name.startswith('cable_span_'):
            c['center_mm'][1]=float(name.split('_')[-1])*r
            c['dimensions_mm']=[d/2,240.,0.]
        else: continue
        c['reference_center_mm']=list(c['center_mm'])
        c['source']='alba rope study: '+variant['id']
        c['geometry_status']='PROVISIONAL_ENVELOPE'
    paths=write_cad(g,Path(directory))
    import hashlib
    return dict(geometry=g,mesh_validation=validate_mesh(paths['obj'].read_text(encoding='utf-8')),
                cad_files={k:dict(path=v.name,sha256=hashlib.sha256(v.read_bytes()).hexdigest()) for k,v in paths.items()})


def catalogue_alternatives(seed,sources,motors):
    obs=observations(motors); key=seed['source_identity'][:2]
    if seed['architecture']=='spur':
        out=[]
        for c in sources['spur']['cases']:
            if c['source_identity'][:2]!=key: continue
            o=obs[c['source_identity'][2]]; m=c['metrics']
            u=[m[x] for x in ('motor_peak_utilization','matched_motor_rms_utilization','motor_stop_triangle_utilization')]
            out.append(dict(id=c['id'],source_identity=c['source_identity'],source_case_digest=digest(c),
                            motor=o,modeled_moving_mass_kg=m['moving_allocation_kg'],modeled_link_mass_com_inertia=[c['upper_mass_com_I'],c['fore_mass_com_I']],
                            scalar_utilization=u,scalar_reference_met=max(u)<=1,
                            mesh_reference=c['mesh_reference'],geometry=c['geometry'],mass_ledger=c['mass_ledger'],
                            actual_support_capacity=None,actual_thermal_capacity=None,actual_feasibility='unknown'))
        return out
    if seed['architecture']=='direct':
        # Existing RO recalculations have actual split mass. Others are only
        # fixed-demand comparisons, never substituted into the original seed.
        return [dict(id=c['id'],source_identity=c['source_identity'],source_case_digest=digest(c),
                     motor=obs[c['motor_id']],modeled_moving_mass_kg=c['moving_allocation_kg'],
                     modeled_link_mass_com_inertia=[c['upper_mass_com_I'],c['fore_mass_com_I']],
                     scalar_reference=c['reference'],actual_feasibility='unknown')
                for c in sources['catalogue']['cases'] if c['source_identity'][:2]==key]
    raise ValueError('architecture')


def direct_large_motor(seed,sources,motor):
    source=_source_case(sources,'direct',seed['source_identity'])
    parent=_source_case(sources,'belt',seed['source_identity'][:2]+['G_tip_compact'])
    rows=[r for r in source['mass_ledger'] if r['name'] not in ('direct_rotor_allocation','direct_stator_allocation','direct_upper_interface_allocation','direct_fore_interface_allocation')]
    R=motor['outer_diameter_mm']/2; h=motor['bore_diameter_mm']/2
    model=load_model(ROOT/'config/nominal.toml')
    results=[]
    prepared=tracks(); motion=canonical_boxes(parent)
    # Unknown rotor/stator mass split: sample plausible fractions consistent
    # with J/m between the nominal bore and outer radii, not measured masses.
    for fraction in (.15,.20,.25):
        rotor=motor['kit_mass_kg']*fraction
        stator=motor['kit_mass_kg']-rotor
        if not rotor*(h/1000)**2 <= motor['rotor_inertia_kgm2'] <= rotor*(R/1000)**2:
            raise ValueError('inconsistent assumed rotor geometry/inertia')
        new=[dict(name='ilm_rotor_hypothesis',owner='fore',mass_kg=rotor,x_m=0.,I_com_kgm2=motor['rotor_inertia_kgm2']),
             ring_allocation('ilm_stator_hypothesis','upper',stator,.24,R,h),
             ring_allocation('ilm_upper_interface','upper',INTERFACE/2,.24,R,h),
             ring_allocation('ilm_fore_interface','fore',INTERFACE/2,0.,R,h)]
        ledger=rows+new
        alt,u,f=model_from_rows(model,ledger)
        z=summarize(alt,'relative',parent); m=z['metrics']
        ref=reference(m,motor)
        common,detail=evaluate(model,ledger,dict(upper_mass_com_I=list(u),fore_mass_com_I=list(f)),prepared,motion)
        # Datasheet ILM115x50 star-serial p1: 0.640 Nm/A phase amplitude,
        # terminal resistance .254 ohm at 20 C. Balanced sinusoidal star:
        # Pcu=3/4 R_terminal I_peak^2. Linear torque relation is an
        # illustrative small-signal extrapolation, not a high-current rating.
        Irms=m['matched_output_rms_Nm'][1]/.640
        P=.75*.254*Irms**2
        partition=ilm_partition(motor,fraction)
        results.append(dict(id=seed['candidate_id']+'|ilm115x50:rotor_fraction='+str(fraction),
                            rotor_fraction_assumption=fraction,modeled_moving_mass_kg=u[0]+f[0],
                            modeled_link_mass_com_inertia=[u,f],modeled_metrics=m,
                            mass_ledger=ledger,common_modeled_metrics=common,common_comparison_detail=detail,
                            scalar_reference=ref,linear_current_amplitude_reference_A=m['peak_output_torque_Nm'][1]/.640,
                            matched_cycle_current_amplitude_rms_reference_A=Irms,
                            copper_loss_20C_reference_W=P,
                            thermal_resistance_limit_K_W_for_assumed_40K_rise_copper_only=40/P,
                            rotor_partition_check=partition,electrical_sensitivity=ilm_electrical(m,partition),
                            actual_winding_temperature_C=None,actual_feasibility='unknown'))
    return dict(motor=motor,reference_url=motor['url'],datasheet_page=1,
                terminal_resistance_ohm_20C=.254,torque_constant_Nm_A_20C=.640,
                rated_current_phase_amplitude_A=15.1,rated_copper_loss_W=43.35,
                rated_voltage_V=48,terminal_inductance_H=.00157,
                pole_pairs=15,torque_speed_curve_page=3,curve_temperature_C=22,
                torque_speed_curve_scope='Manufacturer graph shows peak plateau through about 240 rpm at 22 C, not an installed or temperature-independent rating. Peak rating at 20 percent linearity deviation.',
                cases=results,actual_thermal_path=None,actual_current_limit=None,
                limitations=['Rotor fractions and stator inertia are hypotheses, not a manufacturer mass decomposition.',
                             'Copper-only linear current sensitivity at 20 C excludes iron, inverter and nonlinear losses. 40 K is a scenario, not an allowable winding temperature.'],
                required_evidence=['rotor/stator mass and fit drawing','current-dependent torque and speed curve','thermal contact/cooling and winding temperature limits','controller and bus capability','recompute full dynamics and retention'])


def supported_spur(sp,sources,support_catalogue):
    """Reuse the existing positive-offset and support allocation model for
    only the selected parent; not a new population or installed guarantee."""
    c=_source_case(sources,'spur',sp['source_identity'])
    parent=_source_case(sources,'integrated',sp['source_identity'][:2])
    belt=_source_case(sources,'belt',sp['source_identity'][:2]+['G_tip_compact'])
    g=c['geometry']; N=g['ratio']; motor=sp['motor']
    o,retail=support_observations(support_catalogue)
    inv=refined_inventory(parent); model=load_model(ROOT/'config/nominal.toml')
    motion=canonical_boxes(belt); prepared=tracks()
    results=[]
    for gap,OD in itertools.product((22.,30.),(32.,36.)):
        p=support_package(g,48.,1,gap); e=extension(parent,g,p); s=shaft_stock(g,p)
        l=dict(placement=p,extension=e,screen=local_screen(inv,p,e))
        cart=cartridge(p,o,OD); screen=local_check(inv,l,cart)
        base=list(c['mass_ledger'])+[
            ring_allocation('positive_fore_extension','fore',e['mass_kg'],0.,e['envelope']['ro_mm'],e['envelope']['ri_mm']),
            ring_allocation('spur_supported_shaft_stock','upper',s['mass_kg'],s['x_m'],s['radius_mm'])]
        cases=[]
        for frac in (.25,.75):
            extra,spin=support_rows(cart,l,frac,o)
            rows=base+extra
            alt,u,f=model_from_rows(model,rows)
            J=g['spin_polar_inertia_kgm2']+s['polar_inertia_kgm2']+spin
            cy=normal(alt,N,J,prepared); st=[stop(alt,b,N,J) for b in motion if b['kind']=='stop']
            T=max(x['transmitted_output_torque_triangle_Nm'] for x in st)
            mesh=mesh_reference(g,T); v=support_reference(p,mesh['normal_force_N'],T/N)
            speed=max(x['motor_relative_speed_triangle_rad_s'] for x in st)*30/math.pi
            util=[max(x['motor_peak_shaft_Nm'] for x in cy)/motor['peak_torque_Nm'],
                  max(x['motor_rms_shaft_Nm'] for x in cy if x['payload_kg']==x['setting_kg'])/motor['rated_torque_Nm'],
                  max(x['motor_shaft_triangle_Nm'] for x in st)/motor['peak_torque_Nm']]
            common,detail=evaluate(model,rows,dict(upper_mass_com_I=list(u),fore_mass_com_I=list(f)),prepared,motion,(N,J))
            cases.append(dict(assumed_bearing_spin_fraction=frac,modeled_metrics=common,
                              modeled_link_mass_com_inertia=[u,f],comparison_detail=detail,scalar_utilization=util,
                              scalar_reference_met=max(util)<=1,mesh_reference=mesh,support_reference=v,
                              bearing_references=dict(near=radial_reference(v['near_signed_reaction_N'],o,speed),
                                                      far=radial_reference(abs(v['far_signed_reaction_N']),o,speed)),
                              face_reference=face_reference(e,T),mass_ledger=rows))
        results.append(dict(source_identity=[*sp['source_identity'],gap,OD],placement=p,extension=e,shaft=s,
                            cartridge=cart,local_screen=screen,scenarios=cases,
                            physical_feasibility='unknown'))
    return dict(parent_candidate_id=sp['id'],layouts=results,source_catalogue_sha256=digest(support_catalogue),
                bearing_catalogue=o,unavailable_listing=retail,
                bearing_lot_references={str(n):dict(required=2*n,minimum_purchase=max(3,2*n),
                    unavailable_listing_arithmetic_JPY=max(3,2*n)*retail['unit_price_JPY_tax_included'],
                    actual_quote_JPY=None) for n in (1,10,100)},
                actual_installed_capacity=None,actual_complete_cost_JPY=None)


def assess_drives(packages,sources,motors,cables,directory,support_catalogue,prices):
    validate_cable_observations(cables)
    by={p['architecture']:p for p in packages}
    if set(by)!={'belt','cable','direct','spur'}: raise ValueError('seed coverage')
    seed=by['cable']; k=seed['source_identity']
    s=_source_case(sources,'cable',k)
    parent=_source_case(sources,'belt',k[:2]+['G_tip_compact'])
    model=load_model(ROOT/'config/nominal.toml')
    variants=[cable_case(seed,s,parent,o,R,model,cables['separate_reference'])
              for o,R in itertools.product(cables['observations'],RADII)]
    prepared=tracks(); motion=canonical_boxes(parent)
    for v in variants:
        u,f=v['modeled_link_mass_com_inertia']
        v['common_modeled_metrics'],v['common_comparison_detail']=evaluate(
            model,v['mass_ledger'],dict(upper_mass_com_I=list(u),fore_mass_com_I=list(f)),
            prepared,motion)
    eligible=[v for v in variants if v['diameter_guidance_met'] and v['modeled_lane_geometry_screen'] and v['all_scenario_stiffness_reference_met']]
    chosen=min(eligible,key=lambda v:(v['modeled_moving_mass_kg'],v['id'])) if eligible else None
    preview=None if chosen is None else cable_preview(seed,chosen,Path(directory)/'cable_study')
    spur=catalogue_alternatives(by['spur'],sources,motors)
    sp=min((v for v in spur if v['scalar_reference_met']),key=lambda v:(v['modeled_moving_mass_kg'],v['id']),default=None)
    direct=catalogue_alternatives(by['direct'],sources,motors)
    # New kit fixed-demand screen is not a re-sized motor analysis.
    dm=by['direct']['engineering_references']['drive_reference']['modeled_output_metrics']
    fixed=[dict(motor=o,reference=reference(dm,o),actual_feasibility='unknown') for o in observations(motors).values()]
    large=direct_large_motor(by['direct'],sources,observations(motors)['ilm115x50'])
    spur_preview=None
    if sp is not None:
        import hashlib
        c=dict(id=sp['id'],architecture='spur',kind='webbed-spur',source_identity=sp['source_identity'],
               modeled_link_mass_com_inertia=sp['modeled_link_mass_com_inertia'])
        g=build(c,sources)
        paths=write_cad(g,Path(directory)/'spur_study')
        spur_preview=dict(geometry=g,mesh_validation=validate_mesh(paths['obj'].read_text(encoding='utf-8')),
                          cad_files={k:dict(path=v.name,sha256=hashlib.sha256(v.read_bytes()).hexdigest()) for k,v in paths.items()})
    supported=None if sp is None else supported_spur(sp,sources,support_catalogue)
    # New design variants have no guaranteed installed intervals. Do not add
    # existing candidate IDs again or substitute reference numbers as bounds.
    profile=dict(id='new-cable-installed-study-v1',evidence_level='unverified-study',
                 objectives=dict(complete_cost_JPY='min',installed_mass_kg='min',assembled_K_Nm_rad='max',actual_TCP_rms_m='min'))
    rows=[dict(id=v['id'],profile=profile['id'],evidence_level=profile['evidence_level'],feasibility='unknown',
               intervals={k:None for k in profile['objectives']},physical_issue_groups={k:'OPEN' for k in ISSUE_GROUPS}) for v in variants]
    if prices['schema']!='alba-drive-price-leads-v1' or prices['ro100_lite']['actual_quote'] is not None:
        raise ValueError('price evidence')
    price=prices['ro100_lite']
    # Use the selected drive architecture's conceptual motor count only;
    # the kit listing is not a qualified installed actuator.
    motor_lots={}
    for a in ('belt','cable','direct','spur'):
        qty=2 if a in ('belt','cable','spur') else 1
        motor_lots[a]=dict(scope='RO100 Lite conceptual shoulder and, where applicable, J2; spur RO100 alternative only, not original RO80 seed',
                           observation=price,quantity_per_robot=qty,
                           lots={str(n):dict(required_kits=qty*n,fixed_listing_arithmetic_JPY=qty*n*price['price_JPY_tax_included'],actual_quote_JPY=None) for n in (1,10,100)},
                           actual_complete_cost_JPY=None)
    return dict(cable_source_sha256=digest(cables),motor_source_sha256=digest(motors),drive_price_sha256=digest(prices),
                cable_variants=variants,cable_selected_id=None if chosen is None else chosen['id'],
                cable_preview=preview,cable_installed_comparison=rank(profile,rows),
                spur_alternatives=spur,spur_selected_id=None if sp is None else sp['id'],spur_preview=spur_preview,
                direct_large_motor_sensitivity=large,spur_supported_reselection=supported,
                proposed_motor_lots=motor_lots,
                direct_existing_alternatives=direct,direct_fixed_demand_catalogue_screen=fixed,
                actual_complete_cost_JPY=None,actual_qualified_ids=[],physical_gates='OPEN',hardware_motion_authorized=False)
