"""Conditional tangential traction demand on ideal rotor contact network.

A cut inequality is necessary only. Uniform circumferential traction,
joint stiffness, pressure, shear strength and load sharing are not assumed
to exist. No operating torque, capacity or safety factor is established.
"""
import argparse
from itertools import combinations
import json
import math
from pathlib import Path
from elbow_web_relocation import ROOT,report as web_report,manifest as web_manifest
from evidence_contract import digest

VERSION='alba-rotor-interface-demand-v2'
# Arbitrary illustrative torques, not the operating envelope or proof loads.
TORQUES_NM=(10.,30.,40.,60.)

def contact_properties(a,b):
    lo=max(a['ri'],b['ri']);hi=min(a['ro'],b['ro'])
    length=min(a['z1'],b['z1'])-max(a['z0'],b['z0'])
    if hi>lo and length==0:
        area=math.pi*(hi**2-lo**2)
        moment=2*math.pi/3*(hi**3-lo**3)
        kind='AXIAL_FACE_CONTACT'
    elif hi==lo and length>0:
        area=2*math.pi*hi*length
        moment=area*hi
        kind='RADIAL_SURFACE_CONTACT'
    else:raise ValueError('not a positive-area contact')
    if not area>0 or not moment>0:raise ValueError('degenerate contact')
    return dict(pair=[a['name'],b['name']],contact_kind=kind,area_mm2=area,
                radial_first_moment_mm3=moment,effective_radius_mm=moment/area,
                full_torque_uniform_traction_MPa=[dict(torque_Nm=t,traction_MPa=t*1000/moment) for t in TORQUES_NM])

def cut_minimum(nodes,edges,source,sink):
    """Exhaust all source-side vertex sets; graph edges are undirected."""
    nodes=list(nodes)
    if any(not isinstance(n,str) or not n for n in nodes) or len(nodes)!=len(set(nodes)):
        raise ValueError('invalid nodes')
    nodes=set(nodes)
    if source==sink or not {source,sink}<=nodes:raise ValueError('invalid endpoints')
    seen=set()
    for e in edges:
        p=e['pair'];k=e['radial_first_moment_mm3']
        if not isinstance(p,(list,tuple)) or len(p)!=2 or any(not isinstance(n,str) or n not in nodes for n in p) or p[0]==p[1] or type(k) not in (int,float) or not math.isfinite(k) or k<=0:
            raise ValueError('invalid edge')
        key=frozenset(p)
        if key in seen:raise ValueError('duplicate undirected edge')
        seen.add(key)
    internal=sorted(nodes-{source,sink});cuts=[]
    for n in range(len(internal)+1):
        for subset in combinations(internal,n):
            side={source,*subset}
            crossing=[e for e in edges if len(set(e['pair'])&side)==1]
            total=sum(e['radial_first_moment_mm3'] for e in crossing)
            cuts.append(dict(source_side=sorted(side),crossing_pairs=[e['pair'] for e in crossing],moment_sum_mm3=total))
    value=min(c['moment_sum_mm3'] for c in cuts)
    return dict(cut_count=len(cuts),minimum_moment_sum_mm3=value,
                limiting_cuts=[c for c in cuts if math.isclose(c['moment_sum_mm3'],value,rel_tol=1e-12,abs_tol=1e-9)],
                necessary_peak_traction_lower_bound_MPa=[dict(torque_Nm=t,traction_MPa=t*1000/value if value>0 else None) for t in TORQUES_NM])

def evaluate(c):
    stations={a['name']:a for a in c['stations']}
    sink='adapter_body' if c['adapter_mode']=='local_counterbore' else 'adapter'
    nodes={'rim','hub','web','flange_negative','flange_positive',sink}
    if sink=='adapter_body':nodes.add('adapter_relief')
    edges=[contact_properties(stations[a],stations[b]) for a,b in c['structural_edges']]
    # Every rotor edge is included; no bearing, belt or stationary solid.
    cut=cut_minimum(nodes,edges,'rim',sink)
    return dict(parent_case_id=c['case_id'],bearing=c['bearing'],adapter_mode=c['adapter_mode'],
                web_mode=c['design_key']['mode'],side_gap_mm=c['design_key']['side_gap_mm'],
                parent_local_pass=c['passes_local_sensitivity'],
                nodes=sorted(nodes),source='rim',sink=sink,edges=edges,**cut,
                status='DISCONNECTED_IDEAL_PATH' if cut['minimum_moment_sum_mm3']==0 else 'IDEAL_TRACTION_DEMAND_ONLY_OPEN',
                physical_gates='OPEN')

def report(evidence_dir):
    parent=web_report(evidence_dir)
    return dict(study_version=VERSION,status='CONDITIONAL_TORQUE_INTERFACE_DEMAND_ONLY_OPEN',
                parent_manifest=web_manifest(parent),illustrative_torques_Nm=list(TORQUES_NM),
                cases=[evaluate(c) for c in parent['cases']],
                limitations=['Only pure torque about elbow axis; rim source, terminal adapter sink; bridge joint excluded.',
                    'If every interface traction magnitude is bounded by tau, torque across any cut is at most tau times sum of radial first moments. This yields a necessary peak traction lower bound, not achievable capacity.',
                    'Full-torque per-edge values assume uniform tangential traction; not predictions of actual load sharing.',
                    'Contact areas are ideal full-circumference surfaces. No actual bond, weld, fit, preload, bolts, bending, fatigue, stiffness, material allowable or proof load.',
                    'Illustrative torque scenarios are not operating limits or complete transmitted-load envelope. No physical gate closed.'])

def manifest(r):
    return dict(study_version=VERSION,parent_report_sha256=r['parent_manifest']['canonical_report_sha256'],canonical_report_sha256=digest(r))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence-dir',type=Path,default=ROOT/'results')
    p.add_argument('--report',type=Path,required=True)
    p.add_argument('--manifest',type=Path,required=True)
    a=p.parse_args();r=report(a.evidence_dir)
    a.report.write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
    a.manifest.write_text(json.dumps(manifest(r),indent=2,allow_nan=False)+'\n')
