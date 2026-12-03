import json
import re
import unittest
from datetime import date
from decimal import Decimal
from regenerate_baseline import BASELINE,METHOD,RUNS,elapsed,parse_log

def independent_seconds(timestamp):
    # Independent decimal civil-day arithmetic, no production tick parser,
    # floating epoch subtraction, or millisecond timestamp truncation.
    day,clock=timestamp[:-1].split('T')
    h,m,s=clock.split(':')
    return Decimal(date.fromisoformat(day).toordinal()*86400+int(h)*3600+int(m)*60)+Decimal(s)

class HistoricalBaselineTests(unittest.TestCase):
    def test_all_persisted_rows_and_documentation(self):
        b=json.loads(BASELINE.read_text(),parse_float=Decimal)
        readme=(BASELINE.parent.parent/'README.md').read_text()
        self.assertEqual(b['schema'],'alba-ci-historical-log-baseline-v1')
        self.assertEqual(b['method'],METHOD)
        self.assertEqual(len(b['reports']),2)
        counts=[]
        for r,identity,count in zip(b['reports'],RUNS,(154,144)):
            self.assertEqual({k:r[k] for k in identity},identity)
            self.assertEqual(len(r['steps']),count)
            counts.append(count)
            start=independent_seconds(r['log_start']);end=independent_seconds(r['log_end'])
            self.assertEqual(r['log_span_seconds'],end-start)
            self.assertGreater(end,start)
            self.assertIn(f"| {r['head'][:7]} | {r['run']} | {r['status']} | {r['log_span_seconds']:.3f} s | {count} |",readme)
            times=[independent_seconds(s['started_at']) for s in r['steps']]
            self.assertTrue(all(start<=v<=end for v in times))
            self.assertEqual(times,sorted(times))
            cancelled=r['cancelled_at']
            if r['status']=='cancelled':
                self.assertEqual(cancelled,'2026-12-03T03:24:58.2853880Z')
                terminal=independent_seconds(cancelled)
                self.assertTrue(times[-1]<=terminal<=end)
            else:
                self.assertIsNone(cancelled)
                terminal=None
            for i,s in enumerate(r['steps']):
                with self.subTest(run=r['run'],step=i):
                    self.assertTrue(s['name'])
                    following=times[i+1] if i+1<count else terminal
                    expected=None if following is None else following-times[i]
                    self.assertEqual(s['elapsed_to_next_step_seconds'],expected)
                    if expected is not None:self.assertGreaterEqual(expected,0)
                    self.assertIs(s['interrupted'],i==count-1 and terminal is not None)
                    if following is not None:
                        t=r['steps'][i+1]['started_at'] if i+1<count else cancelled
                        self.assertEqual(Decimal(str(elapsed(s['started_at'],t))),expected)
            self.assertIsNone(r['cpu_seconds']);self.assertIsNone(r['peak_rss_kib'])
        self.assertEqual(sum(counts),298)
        self.assertEqual(b['reports'][0]['steps'][0]['elapsed_to_next_step_seconds'],Decimal('0.7518389'))
        self.assertEqual(b['reports'][0]['steps'][-1]['elapsed_to_next_step_seconds'],Decimal('17.1333697'))
        success=b['reports'][1]
        self.assertEqual(success['steps'][-1]['name'],'actions/upload-artifact@v4')
        self.assertIsNone(success['steps'][-1]['elapsed_to_next_step_seconds'])
        top=sorted((x for x in success['steps'] if x['elapsed_to_next_step_seconds'] is not None),key=lambda x:x['elapsed_to_next_step_seconds'],reverse=True)[:9]
        names=[]
        for x in top:
            name=re.search(r'python cad/([^ .]+)\.py',x['name'])[1]
            if name=='verify_evidence':name+=' --publish-derived'
            names.append(name)
            self.assertIn(f"- {name} {x['elapsed_to_next_step_seconds']:.3f}\n",readme)
        self.assertEqual(names,['supported_spur_allocation','verify_evidence --publish-derived','evidence_mass_tip','shoulder_ownership','pocket_section_trade','positive_offset_spur','distal_stock_lightening','test_drive_intake_traces','lightweight_subset'])
        marker=next(x for x in success['artifact_log_lines'] if 'Final size is ' in x)
        self.assertIn('119841742 bytes',marker)
        upload=independent_seconds(marker.split()[0])-independent_seconds(success['steps'][-1]['started_at'])
        self.assertIn(f'({upload:.3f} s including action setup/compression/transfer)',readme)

    def test_parser_fixture(self):
        raw='\n'.join([
            '\ufeff2026-12-03T23:59:59.0000000Z setup',
            '2026-12-03T23:59:59.0000001Z ##[group]Runner Image',
            '2026-12-03T23:59:59.0000002Z Image: ubuntu-fixture',
            '2026-12-03T23:59:59.0000003Z Version: 1.2',
            '2026-12-03T23:59:59.0000004Z ##[endgroup]',
            '2026-12-03T23:59:59.0000005Z Successfully set up CPython (3.11.18)',
            '2026-12-03T23:59:59.9999999Z ##[group]Run first',
            '2026-12-04T00:00:00.0000001Z ##[group]Run second',
            '2026-12-04T00:00:00.0000003Z teardown'])
        r=parse_log(raw,{'status':'success'})
        self.assertEqual(r['steps'][0]['elapsed_to_next_step_seconds'],.0000002)
        self.assertIsNone(r['steps'][1]['elapsed_to_next_step_seconds'])
        cancelled=raw.replace('00:00:00.0000003Z teardown','00:00:00.0000003Z ##[error]The operation was canceled.')
        r=parse_log(cancelled,{'status':'cancelled'})
        self.assertTrue(r['steps'][1]['interrupted'])
        self.assertEqual(r['steps'][1]['elapsed_to_next_step_seconds'],.0000002)
        with self.assertRaises(ValueError):parse_log(cancelled,{'status':'success'})
        with self.assertRaises(ValueError):parse_log(raw,{'status':'cancelled'})
        with self.assertRaises(ValueError):parse_log(raw.replace('00:00:00.0000001Z ##[group]Run second','00:00:00.0000001Z not a group').replace('23:59:59.9999999Z ##[group]Run first','23:59:58.9999999Z ##[group]Run first'),{'status':'success'})
        with self.assertRaises(ValueError):elapsed('2026-12-04T00:00:00.0000001Z','2026-12-03T23:59:59.9999999Z')
        with self.assertRaises(ValueError):elapsed('2','2026-12-04T00:00:00.0000001Z')

if __name__=='__main__':unittest.main()
