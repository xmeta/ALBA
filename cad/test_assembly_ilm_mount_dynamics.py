"""Validate ILM replacement and independent retention equations."""
import copy
import json
import math
import unittest
from pathlib import Path

from assembly_ilm_mount_dynamics import ilm_study, mount_rows, retention
from envelope import ROOT, load_model


class MountDynamicsTest(unittest.TestCase):
    def test_retention_known_point_masses(self):
        cfg=dict(arm=dict(L1=.24,L2=.2,tool_mass=.15),
                 limits=dict(link_absolute_speed_rad_s=2.))
        u,f=(1.,.12,.01),(2.,.1,.02)
        r=retention(u,f,dict(stop_output_torque_triangle_Nm=[40.,20.]),cfg)
        c=r['payload_cases'][0]
        self.assertAlmostEqual(c['static_relative_elbow_hold_Nm'],9.81*(.2+3.15*.2))
        self.assertAlmostEqual(c['static_relative_shoulder_hold_Nm'],9.81*(.12+5.15*.24+.2+3.15*.2))
        # At aligned links and maximum same-direction absolute velocity:
        expected=2*(.01+.02+.12**2+2*(.24+.1)**2+3.15*(.24+.2)**2)
        self.assertAlmostEqual(c['whole_moving_body_kinetic_energy_upper_J'],expected)
        self.assertIsNone(r['actual_retention_capacity'])
        self.assertFalse(r['hardware_motion_authorized'])
        with self.assertRaises(ValueError):
            retention(u,f,dict(stop_output_torque_triangle_Nm=[float('nan'),20]),cfg)

    def test_stock_geometry_and_invalid_inputs(self):
        model=load_model(ROOT/'config/nominal.toml')
        ledger=[
            dict(name='ilm_upper_interface',owner='upper',mass_kg=.01,x_m=.24,I_com_kgm2=0.),
            dict(name='ilm_fore_interface',owner='fore',mass_kg=.01,x_m=0.,I_com_kgm2=0.),
            dict(name='body_u',owner='upper',mass_kg=1.,x_m=.12,I_com_kgm2=.01),
            dict(name='body_f',owner='fore',mass_kg=1.,x_m=.1,I_com_kgm2=.01)]
        from integrated_elbow import model_from_rows
        _,u,f=model_from_rows(model,ledger)
        case=dict(mass_ledger=ledger,modeled_link_mass_com_inertia=[u,f],
                  modeled_moving_mass_kg=u[0]+f[0])
        parts,refs=[],[]
        for name,owner,dims in [('ilm_housing_stock_proposal','upper',[61.5,52.4,57.5]),
                                ('ilm_shaft_sleeve_stock_proposal','fore',[37.,54.2,32.])]:
            ro,h,ri=dims
            volume=math.pi*(ro**2-ri**2)*h
            parts.append(dict(id=name,attachment_group=owner,shape='ring',axis='z',
                              dimensions_mm=dims,reference_center_mm=[240.,0.,0.]))
            refs.append(dict(component_id=name,volume_mm3=volume,assumed_density_kg_m3=2700.,
                             assumed_stock_mass_kg=volume*2700e-9,actual_mass_kg=None))
        mount=dict(geometry=dict(components=parts),stock_mass_references=refs,
                   stock_mass_total_kg=sum(r['assumed_stock_mass_kg'] for r in refs),
                   included_in_common_dynamics=False,actual_mass_match_verified=False,
                   existing_interface_allowances_kg=[.02]*3)
        updated,old,new,alt,nu,nf=mount_rows(case,mount,model)
        self.assertAlmostEqual(sum(r['mass_kg'] for r in new),.3702,places=4)
        self.assertAlmostEqual(nu[0]+nf[0],2+mount['stock_mass_total_kg'])
        self.assertEqual({r['name'] for r in updated}&{r['name'] for r in old},set())
        self.assertGreater(nu[1],u[1])
        self.assertLess(nf[1],f[1])
        for mutate in (
            lambda c,m:c['mass_ledger'].append(copy.deepcopy(c['mass_ledger'][0])),
            lambda c,m:c['mass_ledger'][0].update(mass_kg=.03),
            lambda c,m:m['stock_mass_references'][0].update(assumed_density_kg_m3=float('nan')),
            lambda c,m:m['geometry']['components'][0].update(attachment_group='fore'),
            lambda c,m:m.update(included_in_common_dynamics=True)):
            bad_c,bad_m=copy.deepcopy(case),copy.deepcopy(mount)
            mutate(bad_c,bad_m)
            with self.assertRaises(ValueError):
                mount_rows(bad_c,bad_m,model)


if __name__=='__main__':
    unittest.main()
