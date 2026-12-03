import itertools
import math
import unittest
import numpy as np
from envelope import ROOT
from transmission_evidence_ledger import read_json
from four_architecture_front import spin_power

class FourArchitectureFrontTests(unittest.TestCase):
    def test_spin(self):
        w=np.array([[2.,-1.],[1.,3.],[-2.,-1.]])
        a=np.array([[4.,1.],[-1.,5.],[3.,-2.]])
        for N in (2,3,5):
            J=.000529;v=np.array([1+N,-N])
            M=J*(np.outer(v,v)-np.diag([1.,0.]))
            np.testing.assert_allclose(spin_power(w,a,N,J),np.einsum('ni,ij,nj->n',w,M,a),rtol=1e-13)
        for N,J in ((True,.01),(2,0.),(2,float('nan')),(4,.01)):
            with self.assertRaises(ValueError):spin_power(w,a,N,J)

    def test_report(self):
        load=lambda n:read_json(ROOT/'results'/n)
        r=load('cad_four_architecture_front.json');old=load('cad_harmonized_mechanical_front.json')
        ro=load('cad_motor_catalogue_reference.json');web=load('cad_webbed_spur_reference.json')
        parent=load('cad_evidence_mass_tip.json')
        parents={(x['case_id'],x['design_id']):x for x in parent['cases'] if x['scenario']=='G_tip_compact'}
        old_by={x['id']:x for x in old['candidates']};ro_by={x['id']:x for x in ro['cases']};web_by={x['id']:x for x in web['cases']}
        self.assertEqual((r['candidate_count'],r['reused_candidate_count'],r['new_candidate_count'],r['new_matched_cycle_count'],r['new_stop_count']),(792,312,480,11520,92160))
        self.assertEqual({x['id'] for x in r['candidates']},set(old_by)|set(ro_by)|set(web_by))
        self.assertEqual(len(r['candidates']),792)
        self.assertEqual(r['physical_gates'],'OPEN');self.assertFalse(r['hardware_motion_authorized']);self.assertFalse(r['mass_reference_is_exclusion'])
        self.assertEqual(r['actual_qualified_ids'],[]);self.assertEqual(r['complete_system_front_ids'],[]);self.assertEqual(r['hardware_verified_front_ids'],[])
        objectives={k:'min' for k in ('moving_allocation_kg','max_matched_positive_net_mechanical_work_J','max_matched_net_mechanical_power_W','max_stop_moving_force_triangle_N','max_stop_whole_moment_triangle_Nm')}
        unknown=('complete_installed_mass_kg','complete_cost_JPY','assembled_stiffness_Nm_rad','assembled_TCP_rms_m','actual_cycle_energy_J','actual_thermal_margin_C')
        by={x['id']:x for x in r['candidates']}
        moves={'corotation':(1,1),'counterrotation':(1,-1),'shoulder_only':(1,0),'forearm_only':(0,1)}
        # Independently form minimum-jerk samples and differentiate kinetic
        # and potential energy rather than reuse inverse dynamics torques.
        tracks=[]
        for p,T,dwell in ((3.,.5,1.),(5.,.65,2.35)):
            u=np.linspace(0.,1.,1001)
            s=(10*u**3-15*u**4+6*u**5)*math.pi/3
            v=(30*u**2-60*u**3+30*u**4)*math.pi/3/T
            acc=(60*u-180*u**2+120*u**3)*math.pi/3/T**2
            t=np.concatenate((u*T,[T+dwell],T+dwell+u[1:]*T,[2*(T+dwell)]))
            for move,(i,j) in moves.items():
                tracks.append((p,move,s*i,s*j,v*i,v*j,acc*i,acc*j,np.diff(t)))
        for cid,x in by.items():
            z=x['metrics'];d=x['comparison_detail']
            self.assertTrue(all(z[k] is None for k in unknown));self.assertFalse(x['actual_qualified'])
            self.assertTrue(all(v=='OPEN' for v in x['physical_issue_groups'].values()))
            self.assertEqual(x['upstream_candidate_id'],cid);self.assertEqual((d['matched_cycle_count'],d['stop_count']),(24,192))
            if cid in old_by:
                self.assertTrue(d['reused_common_reference']);self.assertEqual(z,old_by[cid]['metrics'])
                self.assertEqual(x['architecture'],old_by[cid]['kind'])
                continue
            c=ro_by[cid] if cid in ro_by else web_by[cid]
            self.assertFalse(d['reused_common_reference']);self.assertEqual(x['source_identity'],c['source_identity'])
            self.assertEqual(x['upper_mass_com_I'],c['upper_mass_com_I']);self.assertEqual(x['fore_mass_com_I'],c['fore_mass_com_I'])
            mu,cu,Iu=x['upper_mass_com_I'];mf,cf,If=x['fore_mass_com_I']
            self.assertAlmostEqual(z['moving_allocation_kg'],mu+mf,places=12)
            N=J=0.
            if cid in web_by:
                self.assertEqual(x['architecture'],'spur')
                N=c['geometry']['ratio'];J=c['geometry']['spin_polar_inertia_kgm2']
                self.assertEqual(d['spin_correction'],dict(external_ratio=N,rotor_pinion_inertia_kgm2=J))
                self.assertEqual(d['source_cycle_results_sha256'],c['cycle_results_sha256']);self.assertEqual(d['source_stop_results_sha256'],c['stop_results_sha256'])
                self.assertAlmostEqual(z['max_stop_whole_moment_triangle_Nm'],c['metrics']['shoulder_stop_triangle_Nm'],places=10)
                # No transmission loss included in common mechanical input.
                self.assertLessEqual(z['max_matched_positive_net_mechanical_work_J'],c['metrics']['matched_positive_mechanical_input_work_J']+1e-9)
            else:
                self.assertEqual(x['architecture'],'direct');self.assertIsNone(d['spin_correction'])
            def coeff(p):
                mt=p+.15;S=mu*cu+(mf+mt)*.24;D=mf*cf+mt*.2
                return Iu+mu*cu**2+(mf+mt)*.24**2,If+mf*cf**2+mt*.2**2,.24*D,S,D,mt
            W=[];P=[]
            for p,move,q1,q2,w1,w2,a1,a2,dt in tracks:
                A,B,H,S,D,mt=coeff(p);delta=q1-q2
                conservative=(A*w1*a1+B*w2*a2+H*np.cos(delta)*(a1*w2+w1*a2)
                    -H*np.sin(delta)*(w1-w2)*w1*w2
                    +9.81*(S-.95*p*.24)*np.cos(q1)*w1+9.81*(D-.95*p*.2)*np.cos(q2)*w2)
                conservative+=J*(((1+N)*w1-N*w2)*((1+N)*a1-N*a2)-w1*a1)
                for drag in (0.,.25,1.):
                    loss=drag*abs(w2-w1)
                    power=np.concatenate((conservative+loss,[0.],(-conservative+loss)[::-1][1:],[0.]))
                    a=power[:-1];b=power[1:];hi=np.maximum(a,b);lo=np.minimum(a,b)
                    both=lo>=0;cross=(hi>0)&(lo<0)
                    area=np.sum(dt[both]*(a[both]+b[both])/2)+np.sum(dt[cross]*hi[cross]**2/(2*(hi[cross]-lo[cross])))
                    W.append(float(area));P.append(float(max(0.,np.max(power))))
            self.assertAlmostEqual(z['max_matched_positive_net_mechanical_work_J'],max(W),places=9)
            self.assertAlmostEqual(z['max_matched_net_mechanical_power_W'],max(P),places=9)
            F=[];Q=[]
            for s in parents[tuple(x['source_identity'][:2])]['stops']:
                p=s['payload_kg'];A,B,H,S,D,mt=coeff(p)
                v=s['bounds']['absolute_speed_box_rad_s'];a=s['bounds']['absolute_acceleration_box_rad_s2']
                h1=math.hypot(a[0],v[0]**2);h2=math.hypot(a[1],v[1]**2)
                F.append(9.81*(mu+mf+mt)+S*h1+D*h2)
                Q.append(A*a[0]+B*a[1]+H*(h1+h2)+9.81*(S+D)+N*J*sum(a))
            self.assertAlmostEqual(z['max_stop_moving_force_triangle_N'],max(F),places=10)
            self.assertAlmostEqual(z['max_stop_whole_moment_triangle_Nm'],max(Q),places=10)
            for k in ('matched_cycles_sha256','stop_results_sha256'):self.assertRegex(d[k],r'^[0-9a-f]{64}$')
        # Independent #99 review extrema, ordered by the five common objectives.
        fixed={
            'belt':((.744776976810,.800799577300),(10.469838676815,10.553955110960),(45.793619035203,46.372844426552),(100.888226197905,101.653518594439),(40.722869503495,40.905687679622)),
            'cable':((.661608167673,.781689564369),(10.391364914573,10.502071906299),(45.203402050820,46.036262348183),(99.803876833202,101.343765611447),(40.535314441594,40.799917594966)),
            'direct':((.751771164867,1.349865474320),(10.529486399399,11.415491729182),(46.198163848955,52.386434586928),(101.100606135319,109.513976922524),(40.848658526507,42.789165853846)),
            'spur':((.974034827910,2.535921696394),(10.726975465662,12.843249522941),(47.739774541864,62.124156767543),(103.984742327466,125.280262220194),(41.352095147301,45.921142928071)),
        }
        for architecture,extrema in fixed.items():
            cohort=[x for x in by.values() if x['architecture']==architecture]
            for metric,(lo,hi) in zip(objectives,extrema):
                vals=[x['metrics'][metric] for x in cohort]
                self.assertAlmostEqual(min(vals),lo,places=7)
                self.assertAlmostEqual(max(vals),hi,places=7)
        expected=[('four_architecture_modeled_mechanics',792),('belt_modeled_mechanics',72),('cable_modeled_mechanics',96),('direct_modeled_mechanics',192),('spur_modeled_mechanics',432),('complete_system_evidence',792)]
        self.assertEqual([(p['profile']['id'],p['ranking']['candidate_count']) for p in r['profiles']],expected)
        for p,(pid,n) in zip(r['profiles'][:-1],expected):
            self.assertEqual(p['profile']['objectives'],objectives);rank=p['ranking']
            group=by if pid.startswith('four_') else {k:x for k,x in by.items() if x['architecture']==pid.split('_')[0]}
            self.assertEqual(set(p['candidate_ids']),set(group));self.assertEqual(rank['eligible_count'],n);self.assertFalse(rank['release_authority'])
            ids=list(group);M=np.array([[group[k]['metrics'][f] for f in objectives] for k in ids])
            witnesses={}
            for i,k in enumerate(ids):
                mask=np.all(M<=M[i],axis=1)&np.any(M<M[i],axis=1)
                ws=sorted(j for j,keep in zip(ids,mask) if keep)
                if ws:witnesses[k]=ws
            self.assertEqual(rank['dominated_by'],witnesses)
            self.assertEqual(rank['conditional_front_ids'],sorted(set(ids)-set(witnesses)))
        self.assertEqual(r['profiles'][-1]['ranking']['eligible_count'],0)
        self.assertFalse(r['profiles'][-1]['ranking']['release_authority'])

if __name__=='__main__':unittest.main()
