"""Verify publication names and fail-closed behavior without regenerating reports."""
import tempfile
import unittest
from pathlib import Path
from verify_evidence import DERIVED_OUTPUTS,publish_derived

class EvidencePublicationTests(unittest.TestCase):
    def test_complete_publication_and_missing_source(self):
        expected={
            'retention':'cad_elbow_retention','abutment':'cad_elbow_abutment',
            'relief':'cad_adapter_relief','external':'cad_elbow_external',
            'drive':'cad_elbow_drive_interfaces','web':'cad_elbow_web_relocation',
            'torque':'cad_elbow_torque_interfaces','distal':'cad_elbow_distal_loads',
            'tension':'cad_elbow_tension_sensitivity','reactions':'cad_elbow_bearing_reactions',
            'drag':'cad_remote_inertia_drag','common':'cad_remote_common_envelope'}
        self.assertEqual(DERIVED_OUTPUTS,expected)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/'source';dest=root/'dest'
            source.mkdir();dest.mkdir()
            expected_files={}
            for label,name in expected.items():
                for suffix,out in (('.json','.json'),('-manifest.json','_manifest.json')):
                    data=(label+suffix+' verified bytes\n').encode()
                    (source/f'{label}-tracked{suffix}').write_bytes(data)
                    (source/f'{label}-regenerated{suffix}').write_bytes(b'not used')
                    expected_files[name+out]=data
            missing=source/'common-tracked-manifest.json';data=missing.read_bytes();missing.unlink()
            with self.assertRaisesRegex(ValueError,'incomplete'):publish_derived(source,dest)
            self.assertEqual(list(dest.iterdir()),[])
            missing.write_bytes(data)
            publish_derived(source,dest)
            self.assertEqual({p.name:p.read_bytes() for p in dest.iterdir()},expected_files)
            self.assertEqual(len(expected_files),24)

if __name__=='__main__':unittest.main()
