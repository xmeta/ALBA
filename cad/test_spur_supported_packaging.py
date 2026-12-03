import itertools
import math
import unittest
from envelope import ROOT
from transmission_evidence_ledger import read_json
from spur_supported_packaging import annular,radial_gap,box_gap,pair,package,support_reference

class SpurSupportedPackagingTests(unittest.TestCase):
    def test_geometry_and_support(self):
        a=annular('a',(0.,0.),10.,20.,(-5.,5.),'fore')
        b=annular('b',(0.,0.),0.,8.,(-2.,2.),'upper')
        self.assertEqual(radial_gap(a,b),2.)
        self.assertEqual(pair(a,b),2.)
        c=annular('c',(30.,0.),0.,11.,(-2.,2.),'upper')
        self.assertEqual(radial_gap(a,c),-1.)
        self.assertEqual(box_gap(a,[-2.,2.,-2.,2.,-1.,1.]),10.-math.sqrt(8.))
        self.assertEqual(box_gap(a,[21.,25.,-1.,1.,-1.,1.]),1.)
        with self.assertRaises(ValueError):annular('bad',(0.,0.),4.,3.,(-1.,1.),'fore')
        p=dict(gear_overhang_mm=10.,support_span_mm=12.)
        z=support_reference(p,600.,6.)
        self.assertAlmostEqual(z['near_signed_reaction_N'],1100.)
        self.assertAlmostEqual(z['far_signed_reaction_N'],-500.)
        self.assertAlmostEqual(z['nominal_bending_MPa'],6000*6/(math.pi*12**4/64))
        self.assertAlmostEqual(z['nominal_torsional_shear_MPa'],6000*6/(math.pi*12**4/32))
        self.assertAlmostEqual(z['ideal_overhung_deflection_mm'],600*100*22/(3*210000*(math.pi*12**4/64)))

    def test_report(self):
        load=lambda n:read_json(ROOT/'results'/n)
        r=load('cad_spur_supported_packaging.json')
        web=load('cad_webbed_spur_reference.json');integ=load('cad_integrated_link_allocations.json')
        old={tuple(x['source_identity']):x for x in web['cases']}
        parents={(x['case_id'],x['design_id']):x for x in integ['cases'] if x['architecture']=='cross' and x['design_id']!='control'}
        inv={tuple(x['source_identity']):x for x in r['inventories']}
        self.assertEqual(set(inv),set(parents))
        self.assertEqual((r['geometry_count'],r['represented_candidate_count'],r['placement_count']),(144,432,4608))
        self.assertEqual(len(r['cases']),144)
        self.assertEqual(r['actual_qualified_ids'],[])
        self.assertEqual(r['physical_gates'],'OPEN')
        self.assertFalse(r['hardware_motion_authorized']);self.assertFalse(r['mass_reference_is_exclusion'])
        for key,p in parents.items():
            ii=inv[key]
            source={s['name']:s for s in p['geometry']['revised_elbow_annular_stations'] if s['name'] not in ('rim','web','flange_negative','flange_positive')}
            self.assertEqual({x['name'] for x in ii['annuli']},set(source))
            for a in ii['annuli']:
                s=source[a['name']];self.assertEqual(a['xy'],[0.,0.])
                self.assertEqual((a['ri_mm'],a['ro_mm'],*a['z_mm']),(s['ri'],s['ro'],s['z0'],s['z1']))
            upper={x['name']:x['box_mm'] for x in ii['fixed_boxes']}
            fore={x['name']:x for x in ii['swept_fore_envelopes']}
            for row in p['mass_ledger']:
                if 'box_mm' not in row:continue
                b=row['box_mm']
                if row['owner']=='upper':
                    self.assertEqual(upper[row['name']],[b[0]-240,b[1]-240,*b[2:]])
                elif row['owner']=='fore':
                    f=fore[row['name']]
                    self.assertAlmostEqual(f['ro_mm'],math.hypot(max(map(abs,b[:2])),max(map(abs,b[2:4]))))
                    self.assertEqual(f['z_mm'],b[4:])
        expected={(z,s,gap) for z,s,gap in itertools.product((-36.,-24.,-12.,0.,12.,24.,36.,48.),(-1,1),(22.,30.))}
        clean=contact=0;ids=[]
        def sep(a,b):
            # Independently determine whether closed concentric/offset annuli
            # are separated, by possible distances from one center.
            d=math.hypot(a['xy'][0]-b['xy'][0],a['xy'][1]-b['xy'][1])
            dr=max(d-a['ro_mm']-b['ro_mm'],a['ri_mm']-d-b['ro_mm'],b['ri_mm']-d-a['ro_mm'])
            az,bz=a['z_mm'],b['z_mm']
            return max(max(az[0],bz[0])-min(az[1],bz[1]),dr)
        for row in r['cases']:
            key=tuple(row['source_identity']);g=row['geometry'];b=key[-1]
            group=[old[(*key,t)] for t in (2.,4.,b)]
            self.assertEqual(row['candidate_ids'],[x['id'] for x in group]);ids+=row['candidate_ids']
            self.assertEqual(g,group[-1]['geometry'])
            w=max(group,key=lambda x:x['mesh_reference']['normal_force_N'])
            self.assertEqual(row['load_witness_id'],w['id'])
            force=w['mesh_reference']['normal_force_N'];torque=w['mesh_reference']['output_torque_triangle_Nm']/g['ratio']
            self.assertEqual(len(row['layouts']),32)
            self.assertEqual({(x['placement']['gear_center_z_mm'],x['placement']['motor_side'],x['placement']['motor_gap_mm']) for x in row['layouts']},expected)
            ii=inv[key[:2]]
            for x in row['layouts']:
                p=x['placement'];s=x['screen'];v=x['support_reference'];z=p['gear_center_z_mm'];side=p['motor_side'];gap=p['motor_gap_mm']
                wheel,pin,motor,near,far,shaft=p['pieces']
                self.assertEqual([a['name'] for a in p['pieces']],['wheel_tip_stock','pinion_tip_stock','motor_outer_envelope','support_0','support_1','shaft_envelope'])
                self.assertEqual(wheel['xy'],[0.,0.]);self.assertEqual(wheel['z_mm'],[z-b/2,z+b/2]);self.assertEqual(pin['z_mm'],wheel['z_mm'])
                for a in (pin,motor,near,far,shaft):self.assertEqual(a['xy'],[-15*(1+g['ratio']),0.])
                self.assertAlmostEqual(p['axial_span_mm'],b+gap+g['motor_axial_reference_mm'])
                a=b/2+6;L=gap-12
                self.assertEqual(p['gear_overhang_mm'],a);self.assertEqual(p['support_span_mm'],L)
                self.assertEqual(p['near_support_center_z_mm'],z+side*a)
                self.assertEqual(p['far_support_center_z_mm'],z+side*(a+L))
                self.assertEqual((near['ri_mm'],near['ro_mm'],near['z_mm'][1]-near['z_mm'][0]),(6.,14.,8.))
                self.assertAlmostEqual(sep(wheel,motor),gap)
                self.assertAlmostEqual(sep(near,far),L-8)
                self.assertAlmostEqual(v['transverse_force_N'],force);self.assertAlmostEqual(v['transmitted_pinion_torque_Nm'],torque)
                self.assertAlmostEqual(v['near_signed_reaction_N']+v['far_signed_reaction_N'],force)
                self.assertAlmostEqual(v['far_signed_reaction_N']*L,-force*a)
                self.assertAlmostEqual(v['nominal_bending_MPa'],32*force*a/(math.pi*12**3))
                self.assertAlmostEqual(v['nominal_torsional_shear_MPa'],16*1000*torque/(math.pi*12**3))
                self.assertAlmostEqual(v['ideal_overhung_deflection_mm'],64*force*a*a*(a+L)/(3*210000*math.pi*12**4))
                checks=[]
                for A in p['pieces']:
                    for B in ii['annuli']+ii['swept_fore_envelopes']:checks.append(([A['name'],B['name']],sep(A,B)))
                    for B in ii['fixed_boxes']:
                        x0,x1,y0,y1,z0,z1=B['box_mm'];xx,yy=A['xy']
                        nx=min(max(xx,x0),x1);ny=min(max(yy,y0),y1)
                        radial=max(math.hypot(xx-nx,yy-ny)-A['ro_mm'],A['ri_mm']-math.hypot(max(abs(xx-x0),abs(xx-x1)),max(abs(yy-y0),abs(yy-y1))))
                        axial=max(max(A['z_mm'][0],z0)-min(A['z_mm'][1],z1),0.) if A['z_mm'][0]>=z1 or A['z_mm'][1]<=z0 else max(A['z_mm'][0]-z1,z0-A['z_mm'][1])
                        checks.append(([A['name'],B['name']],max(axial,radial)))
                for A,B in ((wheel,motor),(wheel,near),(wheel,far),(wheel,shaft),(pin,motor),(pin,near),(pin,far),(motor,near),(motor,far),(near,far)):
                    checks.append(([A['name'],B['name']],sep(A,B)))
                self.assertEqual(s['pair_count'],len(checks))
                neg=[(k,v) for k,v in checks if v<-1e-9]
                self.assertEqual(s['negative_envelope_pair_count'],len(neg))
                self.assertEqual([q['pair'] for q in s['negative_envelope_pairs']],[k for k,v in neg])
                self.assertEqual(s['no_negative_represented_envelope_pairs'],not neg)
                ext=next(q for q in ii['annuli'] if q['name']=='rotor_extension')
                overlap=max(0.,min(wheel['z_mm'][1],ext['z_mm'][1])-max(wheel['z_mm'][0],ext['z_mm'][0]))
                self.assertEqual(s['rotor_extension_axial_overlap_mm'],overlap)
                self.assertAlmostEqual(s['nominal_rotor_extension_contact_area_mm2'],2*math.pi*wheel['ri_mm']*overlap)
                clean+=not neg;contact+=not neg and overlap>0
                self.assertIsNone(s['actual_full_clearance']);self.assertIsNone(v['actual_bearing_life']);self.assertFalse(x['actual_qualified'])
        self.assertEqual(set(ids),{x['id'] for x in old.values()});self.assertEqual(len(ids),432)
        self.assertEqual(r['local_nonnegative_envelope_count'],clean)
        self.assertEqual(r['local_nonnegative_with_hub_overlap_count'],contact)
        self.assertEqual((clean,contact),(576,0))
        layouts=[x for row in r['cases'] for x in row['layouts']]
        clean_rows=[x['placement'] for x in layouts if x['screen']['no_negative_represented_envelope_pairs']]
        self.assertEqual({(p['gear_center_z_mm'],p['motor_side']) for p in clean_rows},{(-36.,-1),(48.,1)})
        for z in (-36.,48.):
            self.assertEqual(sum(p['gear_center_z_mm']==z for p in clean_rows),288)
        fixed=(
            ('near_signed_reaction_N',402.710799342,1406.727241091),
            ('far_signed_reaction_N',-736.857126286,-134.236933114),
            ('nominal_bending_MPa',14.242980967,43.434982963),
            ('nominal_torsional_shear_MPa',11.153353427,27.828772483),
            ('nominal_von_mises_MPa',24.001132991,64.883892290),
            ('ideal_overhung_deflection_mm',.000644325329,.003665544859),
        )
        for k,lo,hi in fixed:
            values=[x['support_reference'][k] for x in layouts]
            self.assertAlmostEqual(min(values),lo,places=7)
            self.assertAlmostEqual(max(values),hi,places=7)
        self.assertAlmostEqual(min(x['placement']['axial_span_mm'] for x in layouts),45.7)
        self.assertAlmostEqual(max(x['placement']['axial_span_mm'] for x in layouts),68.)

if __name__=='__main__':unittest.main()
