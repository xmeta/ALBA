import math
import unittest
from focus_mass_audit import rounded_rect_area
from envelope import ROOT
from transmission_evidence_ledger import read_json

class MassAuditTests(unittest.TestCase):
    def test_area(self):
        self.assertAlmostEqual(rounded_rect_area(24,12,2),288-16+4*math.pi)
        with self.assertRaises(ValueError):rounded_rect_area(2,2,2)

    def test_report(self):
        r=read_json(ROOT/'results/cad_focus_mass_audit.json')
        e=read_json(ROOT/'results/cad_focus_equal_task.json');by={x['case_id']:x for x in e['cases']}
        self.assertEqual(len(r['cases']),16);self.assertEqual({x['case_id'] for x in r['cases']},set(by));self.assertEqual(r['actual_qualified_ids'],[])
        motors={x['case_id']:x for x in read_json(ROOT/'results/cad_fore_motor_cycle.json')['cases']}
        for c in r['cases']:
            rows=c['mass_ledger'];self.assertEqual(len({(x['owner'],x['name']) for x in rows}),len(rows))
            self.assertEqual(rows,sorted(rows,key=lambda x:-x['mass_kg']));self.assertEqual(c['largest_five_allocations'],rows[:5])
            self.assertEqual(set(c['stage_totals_kg']),{'retained_seed','replacement_annuli','extension','pad_and_insert'})
            for k,v in c['stage_totals_kg'].items():self.assertAlmostEqual(v,sum(x['mass_kg'] for x in rows if x['allocation_stage']==k))
            for key in ('upper_mass_com_I','fore_mass_com_I'):
                for a,b in zip(c[key],motors[c['case_id']][key]):self.assertAlmostEqual(a,b,places=10)
            self.assertAlmostEqual(sum(x['mass_kg'] for x in rows),by[c['case_id']]['allocated_arm_mass_kg'])
            for owner,key in [('upper','upper_mass_com_I'),('fore','fore_mass_com_I')]:
                m,x,I=c[key];rr=[v for v in rows if v['owner']==owner]
                self.assertAlmostEqual(sum(v['mass_kg'] for v in rr),m)
                self.assertAlmostEqual(sum(v['mass_kg']*v['x_m'] for v in rr),m*x)
                self.assertAlmostEqual(sum(v['I_com_kgm2']+v['mass_kg']*(v['x_m']**2+v.get('y_m',0.)**2) for v in rr),I+m*x*x)
            self.assertAlmostEqual(c['tube_mass_sensitivity']['listing_implied_pair_kg'],.0816*.28)
            self.assertAlmostEqual(c['tube_mass_sensitivity']['difference_kg'],.0816*.28-2*math.pi*(.009**2-.008**2)*.14*1600)
            removed=(2*(24*12-16+4*math.pi)+(14*20-16+4*math.pi))*6*2810e-9
            self.assertAlmostEqual(c['hypothetical_pocket_saving_kg'],removed)
            self.assertAlmostEqual(c['arithmetic_gap_after_pockets_kg'],c['total_allocated_mass_kg']-.55-removed)
            self.assertIsNone(c['actual_revised_mass_kg']);self.assertFalse(c['actual_qualified'])

if __name__=='__main__':unittest.main()
