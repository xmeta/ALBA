import math
import unittest
from elbow_distal_loads import ROOT,report,manifest,evaluate
from elbow_web_relocation import report as web_report
from elbow_adapter_relief import report as relief_report
from elbow_torque_interfaces import evaluate as torque_evaluate
from evidence_contract import digest,_read
from envelope import load_model

class DistalLoadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.r=report(ROOT/'results')

    def test_mass_and_load_oracles(self):
        m=load_model(ROOT/'config/nominal.toml')
        parents={x['concept_id']:x for x in _read(ROOT/'results/cad_integrated_elbow.json')['candidates']}
        self.assertEqual(len(self.r['cases']),24)
        self.assertEqual(len({x['parent_case_id'] for x in self.r['cases']}),24)
        for c in self.r['cases']:
            parent=parents[c['parent_concept_id']]
            rows=[r for r in parent['mass_ledger'] if r['name'] not in ('shaft','hub','adapter','rim','web')]+c['replacement_solid_rows']
            for owner in ('upper','fore'):
                rr=[r for r in rows if r['owner']==owner]
                mass=sum(r['mass_kg'] for r in rr)
                x=sum(r['mass_kg']*r['x_m'] for r in rr)/mass
                I=sum(r['I_com_kgm2']+r['mass_kg']*((r['x_m']-x)**2+r.get('y_m',0.)**2) for r in rr)
                for a,b in zip(c[owner+'_mass_com_I'],(mass,x,I)):self.assertAlmostEqual(a,b,places=12)
            self.assertAlmostEqual(c['total_allocated_mass_kg']-parent['whole_arm_allocated_mass_kg'],c['delta_allocated_mass_kg'],places=12)
            # Independent closed form mass delta: added retention stock and
            # flange/rim, less adapter relief; web relocation has no mass delta.
            d,D,da,Da,L,ro,ri=(17,30,19.15,27.9,13,18,9.5) if c['bearing']=='61903-2RS1' else (20,32,22.8,29.9,17,19,11)
            retention=math.pi/4*(L+3)*1e-9*((da**2-d**2)*7850+(D**2-Da**2)*2810)
            g=c['side_gap_mm'];p=110/math.pi
            flange=math.pi*((34.5**2-31**2)*2*g+((p+3.6)**2-31**2)*8)*2810e-9
            removed=math.pi*((da/2+.75)**2-ri**2)*2810e-9*(.75 if c['adapter_mode']=='local_counterbore' else (15 if d==17 else 13))
            self.assertAlmostEqual(c['delta_allocated_mass_kg'],retention+flange-removed,places=12)
            self.assertFalse(c['transmission_envelope_complete']);self.assertFalse(c['command_guard_approved'])
            self.assertEqual(c['physical_gates'],'OPEN')
            mass,x,I=c['fore_mass_com_I']
            self.assertEqual({(b['payload_kg'],b['T_s']) for b in c['benchmarks']},{(3.,.5),(5.,.65)})
            for b in c['benchmarks']:
                p,T=b['payload_kg'],b['T_s'];mt=m.arm.tool_mass+p
                v=1.875*math.pi/(3*T);a=10*math.pi/(3*math.sqrt(3)*T*T)
                bound=(I+mass*x*x+mt*m.arm.L2**2)*a+m.arm.L1*(mass*x+mt*m.arm.L2)*math.sqrt(a*a+v**4)+9.81*(mass*x+mt*m.arm.L2)
                self.assertAlmostEqual(b['ideal_distal_box_bound_Nm'],bound)
                self.assertAlmostEqual(b['ideal_effective_tension_difference_box_bound_N'],bound*1000*math.pi/110)
                self.assertEqual(set(b['moves']),{'corotation','counterrotation','shoulder_only','forearm_only'})
                for name,z in b['moves'].items():
                    self.assertEqual(z['sample_count'],1001)
                    delta={'corotation':(60,60),'counterrotation':(60,-60),'shoulder_only':(60,0),'forearm_only':(0,60)}[name]
                    torques=[];forces=[]
                    for k in range(1001):
                        s=k/1000
                        tracks=[(math.radians(d)*(10*s**3-15*s**4+6*s**5),math.radians(d)*30*s**2*(1-s)**2/T,math.radians(d)*60*s*(1-s)*(1-2*s)/T**2) for d in delta]
                        (q1,w1,a1),(q2,w2,a2)=tracks
                        fx=fy=0.;tau=I*a2
                        for kg,L in ((mass,x),(mt,m.arm.L2)):
                            ax=ay=0.
                            for length,(q,vel,acc) in zip((m.arm.L1,L),tracks):
                                ax-=length*(math.cos(q)*vel*vel+math.sin(q)*acc)
                                ay+=length*(-math.sin(q)*vel*vel+math.cos(q)*acc)
                            fx-=kg*ax;fy-=kg*(9.81+ay)
                            tau+=kg*L*(math.cos(q2)*(ay+9.81)-math.sin(q2)*ax)
                        torques.append(tau);forces.append(math.hypot(fx,fy))
                    self.assertAlmostEqual(z['sampled_min_signed_Nm'],min(torques),places=8)
                    self.assertAlmostEqual(z['sampled_max_signed_Nm'],max(torques),places=8)
                    self.assertAlmostEqual(z['sampled_distal_resultant_N'],max(forces),places=8)
                    self.assertGreaterEqual(z['sampled_abs_peak_Nm'],9.81*(mass*x+mt*m.arm.L2)-1e-10)
                    self.assertLessEqual(z['sampled_abs_peak_Nm'],bound+1e-8)
                    self.assertAlmostEqual(z['sampled_abs_peak_Nm'],max(abs(z['sampled_min_signed_Nm']),abs(z['sampled_max_signed_Nm'])))
                    self.assertAlmostEqual(z['sampled_effective_tension_difference_N'],z['sampled_abs_peak_Nm']*1000*math.pi/110)
                    k=c['cut_minimum_moment_mm3']
                    if k:self.assertAlmostEqual(z['conditional_if_full_torque_crosses_cut_MPa'],1000*z['sampled_abs_peak_Nm']/k)
                    else:self.assertIsNone(z['conditional_if_full_torque_crosses_cut_MPa'])
        self.assertEqual(manifest(self.r)['canonical_report_sha256'],digest(self.r))

    def test_parent_identity(self):
        m=load_model(ROOT/'config/nominal.toml')
        seeds={x['concept_id']:x for x in _read(ROOT/'results/cad_integrated_elbow.json')['candidates']}
        web=web_report(ROOT/'results')
        by={x['relief_id']:x for x in relief_report(ROOT/'results')['cases']}
        rows={x['parent_case_id']:x for x in self.r['cases']}
        for c in web['cases']:
            p=by[c['design_key']['parent_relief_id']]
            seed=seeds[p['design_key']['parent_concept_id']]
            actual=rows[c['case_id']]
            self.assertEqual(actual['parent_concept_id'],seed['concept_id'])
            self.assertEqual(actual['parent_relief_id'],p['relief_id'])
            self.assertEqual(actual['cut_evidence_sha256'],digest(torque_evaluate(c)))
            with self.assertRaises(ValueError):evaluate(m,{**seed,'concept_id':'same-bearing-other-design'},c,p)
            with self.assertRaises(ValueError):evaluate(m,seed,c,{**p,'relief_id':'other-relief'})
            with self.assertRaises(ValueError):evaluate(m,seed,c,{**p,'bearing':'wrong-bearing'})

if __name__=='__main__':unittest.main()
