"""Input-key separation and explicit local import inventory regression."""
import ast
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from common_envelope_shadow import SOURCES,INPUTS,ROOT,context,pack,unpack,payload_valid,REPORT,MANIFEST,observations,timing_summary,require_unchanged,native_inventory_from_maps,mapped_identity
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

    def test_trial_boundary_identity_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name in SOURCES+INPUTS+(REPORT,MANIFEST):
                p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(name)
            env={'python':'fixture','threads':1}
            before=context(root,env)
            reference=pack((root/REPORT).read_bytes(),(root/MANIFEST).read_bytes())
            def check(phase):
                require_unchanged(root,before,reference,phase,lambda:env)
            phases=('warm-1 before','warm-2 after','missing-recovery before',
                    'corrupt-recovery after','final eligibility','before result publication')
            for phase in phases:
                check(phase)
                for name in (INPUTS[0],SOURCES[0],REPORT,MANIFEST):
                    p=root/name;old=p.read_bytes()
                    try:
                        p.write_bytes(old+b'changed')
                        with self.subTest(phase=phase,name=name),self.assertRaisesRegex(ValueError,'changed during'):
                            check(phase)
                    finally:p.write_bytes(old)
                with self.assertRaisesRegex(ValueError,'input/environment changed during'):
                    require_unchanged(root,before,reference,phase,lambda:dict(env,threads=2))
                check(phase)

    @unittest.skipUnless(hasattr(os,'major') and hasattr(os,'minor'),'POSIX device identity')
    def test_mapped_file_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/'file with space.so';p.write_bytes(b'original')
            identity=mapped_identity(p.stat())
            def line(path,ident):
                a,b,i=ident
                return f'1000-2000 r-xp 00000000 {a:x}:{b:x} {i} {path}'
            good=line(p,identity)
            observed=native_inventory_from_maps(good+'\n'+good)
            self.assertEqual(observed['files_sha256'],{str(p):digest_bytes(b'original')})
            self.assertEqual(observed['mapped_identities'],{str(p):list(identity)})
            self.assertEqual(observed['unresolved'],[])
            wrong=(identity[0],identity[1],identity[2]+1)
            for raw in (line(p,wrong),good+'\n'+line(p,wrong),
                        good+' (deleted)',line(p,(identity[0],identity[1],0)),
                        '1000-2000 r-xp 00000000 invalid 1 '+str(p)):
                got=native_inventory_from_maps(raw)
                self.assertFalse(got['files_sha256'])
                self.assertEqual(len(got['unresolved']),1)
            # Keep the original inode alive to guarantee distinct identity.
            with p.open('rb'):
                replacement=root/'replacement';replacement.write_bytes(b'original')
                replacement.replace(p)
                self.assertNotEqual(mapped_identity(p.stat()),identity)
                got=native_inventory_from_maps(good)
                self.assertEqual(got['unresolved'],[str(p)])
                self.assertFalse(got['files_sha256'])
            p.unlink()
            self.assertEqual(native_inventory_from_maps(good)['unresolved'],[str(p)])
            # Inject replacement between path stat and opening the descriptor.
            p.write_bytes(b'new original')
            good=line(p,mapped_identity(p.stat()))
            replacement=root/'replacement';replacement.write_bytes(b'new original')
            real_open=Path.open
            def replace_then_open(path,*args,**kwargs):
                replacement.replace(p)
                return real_open(path,*args,**kwargs)
            with patch.object(Path,'open',replace_then_open):
                got=native_inventory_from_maps(good)
            self.assertEqual(got['unresolved'],[str(p)])
            self.assertFalse(got['files_sha256'])

    def test_packed_pair(self):
        self.assertEqual(unpack(pack(b'report',b'manifest')),(b'report',b'manifest'))
        for value in (b'',b'\x00'*8,pack(b'',b'manifest'),pack(b'report',b'')):
            with self.assertRaises(ValueError):unpack(value)
        self.assertFalse(payload_valid(b'wrong',b'other'))

if __name__=='__main__':unittest.main()
