"""Publication boundaries: isolated Git repository, no network or credentials."""
import importlib.util
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/publish_github.py'
spec = importlib.util.spec_from_file_location('publish_github', SCRIPT)
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


class PublicSyncTests(unittest.TestCase):
    def test_scoped_snapshot_preserves_index_and_excludes_ignored(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            subprocess.run(['git', 'init', str(root)], check=True, capture_output=True)
            (root / 'depi_flight_pipeline').mkdir()
            (root / '.gitignore').write_text('outputs/\n.env\n')
            (root / 'depi_flight_pipeline/source.py').write_text('print(1)')
            (root / 'unrelated.txt').write_text('other component')
            (root / 'start srvr.cmd').write_text('echo start')
            (root / 'shutdown srvr.cmd').write_text('echo stop')
            (root / 'depi_flight_pipeline/.env').write_text('secret')
            (root / 'depi_flight_pipeline/outputs').mkdir()
            (root / 'depi_flight_pipeline/outputs/local.json').write_text('private')
            before = sync.git(root, 'status', '--porcelain')
            self.assertEqual(set(sync.snapshot(root)), {'depi_flight_pipeline/source.py',
                                                       'start srvr.cmd', 'shutdown srvr.cmd'})
            self.assertEqual(before, sync.git(root, 'status', '--porcelain'))

    def test_archive_credentials_rejected(self):
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, 'w') as z:
            z.writestr('nested.txt', 'ghp_' + 'a' * 36)
        with self.assertRaisesRegex(ValueError, 'credential'):
            sync.check_file('docs/package.zip', archive.getvalue())

    def test_runtime_and_private_key_rejected_even_if_tracked(self):
        for path in ('depi_flight_pipeline/.env', 'depi_flight_pipeline/outputs/db.csv', 'secret.pem'):
            with self.assertRaises(ValueError):
                sync.check_file(path, b'example')

    def test_cloud_credentials_rejected_even_if_tracked(self):
        for path in ('depi_flight_pipeline/deployment/azure/azure.env',
                     'deployment/azure/demo_access.txt', 'azure_demo_connection.json'):
            with self.assertRaisesRegex(ValueError, 'Private cloud'):
                sync.check_file(path, b'private configuration')


if __name__ == '__main__':
    unittest.main()
