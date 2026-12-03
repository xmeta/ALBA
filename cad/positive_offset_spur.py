"""Positive-z spur wheel connection through a face-joined fore bridge.

Dimensioned extension and shaft stock hypotheses. No actual bolted joint,
bearing selection, mount, torque capacity, or physical clearance certificate.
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
from integrated_elbow import model_from_rows,ring_allocation
from integrated_pareto import candidate,profile_result
from harmonized_mechanical_front import tracks,canonical_boxes
from four_architecture_front import evaluate
from spur_elbow_reference import normal,stop
from spur_supported_packaging import inventory,package,screen,annular,pair,pair_box,support_reference
from webbed_spur_reference import mesh_reference
from motor_catalogue_reference import observations

Z=48.
SIDE=1
GAPS=(22.,30.)
RHO_AL=2810.
RHO_STEEL=7850.
G_AL=26e9

def swept_box(name,b):
    x0,x1,y0,y1,z0,z1=b
    # Union of a closed rectangle over unrestricted rotation about elbow.
    near=math.hypot(max(x0,0.,-x1),max(y0,0.,-y1))
    far=max(math.hypot(x,y) for x,y in itertools.product((x0,x1),(y0,y1)))
    return annular(name,(0.,0.),near,far,(z0,z1),'fore')

def refined_inventory(parent):
    inv=inventory(parent)
    boxes={r['name']:r['box_mm'] for r in parent['mass_ledger'] if r['owner']=='fore' and 'box_mm' in r}
    z=parent['fore_z_mm']
    for sign in (-1,1):
        y=sign*15.
        boxes['fore_tube_'+str(sign)]=[48.,188.,y-9,y+9,z-9,z+9]
    boxes['fore_web_region']=[48.,188.,-15.,15.,z-9,z+9]
    if set(boxes)!={x['name'] for x in inv['swept_fore_envelopes']}:raise ValueError('fore inventory')
    inv['swept_fore_envelopes']=[swept_box(x['name'],boxes[x['name']]) for x in inv['swept_fore_envelopes']]
    return inv

def extension(parent,g,p):
    bridge=parent['geometry']['fore_bridge']['box_mm']
    terminal=parent['geometry']['terminal_new']
    ri,ro=terminal['ri'],terminal['ro']
    if not (0<ri<ro==g['wheel']['bore_radius_mm'] and terminal['z1']==bridge[4] and bridge[0]<=-ro and bridge[1]>=ro and bridge[2]<=-ro and bridge[3]>=ro):
        raise ValueError('face connection geometry')
    start=bridge[5];end=p['pieces'][0]['z_mm'][1]
    if not start<p['pieces'][0]['z_mm'][0]<end:raise ValueError('extension scope')
    L=end-start;area=math.pi*(ro**2-ri**2);polar=math.pi*(ro**4-ri**4)/2
    mass=area*L*RHO_AL*1e-9
    return dict(envelope=annular('positive_fore_extension',(0.,0.),ri,ro,(start,end),'fore'),
        length_mm=L,face_area_mm2=area,polar_section_mm4=polar,mass_kg=mass,
        polar_inertia_kgm2=mass*(ro**2+ri**2)/2e6,
        ideal_extension_torsional_stiffness_Nm_rad=G_AL*polar*1e-12/(L/1000),
        upstream_terminal_face_z_mm=terminal['z1'],bridge_far_face_z_mm=start,
        wheel_axial_engagement_mm=p['pieces'][0]['z_mm'][1]-p['pieces'][0]['z_mm'][0],
        actual_face_fastening=None,actual_joint_stiffness=None,actual_capacity=None)

def shaft_stock(g,p):
    s=p['pieces'][-1];L=s['z_mm'][1]-s['z_mm'][0];r=s['ro_mm']
    if r!=6. or L<=0:raise ValueError('shaft stock')
    M=math.pi*r*r*L*RHO_STEEL*1e-9
    return dict(length_mm=L,radius_mm=r,mass_kg=M,polar_inertia_kgm2=M*r*r/2e6,
        x_m=g['motor_axis_upper_x_m'],actual_shaft_mass=None,actual_rotor_coupling=None)

def local_screen(inv,p,e):
    # Existing six pieces against old inventory with exact radial swept
    # rectangle ranges. Old hub overlap is zero by construction. Check new
    # extension against every retained envelope and every new piece too.
    old=screen(inv,p)
    a=e['envelope'];checks=[]
    for b in inv['annuli']+inv['swept_fore_envelopes']+p['pieces']:
        checks.append(dict(pair=[a['name'],b['name']],gap_mm=pair(a,b)))
    for b in inv['fixed_boxes']:
        checks.append(dict(pair=[a['name'],b['name']],gap_mm=pair_box(a,b['box_mm'])))
    negative=[x for x in checks if x['gap_mm']<-1e-9]
    contacts=[x for x in checks if abs(x['gap_mm'])<=1e-9]
    return dict(base_screen=old,extension_checks=checks,extension_negative_pairs=negative,extension_contacts=contacts,
        nonnegative_represented_envelopes=old['no_negative_represented_envelope_pairs'] and not negative,
        nominal_face_path=['rotor_extension','fore_bridge','positive_fore_extension','wheel_tip_stock'],
        nominal_wheel_axial_engagement_mm=e['wheel_axial_engagement_mm'],
        actual_full_clearance=None,actual_connected_torque_path=None)

def report(m,integrated,web,pack,parent,src):
    ih=digest(integrated);wh=digest(web);ph=digest(pack);bh=digest(parent);oh=digest(src)
    if pack['study_version']!='alba-spur-supported-packaging-v1' or pack['integrated_sha256']!=ih or pack['web_sha256']!=wh or web['parent_sha256']!=bh or web['observation_sha256']!=oh:
        raise ValueError('lineage')
    gs=unique_map([x for x in integrated['cases'] if x['architecture']=='cross' and x['design_id']!='control'],lambda x:(x['case_id'],x['design_id']),12)
    pp=unique_map([x for x in parent['cases'] if x['scenario']=='G_tip_compact'],lambda x:(x['case_id'],x['design_id']),12)
    if set(gs)!=set(pp):raise ValueError('parent population')
    base=unique_map(web['cases'],lambda x:tuple(x['source_identity']),432)
    pk=unique_map(pack['cases'],lambda x:tuple(x['source_identity']),144)
    if {k[:-1] for k in base}!=set(pk) or {k[:2] for k in base}!=set(gs):raise ValueError('candidate population')
    obs=observations(src);prepared=tracks()
    motions={k:canonical_boxes(p) for k,p in pp.items()}
    inv={k:refined_inventory(p) for k,p in gs.items()}
    layouts={};out=[];ranking=[]
    for k,c in sorted(base.items()):
        g=c['geometry'];o=obs[k[2]];N=g['ratio'];struct=gs[k[:2]]
        _compare(g,pk[k[:-1]]['geometry'],'each web geometry vs support parent')
        for gap in GAPS:
            lk=(*k[:-1],gap)
            if lk not in layouts:
                p=package(g,Z,SIDE,gap)
                old=next(x for x in pk[k[:-1]]['layouts'] if (x['placement']['gear_center_z_mm'],x['placement']['motor_side'],x['placement']['motor_gap_mm'])==(Z,SIDE,gap))
                _compare(p,old['placement'],'placement')
                if not old['screen']['no_negative_represented_envelope_pairs'] or old['screen']['rotor_extension_axial_overlap_mm']!=0:raise ValueError('positive-z parent reference')
                e=extension(struct,g,p);s=shaft_stock(g,p)
                layouts[lk]=dict(source_identity=list(lk),placement=p,extension=e,shaft_stock=s,screen=local_screen(inv[k[:2]],p,e))
            l=layouts[lk];e=l['extension'];s=l['shaft_stock']
            # Retain both existing undimensioned mount allowances. Add only
            # explicit new extension and shaft; support rings, seats and
            # hardware remain unpriced/unweighed, not zero-mass assertions.
            rows=list(c['mass_ledger'])+[
                ring_allocation('positive_fore_extension','fore',e['mass_kg'],0.,e['envelope']['ro_mm'],e['envelope']['ri_mm']),
                ring_allocation('spur_supported_shaft_stock','upper',s['mass_kg'],s['x_m'],s['radius_mm'])]
            alt,u,f=model_from_rows(m,rows)
            M=u[0]+f[0];J=g['spin_polar_inertia_kgm2']+s['polar_inertia_kgm2']
            _compare(M,c['metrics']['moving_allocation_kg']+e['mass_kg']+s['mass_kg'],'mass addition')
            cy=normal(alt,N,J,prepared);st=[stop(alt,b,N,J) for b in motions[k[:2]] if b['kind']=='stop']
            matched=[x for x in cy if x['payload_kg']==x['setting_kg']]
            peak=max(x['motor_peak_shaft_Nm'] for x in cy);rms=max(x['motor_rms_shaft_Nm'] for x in matched)
            stop_peak=max(x['motor_shaft_triangle_Nm'] for x in st);T=max(x['transmitted_output_torque_triangle_Nm'] for x in st)
            mesh=mesh_reference(g,T);support=support_reference(l['placement'],mesh['normal_force_N'],T/N)
            # Use the identical ideal common moving-body reference as #99.
            common,detail=evaluate(m,rows,dict(upper_mass_com_I=list(u),fore_mass_com_I=list(f)),prepared,motions[k[:2]],(N,J))
            _compare(common['moving_allocation_kg'],M,'common mass')
            _compare(common['max_stop_whole_moment_triangle_Nm'],max(x['shoulder_output_triangle_Nm'] for x in st),'common stop moment')
            metrics=dict(common,motor_peak_utilization=peak/o['peak_torque_Nm'],matched_motor_rms_utilization=rms/o['rated_torque_Nm'],
                motor_stop_triangle_utilization=stop_peak/o['peak_torque_Nm'],ideal_extension_torsional_stiffness_Nm_rad=e['ideal_extension_torsional_stiffness_Nm_rad'],
                ideal_shaft_deflection_mm=support['ideal_overhung_deflection_mm'],near_support_reaction_N=support['near_signed_reaction_N'])
            q=candidate('offset-spur',(*k,gap),metrics,dict(actual_qualified=None),ph)
            ranking.append(q)
            out.append(dict(id=q['id'],source_identity=q['source_identity'],parent_candidate_id=c['id'],layout_identity=list(lk),mass_ledger=rows,
                upper_mass_com_I=list(u),fore_mass_com_I=list(f),spin_polar_inertia_kgm2=J,metrics=metrics,comparison_detail=detail,
                cycle_count=len(cy),stop_count=len(st),cycle_results_sha256=digest(cy),stop_results_sha256=digest(st),
                mesh_reference=mesh,support_reference=support,scalar_reference_met=peak<=o['peak_torque_Nm'] and rms<=o['rated_torque_Nm'] and stop_peak<=o['peak_torque_Nm'],
                actual_complete_BOM=None,actual_support_mass_kg=None,actual_installed_mass_kg=None,actual_complete_cost_JPY=None,actual_qualified=False))
    objectives={k:'min' for k in ('moving_allocation_kg','max_matched_positive_net_mechanical_work_J','max_matched_net_mechanical_power_W','max_stop_moving_force_triangle_N','max_stop_whole_moment_triangle_Nm','motor_peak_utilization','matched_motor_rms_utilization','motor_stop_triangle_utilization','ideal_shaft_deflection_mm','near_support_reaction_N')}
    objectives['ideal_extension_torsional_stiffness_Nm_rad']='max'
    profile=profile_result('positive_offset_spur_reference',objectives,(),'Conditional stock, load and support tradeoffs; no physical eligibility claim.',ranking)
    return dict(study_version='alba-positive-offset-spur-v1',integrated_sha256=ih,web_sha256=wh,pack_sha256=ph,parent_sha256=bh,observation_sha256=oh,
        geometry_count=len(layouts),candidate_count=len(out),cycle_count=sum(x['cycle_count'] for x in out),stop_count=sum(x['stop_count'] for x in out),
        local_nonnegative_with_nominal_engagement_count=sum(x['screen']['nonnegative_represented_envelopes'] for x in layouts.values()),
        layouts=[layouts[k] for k in sorted(layouts)],cases=out,profiles=[profile],
        actual_qualified_ids=[],hardware_motion_authorized=False,physical_gates='OPEN',mass_reference_is_exclusion=False,
        limitations=['Positive-z wheel only; negative-z and other architectures retained upstream. Bridge is not moved: existing rotor terminal meets its near face; proposed aluminum annular extension meets its far face. Nominal contact is not a verified torque path, fastening, retention or structural capacity.',
            'Swept fore rectangle radial interval is exact for unrestricted rotation of the represented box, but tubes/webs and gear bodies are still outer envelopes; pocket voids ignored, real geometry, tolerance, tooth engagement, fasteners, motor coupling, mounts and shaft seats omitted. No actual full clearance.',
            'Add explicit extension and solid shaft stock to planar mass/inertia; shaft spin correction includes its inertia once. Retain prior mount allowances, actual support mass and cost unknown. No claimed complete installed mass or efficiency, out-of-plane load path, fatigue or actual stopping qualification. All candidates retained.'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence-dir',type=Path,default=ROOT/'results');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    load=lambda n:read_json(a.evidence_dir/n)
    r=report(load_model(ROOT/'config/nominal.toml'),load('cad_integrated_link_allocations.json'),load('cad_webbed_spur_reference.json'),load('cad_spur_supported_packaging.json'),load('cad_evidence_mass_tip.json'),read_json(ROOT/'bom/motor_catalogue_observations.json'))
    a.report.write_text(json.dumps(r,separators=(',',':'),allow_nan=False)+'\n')
