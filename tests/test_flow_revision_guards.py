"""Execution snapshots can be pinned without importing changed user code."""
import hashlib
from pathlib import Path
import unittest

from _support import workspace
from weavem.flows import FlowError, load_local_flow


class FlowRevisionGuardTests(unittest.TestCase):
    def test_expected_hashes_pin_the_source_and_metadata_bytes_used(self):
        with workspace() as directory:
            root = Path(directory)
            (root / 'weavem.toml').write_text('[weavem]\nflow_paths=["pipelines"]\n')
            (root / 'pipelines').mkdir()
            metadata = root / 'pipelines' / 'example.toml'
            source = root / 'pipelines' / 'implementation.py'
            metadata.write_text('[flow]\nflow_id="revision.example"\nversion="1.0.0"\n'
                                'source="implementation.py"\nexport="example"\ntasks=[]\n')
            source.write_text('from weavem import flow\n@flow\ndef example(): return 7\n')
            pins = {'expected_source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
                    'expected_metadata_sha256': hashlib.sha256(metadata.read_bytes()).hexdigest()}
            self.assertEqual(7, load_local_flow('example', project=root, **pins).fn())
            source.write_text('raise RuntimeError("changed source must not be imported")\n')
            with self.assertRaisesRegex(FlowError, 'source changed'):
                load_local_flow('example', project=root, **pins)
            metadata.write_text(metadata.read_text().replace('1.0.0', '1.0.1'))
            with self.assertRaisesRegex(FlowError, 'metadata changed'):
                load_local_flow('example', project=root, **pins)


if __name__ == '__main__':
    unittest.main()
