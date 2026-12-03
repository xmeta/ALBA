"""ILM interface stock and contact assumptions."""
import math
import unittest
from assembly_ilm_interface import interface_parts, contact_sensitivity
from assembly_attachment_study import mass_rows


class InterfaceTests(unittest.TestCase):
    def test_stock_and_symmetry(self):
        masses=[]
        for radius in (65.,70.):
            parts,contacts=interface_parts(radius)
            rows=mass_rows(parts)
            self.assertEqual(len(parts),len(rows))
            self.assertEqual(len({p['id'] for p in parts}),len(parts))
            self.assertTrue(all(r['mass_kg']>0 for r in rows))
            for owner in ('upper','fore'):
                self.assertAlmostEqual(sum(r['mass_kg']*r['y_m'] for r in rows if r['owner']==owner),0.)
            self.assertTrue(any(p['id']=='hold_ilm_output_ring' and p['attachment_group']=='fore' for p in parts))
            masses.append(sum(r['mass_kg'] for r in rows))
        self.assertGreater(masses[1],masses[0])
        with self.assertRaises(ValueError):
            interface_parts(60.)

    def test_contact_bounds(self):
        s=contact_sensitivity(10.,100.,20.)
        self.assertEqual(len(s['thermal']),9)
        self.assertAlmostEqual(s['thermal'][0]['copper_only_temperature_rise_K'],12.)
        self.assertAlmostEqual(s['structural'][0]['torque_twist_rad'],.01)
        self.assertIsNone(s['actual_contact_stiffness'])
        for bad in (-1.,math.inf,math.nan):
            with self.assertRaises(ValueError):
                contact_sensitivity(bad,100.,20.)


if __name__=='__main__':
    unittest.main()
