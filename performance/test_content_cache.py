"""Failure-injection and key-invalidation tests for local content cache."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from content_cache import ContentCache,MAGIC,VERSION,cache_key,canonical,digest_bytes

def fixture():
    h=digest_bytes(b'input')
    return dict(node='test',algorithm_version='v1',output_schema='report-v1',
        source_hashes={'engine.py':h},input_hashes={'parent.json':h},
        dependency_keys={'parent':h},environment_sha256=h,
        numerical_settings={'threads':1,'strict':True},as_of_utc='2026-12-03')

class CacheTests(unittest.TestCase):
    def test_key_invalidation(self):
        base=fixture();key=cache_key(**base)
        self.assertEqual(key,cache_key(**dict(reversed(list(base.items())))))
        for field,value in (
            ('node','other'),('algorithm_version','v2'),('output_schema','report-v2'),
            ('source_hashes',{'engine.py':digest_bytes(b'new code')}),
            ('input_hashes',{'parent.json':digest_bytes(b'new input')}),
            ('dependency_keys',{'parent':digest_bytes(b'new parent')}),
            ('environment_sha256',digest_bytes(b'new runtime')),
            ('numerical_settings',{'threads':2,'strict':True}),('as_of_utc','2026-12-04')):
            with self.subTest(field=field):
                self.assertNotEqual(key,cache_key(**dict(base,**{field:value})))
        for field,value in (('source_hashes',{}),('input_hashes',{'file':'bad'}),
                           ('environment_sha256','bad'),('as_of_utc','20261203'),
                           ('numerical_settings',{'x':float('nan')})):
            with self.assertRaises(ValueError):cache_key(**dict(base,**{field:value}))

    def test_cold_warm_corrupt_and_disabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=ContentCache(tmp);key=cache_key(**fixture())
            calls=[]
            def generate():
                calls.append(1);return b'valid data'
            def validate(payload):return payload==b'valid data'
            a,event=c.get_or_generate(key,generate,validate)
            self.assertEqual(event['reason'],'missing')
            self.assertEqual(event['status'],'generated')
            self.assertEqual(c.get_or_generate(key,generate,validate)[1]['status'],'hit')
            self.assertEqual(len(calls),1)
            original=c.path(key).read_bytes()
            for bad in (b'',original[:-1],original+b'x',original[:-1]+b'X',
                        MAGIC+struct.pack('>I',2**31),MAGIC+struct.pack('>I',2)+b'{}'):
                c.path(key).write_bytes(bad)
                got,e=c.get_or_generate(key,generate,validate)
                self.assertEqual(got,a);self.assertEqual(e['reason'],'invalid_or_unreadable')
                self.assertEqual(c.path(key).read_bytes(),original)
            # Correct integrity hashes do not establish semantic validity.
            invalid=b'invalid data'
            header=canonical(dict(version=VERSION,key=key,payload_size=len(invalid),payload_sha256=digest_bytes(invalid)))
            c.path(key).write_bytes(MAGIC+struct.pack('>I',len(header))+header+invalid)
            self.assertEqual(c.get_or_generate(key,generate,validate)[0],a)
            self.assertEqual(c.path(key).read_bytes(),original)
            # A valid blob copied under another key must never be accepted.
            other=cache_key(**dict(fixture(),algorithm_version='v2'))
            c.path(other).parent.mkdir(parents=True,exist_ok=True)
            c.path(other).write_bytes(original)
            self.assertEqual(c.get_or_generate(other,generate,validate)[1]['status'],'generated')
            c.path(key).unlink()
            self.assertEqual(c.get_or_generate(key,generate,validate,reuse=False)[1]['reason'],'disabled')
            self.assertFalse(c.path(key).exists())
            with self.assertRaises(ValueError):c.get_or_generate(key,lambda:b'bad',validate)
            self.assertFalse(c.path(key).exists())
            with self.assertRaises(ValueError):c.get_or_generate(key,lambda:b'valid data',lambda _:1)
            self.assertFalse(c.path(key).exists())
            with self.assertRaises(ValueError):c.path('../escape')
            with self.assertRaises(ValueError):ContentCache(tmp,max_payload=True)

    def test_atomic_failure_and_parallel_writers(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=ContentCache(tmp);key=cache_key(**fixture());payload=b'x'*4096
            validate=lambda p:p==payload
            def run(_):return c.get_or_generate(key,lambda:payload,validate)
            # Every caller observes complete validated bytes; simultaneous
            # generation is permitted, no locking or single-flight claim.
            with ThreadPoolExecutor(max_workers=8) as pool:rows=list(pool.map(run,range(24)))
            self.assertTrue(all(p==payload for p,_ in rows))
            self.assertEqual(c.get_or_generate(key,lambda:b'bad',validate)[1]['status'],'hit')
            out=Path(tmp)/'published.json';out.write_bytes(b'old')
            with patch('content_cache.os.replace',side_effect=OSError('injected publication failure')):
                with self.assertRaises(OSError):c.materialize(out,payload)
            self.assertEqual(out.read_bytes(),b'old')
            self.assertFalse(list(Path(tmp).rglob('.alba-stage-*')))
            c.materialize(out,payload);self.assertEqual(out.read_bytes(),payload)
            fresh=cache_key(**dict(fixture(),node='new'))
            with patch('content_cache.os.replace',side_effect=OSError('injected publication failure')):
                with self.assertRaises(OSError):c.get_or_generate(fresh,lambda:payload,validate)
            self.assertFalse(c.path(fresh).exists())
            self.assertFalse(list(Path(tmp).rglob('.alba-stage-*')))

if __name__=='__main__':unittest.main()
