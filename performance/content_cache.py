"""Local validated content-addressed single-output cache.

This is storage infrastructure, not a report dependency-discovery engine.
The caller must supply the COMPLETE dependency closure and an independent
validator. SHA-256 verifies integrity, not provenance/authentication.
Use only a trusted local cache directory; do not restore PR-writable
entries in a privileged workflow. No evidence release authority.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import tempfile

VERSION='alba-content-cache-v1'
MAGIC=b'ALBACAS1'
MAX_HEADER=65536
MAX_PAYLOAD=256*1024*1024
HEX=re.compile(r'[0-9a-f]{64}')

def digest_bytes(data):
    return hashlib.sha256(data).hexdigest()

def file_sha256(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def scalar_text(value):
    # JSON escapes a non-BMP scalar as a surrogate pair. Reject literal
    # surrogate code points before encoding to avoid a key collision.
    if type(value) is not str:raise ValueError('expected Unicode string')
    try:value.encode('utf-8',errors='strict')
    except UnicodeEncodeError as exc:raise ValueError('non-scalar Unicode string') from exc

def canonical(value):
    check_settings(value)
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('ascii')

def strict_json(raw):
    def pairs(items):
        out={}
        for k,v in items:
            if k in out:raise ValueError('duplicate JSON key')
            out[k]=v
        return out
    def invalid(v):raise ValueError('nonfinite JSON constant')
    try:return json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid)
    except RecursionError as exc:raise ValueError('excessive JSON nesting') from exc

def hash_map(mapping):
    if type(mapping) is not dict or any(type(k) is not str or not k or type(v) is not str or HEX.fullmatch(v) is None for k,v in mapping.items()):
        raise ValueError('invalid dependency digest map')
    return mapping

def check_settings(value):
    # Strict JSON domain, no tuple/list or integer/string key aliasing.
    if type(value) is dict:
        for k,v in value.items():
            scalar_text(k)
            check_settings(v)
    elif type(value) is list:
        for v in value:check_settings(v)
    elif type(value) is str:scalar_text(value)
    elif value is None or type(value) in (bool,int):pass
    elif type(value) is float:
        import math
        if not math.isfinite(value):raise ValueError('nonfinite numerical setting')
    else:raise ValueError('invalid numerical setting type')

def cache_key(*,node,algorithm_version,output_schema,source_hashes,input_hashes,dependency_keys,environment_sha256,numerical_settings,as_of_utc):
    """Typed, versioned identity; no implicit dependencies or mtime keys.

    Date-sensitive nodes must supply their actual evaluation date. For
    explicitly date-independent nodes pass None. Dependency completeness is
    not inferred here; a later DAG must make that guarantee.
    """
    from datetime import date
    if any(type(x) is not str or not x for x in (node,algorithm_version,output_schema)):
        raise ValueError('invalid node identity')
    if type(environment_sha256) is not str or HEX.fullmatch(environment_sha256) is None:
        raise ValueError('invalid environment hash')
    if as_of_utc is not None:
        if type(as_of_utc) is not str or date.fromisoformat(as_of_utc).isoformat()!=as_of_utc:raise ValueError('invalid evaluation date')
    if type(numerical_settings) is not dict:raise ValueError('invalid numerical settings')
    check_settings(numerical_settings)
    if not source_hashes:raise ValueError('empty source closure')
    return digest_bytes(canonical(dict(version=VERSION,node=node,algorithm_version=algorithm_version,
        output_schema=output_schema,source_hashes=hash_map(source_hashes),input_hashes=hash_map(input_hashes),
        dependency_keys=hash_map(dependency_keys),environment_sha256=environment_sha256,
        numerical_settings=numerical_settings,as_of_utc=as_of_utc)))

def atomic_bytes(path,data):
    """Publish one complete file atomically on the same filesystem.

    Concurrent writers may replace a complete object, never expose a
    partially written object. Directory power-loss durability is not
    promised; a missing object after a crash is a normal cache miss.
    """
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='.alba-stage-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(name,path)
    finally:
        try:os.unlink(name)
        except FileNotFoundError:pass

class ContentCache:
    def __init__(self,root,max_payload=MAX_PAYLOAD):
        self.root=Path(root)
        if type(max_payload) is not int or not 0<max_payload<=MAX_PAYLOAD:raise ValueError('payload limit')
        self.max_payload=max_payload

    def path(self,key):
        if type(key) is not str or HEX.fullmatch(key) is None:raise ValueError('invalid content key')
        return self.root/key[:2]/(key+'.blob')

    def _read(self,key):
        with self.path(key).open('rb') as f:
            if f.read(len(MAGIC))!=MAGIC:raise ValueError('cache magic')
            size_raw=f.read(4)
            if len(size_raw)!=4:raise ValueError('cache header length')
            size=struct.unpack('>I',size_raw)[0]
            if not 0<size<=MAX_HEADER:raise ValueError('cache header size')
            raw=f.read(size)
            if len(raw)!=size:raise ValueError('truncated manifest')
            header=strict_json(raw)
            if type(header) is not dict or set(header)!={'version','key','payload_size','payload_sha256'} or header['version']!=VERSION or header['key']!=key:
                raise ValueError('cache manifest identity')
            n=header['payload_size'];sha=header['payload_sha256']
            if type(n) is not int or not 0<=n<=self.max_payload or type(sha) is not str or HEX.fullmatch(sha) is None:raise ValueError('cache payload metadata')
            payload=f.read(n+1)
            if len(payload)!=n or digest_bytes(payload)!=sha:raise ValueError('cache payload integrity')
            return payload

    @staticmethod
    def _valid(payload,validate):
        # Validator must explicitly accept, not merely return a truthy object.
        if validate(payload) is not True:raise ValueError('independent validation rejected payload')

    def _publish(self,key,payload):
        header=canonical(dict(version=VERSION,key=key,payload_size=len(payload),payload_sha256=digest_bytes(payload)))
        atomic_bytes(self.path(key),MAGIC+struct.pack('>I',len(header))+header+payload)

    def get_or_generate(self,key,generate,validate,*,reuse=True):
        """Return (validated bytes, event). Never return unchecked cache bytes.

        A corrupt/missing/rejected cached object is a miss; a generation
        or validation failure propagates. Cache publication is atomic.
        No reuse=False read or write, preserving full regeneration.
        Validators should be deterministic and raise ValueError on invalid
        contents; other exceptions propagate rather than masquerade as misses.
        """
        self.path(key)
        reason='disabled'
        if reuse:
            try:
                payload=self._read(key)
            except FileNotFoundError:reason='missing'
            except (OSError,ValueError):reason='invalid_or_unreadable'
            else:
                # A validator ValueError means semantic rejection. I/O,
                # recursion and other unexpected validator failures are
                # programming/environment errors, not cache read misses.
                try:self._valid(payload,validate)
                except ValueError:reason='invalid_or_unreadable'
                else:return payload,dict(key=key,status='hit',payload_sha256=digest_bytes(payload),payload_bytes=len(payload))
        payload=generate()
        if type(payload) is not bytes or len(payload)>self.max_payload:raise ValueError('generated payload type or size')
        self._valid(payload,validate)
        if reuse:self._publish(key,payload)
        return payload,dict(key=key,status='generated',reason=reason,payload_sha256=digest_bytes(payload),payload_bytes=len(payload))

    def materialize(self,path,payload):
        # Caller chooses output path, never a path read from cache metadata.
        if type(payload) is not bytes or len(payload)>self.max_payload:raise ValueError('invalid materialization')
        atomic_bytes(path,payload)
