import copy
import math
import unittest
from envelope import ROOT,load_model
from domestic_stock_handoff import extension,stock_fit,update_fore

def ring(name,ri,ro,z0,z1):
    return dict(name=name,owner='fore',ri=ri,ro=ro,z0=z0,z1=z1,density=2810.)

class StockTests(unittest.TestCase):
    def test_extension_and_inertia(self):
        web=dict(stations=[ring('adapter',10,18,20,30)])
        seed=dict(attachment_boxes=[dict(name='fore_bridge',box_mm=[-18,48,-20,20,30,36])])
        x=extension(web,seed,34)
        dm=math.pi*(18**2-10**2)*4*2810e-9
        self.assertAlmostEqual(x['added_annular_stock_kg'],dm)
        self.assertAlmostEqual(x['ideal_adapter_torsional_compliance_ratio'],1.4)
        self.assertEqual(x['shifted_bridge_box_mm'][-2:],[34,40])
        self.assertEqual(x['original_adapter_to_shifted_bridge_gap_mm'],4)
        self.assertEqual(x['positive_volume_overlap_pairs'],[])
        m=load_model(ROOT/'config/nominal.toml')
        _,a=update_fore(m,dict(fore_mass_com_I=[.5,.1,.002]),x)
        self.assertAlmostEqual(a[0],.5+dm);self.assertAlmostEqual(a[0]*a[1],.05)
        self.assertAlmostEqual(a[2]+a[0]*a[1]**2,.002+.5*.1**2+dm*(18**2+10**2)/2e6)
        self.assertFalse(x['actual_connection_verified'])
        with self.assertRaises(ValueError):extension(web,seed,29)

    def test_stock_containment(self):
        web=dict(stations=[ring('rim',31,34.5,-13.25,13.25),ring('flange_negative',31,38,-17.25,-13.25),
                           ring('flange_positive',31,38,13.25,17.25)],wrap=ring('wrap',31,38,-12.5,12.5))
        for width,z,expected in ((33,0,False),(44,0,True),(44,3,True),(33,-3,False)):
            x=stock_fit(web,dict(remote_end_full_width_mm=width,elbow_proxy_center_z_mm=z))
            self.assertEqual(x['existing_stock_enclosed'],expected)
            self.assertIsNone(x['shoulder_stock_enclosure'])

if __name__=='__main__':unittest.main()
