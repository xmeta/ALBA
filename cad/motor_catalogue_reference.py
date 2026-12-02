"""Manufacturer motor evidence against direct-elbow output demand.

Compare fixed reference demands to published ratings, not a torque-speed
certificate. Recompute RO allocation sensitivities only where rotor/stator
masses and rotor inertia are available. No actual installation or gear design.
"""
import argparse
import itertools
import json
import math
import sys
from pathlib import Path
from envelope import ROOT,load_model
sys.path.insert(0,str(ROOT/'optimization'))
from evidence_contract import digest,_compare
from transmission_evidence_ledger import read_json
from coupled_support_lanes import unique_map
from integrated_elbow import model_from_rows
from direct_drive_reference import summarize,MASSES,SPLITS,RADII,INTERFACE
from tendon_drive_concept import REMOVED
from integrated_pareto import candidate,profile_result

IDS=('ri70','ro80-lite','ri100','ro100-lite','ro100-standard','ri115-ph','ilm85x26','ilm-e85x23','ilm115x50')
RO_IDS=('ro80-lite','ro100-lite','ro100-standard')
EFFICIENCIES=(.85,.95)
def number(v,positive=True):
    if type(v) not in (int,float) or not math.isfinite(v) or (v<=0 if positive else v<0):raise ValueError('invalid number')
    return v

def observations(src):
    if src['schema']!='alba-motor-catalogue-observations-v1' or src['observed_date']!='2026-12-02':raise ValueError('observation snapshot')
    rows=unique_map(src['observations'],lambda r:r['id'],len(IDS))
    if set(rows)!=set(IDS):raise ValueError('observation identities')
    for k,r in rows.items():
        for f in ('kit_mass_kg','outer_diameter_mm','axial_envelope_reference_mm','rated_torque_Nm','peak_torque_Nm'):
            number(r[f])
        if r['rated_voltage_V']!=48 or r['peak_torque_Nm']<r['rated_torque_Nm'] or not r['url'].startswith('https://') or not r['sku'] or r['source_kind'] not in ('manufacturer_product_page','manufacturer_datasheet'):raise ValueError('catalogue metadata')
        for f in ('bore_diameter_mm','rated_speed_rpm','no_load_speed_rpm','rotor_inertia_kgm2','rotor_mass_kg','stator_mass_kg','listed_price_USD'):
            if r[f] is not None:number(r[f])
        if r['bore_diameter_mm'] is not None and r['bore_diameter_mm']>=r['outer_diameter_mm']:raise ValueError('bore')
        if r['rated_speed_rpm'] is not None and r['no_load_speed_rpm'] is not None and r['rated_speed_rpm']>r['no_load_speed_rpm']:raise ValueError('speed definitions')
        if r['actual_installed_cost_JPY'] is not None or r['actual_installed_motor_capacity'] is not None or r['price_tax_shipping_availability_verified'] is not False:raise ValueError('unverified actual claims')
        if k in RO_IDS:
            for f in ('rotor_mass_kg','stator_mass_kg','rotor_inertia_kgm2'):number(r[f])
            if r['rotor_mass_kg']+r['stator_mass_kg']>r['kit_mass_kg']+1e-12:raise ValueError('split mass')
    return rows

def reference(metrics,obs):
    peak,rms,stop,speed,stop_speed=[number(metrics[k][1]) for k in ('peak_output_torque_Nm','matched_output_rms_Nm','stop_output_torque_triangle_Nm','peak_output_speed_rad_s','stop_output_speed_triangle_rad_s')]
    Tp=obs['peak_torque_Nm'];Tr=obs['rated_torque_Nm']
    n=speed*60/(2*math.pi);ns=stop_speed*60/(2*math.pi)
    ratios=[]
    for eta in EFFICIENCIES:
        normal=max(1.,peak/(eta*Tp),rms/(eta*Tr))
        with_stop=max(normal,stop/(eta*Tp))
        rated=None if obs['rated_speed_rpm'] is None else obs['rated_speed_rpm']/n
        unloaded=None if obs['no_load_speed_rpm'] is None else obs['no_load_speed_rpm']/ns
        ratios.append(dict(assumed_transmission_efficiency=eta,
            normal_scalar_ratio_reference=normal,including_stop_triangle_ratio_reference=with_stop,
            rated_speed_normal_ratio_reference=rated,no_load_speed_stop_ratio_reference=unloaded,
            actual_feasible_ratio_interval=None))
    return dict(normal_peak_output_Nm=peak,matched_output_rms_Nm=rms,stop_output_triangle_Nm=stop,
        normal_output_speed_rpm=n,stop_output_speed_triangle_rpm=ns,
        published_peak_to_sampled_peak_ratio=Tp/peak,published_rated_to_matched_rms_ratio=Tr/rms,
        published_peak_to_stop_triangle_ratio=Tp/stop,
        sampled_peak_within_published_scalar_peak=peak<=Tp,matched_rms_within_published_scalar_rated=rms<=Tr,
        stop_triangle_within_published_scalar_peak=stop<=Tp,ratio_sensitivities=ratios,
        actual_torque_speed_curve_verified=False,actual_thermal_capacity=None,actual_stop_capacity=None,
        actual_motor_fit=None,actual_drive_qualified=False)

def ro_rows(obs,residual_owner):
    if obs['id'] not in RO_IDS or residual_owner not in ('upper','fore'):raise ValueError('RO allocation scope')
    R=obs['outer_diameter_mm']/2000
    rotor=obs['rotor_mass_kg'];stator=obs['stator_mass_kg']
    residual=obs['kit_mass_kg']-rotor-stator
    if abs(residual)<1e-12:residual=0.
    if residual<0 or (residual==0 and residual_owner!='upper'):raise ValueError('residual allocation')
    def row(name,owner,mass,I,basis):
        return dict(name=name,owner=owner,mass_kg=mass,x_m=.24 if owner=='upper' else 0.,I_com_kgm2=I,basis=basis)
    rows=[row('catalogue_RO_rotor','fore',rotor,obs['rotor_inertia_kgm2'],'manufacturer polar inertia'),
          row('catalogue_RO_stator','upper',stator,stator*R*R/2,'uniform disk inertia hypothesis; not actual stator CAD'),
          row('catalogue_RO_upper_interface','upper',INTERFACE/2,INTERFACE/2*R*R/2,'undimensioned mounting allowance'),
          row('catalogue_RO_fore_interface','fore',INTERFACE/2,INTERFACE/2*R*R/2,'undimensioned mounting allowance')]
    if residual:rows.append(row('catalogue_RO_unallocated_residual',residual_owner,residual,residual*R*R/2,'unknown kit mass ownership endpoint hypothesis'))
    _compare(sum(r['mass_kg'] for r in rows),obs['kit_mass_kg']+INTERFACE,'kit mass')
    return rows

def report(m,parent,direct,src):
    if parent['study_version']!='alba-evidence-mass-tip-v1' or direct['study_version']!='alba-direct-drive-reference-v1' or direct['parent_sha256']!=digest(parent):raise ValueError('lineage')
    obs=observations(src)
    focus=unique_map([x for x in parent['cases'] if x['scenario']=='G_tip_compact'],lambda x:(x['case_id'],x['design_id']),12)
    dd=unique_map([x for x in direct['cases'] if x['kind']=='relative'],lambda x:(x['case_id'],x['design_id'],x['package']['active_package_mass_kg'],x['package']['rotor_mass_fraction'],x['package']['outer_radius_mm']),144)
    if set(dd)!={(a,b,M,f,R) for (a,b),M,f,R in itertools.product(focus,MASSES,SPLITS,RADII)}:raise ValueError('package population')
    comparisons=[]
    for key,c in sorted(dd.items()):
        for mid,o in sorted(obs.items()):
            g=c['package']
            comparisons.append(dict(source_identity=list(key),source_case_id=c['id'],motor_id=mid,
                catalogue_kit_minus_proxy_active_mass_kg=o['kit_mass_kg']-g['active_package_mass_kg'],
                catalogue_od_minus_proxy_od_mm=o['outer_diameter_mm']-2*g['outer_radius_mm'],
                catalogue_axial_reference_minus_proxy_active_length_mm=o['axial_envelope_reference_mm']-g['active_length_mm'],
                # A bore smaller than the proxy hub diameter indicates a
                # mismatch in that concentric hypothesis, not actual fit.
                catalogue_bore_minus_proxy_hub_mm=None if o['bore_diameter_mm'] is None else o['bore_diameter_mm']-2*g['hub_radius_mm'],
                **reference(c['metrics'],o)))
    cases=[];rank_rows=[]
    for key,p in sorted(focus.items()):
        old=p['mass_ledger'];by=unique_map(old,lambda r:(r['owner'],r['name']),len(old))
        removed=[by[k] for k in sorted(REMOVED)]
        unchanged=[r for r in old if (r['owner'],r['name']) not in REMOVED]
        for mid in RO_IDS:
            o=obs[mid]
            for owner in (('upper','fore') if mid=='ro100-standard' else ('upper',)):
                new=ro_rows(o,owner);rows=unchanged+new
                unique_map(rows,lambda r:(r['owner'],r['name']),len(rows))
                alt,u,f=model_from_rows(m,rows);M=u[0]+f[0]
                _compare(M,p['reconciliation']['moving_link_allocation_kg']-sum(r['mass_kg'] for r in removed)+o['kit_mass_kg']+INTERFACE,'replacement balance')
                z=summarize(alt,'relative',p);q=reference(z['metrics'],o)
                c=candidate('catalogue-ro',(*key,mid,owner),dict(moving_allocation_kg=M,
                    peak_torque_utilization=q['normal_peak_output_Nm']/o['peak_torque_Nm'],
                    matched_rms_utilization=q['matched_output_rms_Nm']/o['rated_torque_Nm'],
                    stop_triangle_utilization=q['stop_output_triangle_Nm']/o['peak_torque_Nm']),dict(actual_qualified=None),digest(src))
                rank_rows.append(c)
                cases.append(dict(id=c['id'],source_identity=c['source_identity'],motor_id=mid,residual_owner_hypothesis=owner,
                    moving_allocation_kg=M,upper_mass_com_I=list(u),fore_mass_com_I=list(f),mass_ledger=rows,
                    replaced_row_ids=[list(k) for k in sorted(REMOVED)],replacement_rows=new,
                    reference=q,actual_complete_BOM=None,actual_installed_mass_kg=None,actual_complete_cost_JPY=None,
                    actual_qualified=False,**z))
    profiles=[profile_result('RO_scalar_burden_reference',{'moving_allocation_kg':'min','peak_torque_utilization':'min','matched_rms_utilization':'min','stop_triangle_utilization':'min'},(),
        'Recomputed RO link-only allocation sensitivities; no capacity or fit conclusion.',rank_rows)]
    return dict(study_version='alba-motor-catalogue-reference-v1',parent_sha256=digest(parent),direct_sha256=digest(direct),observation_sha256=digest(src),
        observations=src['observations'],observation_history=src.get('observation_history',[]),observation_date=src['observed_date'],proxy_comparison_count=len(comparisons),proxy_comparisons=comparisons,
        recomputed_case_count=len(cases),cycle_count=sum(len(x['cycles']) for x in cases),stop_count=sum(len(x['stops']) for x in cases),cases=cases,profiles=profiles,
        complete_system_front_ids=[],hardware_verified_front_ids=[],actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',mass_reference_is_exclusion=False,
        limitations=['Proxy comparisons hold old output demand fixed; catalogue mass or dimensional mismatch is not an exclusion rule, and does not substitute a motor into the design. RO cases separately recompute known split mass and catalogue rotor inertia; residual mass ownership, disk stator/attachment inertia, 20g interfaces remain hypothetical.',
            'Peak and rated scalar catalogue comparisons are not torque-speed, thermal, fault, actual stopping or motor selection certificates. A stop triangle above a listed peak does not prove actual stop infeasible. Rated speed and theoretical no-load speed are distinct; unknowns remain null. 48V rating data do not establish 40V operation.',
            'Reduction references use unchanged ideal output demands divided by scalar efficiency and catalogue torque; no actual gearbox, gear mass, losses, reflected inertia, backlash, controller or torque-speed curve. Not an allowable ratio interval.',
            'USD listed prices are not JP landed cost; no price conversion or full cost ranking. No verified motor mount, support/brake/thermal/encoder integration or shoulder drive sizing. Preserve all original candidates and physical gates OPEN.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_evidence_mass_tip.json'),load('cad_direct_drive_reference.json'),read_json(ROOT/'bom/motor_catalogue_observations.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
