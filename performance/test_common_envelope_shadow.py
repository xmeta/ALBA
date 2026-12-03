"""Input-key separation and explicit local import inventory regression."""
import ast
import json
from pathlib import Path
import tempfile
import unittest
from common_envelope_shadow import SOURCES,INPUTS,ROOT,context,pack,unpack,payload_valid,REPORT,MANIFEST,observations,timing_summary
from content_cache import cache_key,digest_bytes

class CommonShadowTests(unittest.TestCase):
    def test_transitive_local_imports(self):
        modules={}
        for parent in ('cad','optimization','simulation','performance'):
            for p in (ROOT/parent).glob('*.py'):
                modules.setdefault(p.stem,[]).append(p.relative_to(ROOT).as_posix())
        seen=set();pending=['cad/remote_common_envelope.py','performance/common_envelope_shadow.py']
        while pending:
            path=pending.pop()
            if path in seen:continue
            seen.add(path)
            for n in ast.walk(ast.parse((ROOT/path).read_text())):
                names=([a.name.split('.')[0] for a in n.names] if isinstance(n,ast.Import)
                       else [n.module.split('.')[0]] if isinstance(n,ast.ImportFrom) and n.module else [])
                for name in names:
                    if name in modules:
                        self.assertEqual(len(modules[name]),1,(path,name))
                        pending.extend(modules[name])
        self.assertEqual(seen,set(SOURCES))
        self.assertEqual(len(INPUTS),len(set(INPUTS)))
        self.assertNotIn(REPORT,INPUTS);self.assertNotIn(MANIFEST,INPUTS)
        self.assertNotIn('config/domestic_belt_quote_responses.json',INPUTS)

    def test_key_is_input_not_output_or_revision(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name in SOURCES+INPUTS+(REPORT,MANIFEST,'README.md'):
                p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(name)
            env={'python':'fixture','numpy':'fixture','threads':1}
            base=context(root,env);k=cache_key(**base)
            for name in (REPORT,MANIFEST,'README.md'):
                (root/name).write_text('unrelated')
                self.assertEqual(cache_key(**context(root,env)),k)
            for name in ('config/nominal.toml','results/cad_integrated_elbow.json','cad/remote_common_envelope.py','simulation/alba2_model.py'):
                p=root/name;old=p.read_bytes();p.write_bytes(old+b'changed')
                self.assertNotEqual(cache_key(**context(root,env)),k)
                p.write_bytes(old)
            self.assertNotEqual(cache_key(**context(root,dict(env,threads=2))),k)
            self.assertNotEqual(cache_key(**context(root,env,dict(base['numerical_settings'],fast_math=True))),k)
            (root/INPUTS[0]).unlink()
            with self.assertRaises(FileNotFoundError):context(root,env)

    def test_observation_blockers_and_timing(self):
        env={'python':'fixture','threads':1}
        native=dict(supported=True,files_sha256={'/lib/example.so':'a'*64},unresolved=[])
        obs=dict(opened=[INPUTS[0]],modules=[SOURCES[0]],environment=env,native=native)
        self.assertEqual(observations(obs,env),([],[]))
        self.assertEqual(observations(dict(obs,opened=['config/unexpected.json']),env),
            (['config/unexpected.json'],['undeclared_repository_dependency']))
        self.assertEqual(observations(dict(obs,environment=dict(env,threads=2)),env)[1],
            ['worker_environment_mismatch'])
        for broken in (dict(native,supported=False),dict(native,unresolved=['/lib/missing.so'])):
            self.assertEqual(observations(dict(obs,native=broken),env)[1],['unresolved_native_inventory'])
        self.assertEqual(timing_summary([3.,1.,2.]),dict(count=3,seconds=[3.,1.,2.],
            minimum_seconds=1.,median_seconds=2.,maximum_seconds=3.,range_seconds=2.))

    def test_packed_pair(self):
        self.assertEqual(unpack(pack(b'report',b'manifest')),(b'report',b'manifest'))
        for value in (b'',b'\x00'*8,pack(b'',b'manifest'),pack(b'report',b'')):
            with self.assertRaises(ValueError):unpack(value)
        self.assertFalse(payload_valid(b'wrong',b'other'))

if __name__=='__main__':unittest.main()
