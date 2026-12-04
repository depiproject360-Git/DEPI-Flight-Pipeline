"""Isolated backup-chain and maintenance tests; never touches Docker volumes."""
import importlib.util
import io
import os
from pathlib import Path
import tarfile
import tempfile
import unittest
import uuid
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('flight_backup', Path(__file__).resolve().parents[1]/'scripts/backup_flight_data.py')
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)


def archive(files):
    result = io.BytesIO()
    with tarfile.open(fileobj=result, mode='w') as output:
        root = tarfile.TarInfo('.')
        root.type = tarfile.DIRTYPE
        root.mode = 0o700
        output.addfile(root)
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.uid, info.gid, info.mode, info.mtime = 999, 999, 0o600, 1234
            output.addfile(info, io.BytesIO(data))
        link = tarfile.TarInfo('link')
        link.type, link.linkname = tarfile.SYMTYPE, 'db'
        output.addfile(link)
    result.seek(0)
    return result


class FakeDocker:
    docker = 'isolated-test-docker'

    def __init__(self, fail=False, race=False):
        self.calls, self.fail = [], fail
        self.counts = iter([0, 1] if race else [1, 0, 0])

    def compose(self, *args):
        self.calls.append(args)
        return 'postgres\nairflow-scheduler\n' if args[0] == 'ps' else ''

    def active_runs(self):
        return next(self.counts)

    def capture_volume(self, store, suffix):
        if self.fail:
            raise RuntimeError('synthetic capture failure')
        return b.archive_entries(store, archive({'db': b'database'}), 'volumes/'+suffix)


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.store = b.Store(self.root/'backups')
        self.metadata = dict(volumes=['test'])

    def tearDown(self):
        self.temp.cleanup()

    def save(self, mode, files):
        self.store.new_bytes = 0
        entries = b.archive_entries(self.store, archive(files), 'volumes/test')
        snapshot, manifest = self.store.save(mode, entries, self.metadata)
        self.store.publish(snapshot)
        return snapshot, manifest

    def test_full_incremental_changed_chunks_deletes_and_roundtrip(self):
        with patch.object(b, 'CHUNK_SIZE', 4):
            full, _ = self.save('full', {'db': b'AAAABBBB', 'removed': b'gone'})
            incremental, change = self.save('incremental', {'db': b'AAAACCCC', 'new': b'new'})
            self.assertEqual(change['new_object_bytes'], 7)
            self.assertIn('volumes/test/removed', change['deleted'])
            unchanged, no_change = self.save('incremental', {'db': b'AAAACCCC', 'new': b'new'})
            self.assertEqual(no_change['new_object_bytes'], 0)
            self.assertEqual(no_change['entries'], {})
            for snapshot, expected in [(full, b'AAAABBBB'), (incremental, b'AAAACCCC'), (unchanged, b'AAAACCCC')]:
                target = self.root/snapshot
                b.reconstruct(self.store, snapshot, target)
                with tarfile.open(target/'test.tar') as restored:
                    self.assertEqual(restored.extractfile('db').read(), expected)
                    self.assertEqual(restored.getmember('db').mode, 0o600)
                    self.assertEqual(restored.getmember('db').uid, 999)
                    self.assertEqual(restored.getmember('link').linkname, 'db')
                    if snapshot != full:
                        self.assertNotIn('removed', restored.getnames())
                with self.assertRaisesRegex(ValueError, 'must not exist'):
                    b.reconstruct(self.store, snapshot, target)

    def test_missing_corrupt_object_and_manifest_are_rejected(self):
        snapshot, _ = self.save('full', {'db': b'payload'})
        entries = self.store.load(snapshot)[1]
        checksum = entries['volumes/test/db']['chunks'][0]
        obj = self.store.root/'objects'/checksum
        obj.write_bytes(b'corrupt')
        with self.assertRaisesRegex(ValueError, 'Corrupt backup object'):
            self.store.verify(entries)
        obj.unlink()
        with self.assertRaises(FileNotFoundError):
            self.store.verify(entries)
        manifest = self.store.root/'snapshots'/snapshot/'manifest.json'
        manifest.write_text('{}')
        with self.assertRaisesRegex(ValueError, 'Corrupt backup manifest'):
            self.store.load(snapshot)

    def test_parent_required_and_latest_does_not_advance_on_failure(self):
        with self.assertRaisesRegex(ValueError, 'full backup first'):
            self.store.save('incremental', {}, self.metadata)
        first, _ = self.save('full', {'db': b'one'})
        candidate, _ = self.store.save('incremental', self.store.load(first)[1], self.metadata)
        self.assertEqual(self.store.latest(), first)
        # The candidate only becomes the next base after explicit successful publication.
        self.store.publish(candidate)
        parent = self.store.root/'snapshots'/first/'manifest.json'
        parent.write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'Corrupt backup manifest'):
            self.store.load(candidate)

    def test_local_files_and_unsafe_paths(self):
        data = self.root/'source/data'
        data.mkdir(parents=True)
        (data/'sample.csv').write_bytes(b'a,b\n1,2\n')
        entries = b.local_entries(self.store, self.root/'source')
        snapshot, _ = self.store.save('full', entries, dict(volumes=[]))
        b.reconstruct(self.store, snapshot, self.root/'restored')
        self.assertEqual((self.root/'restored/local_files/data/sample.csv').read_bytes(), b'a,b\n1,2\n')
        for path in ['../escape', '/absolute', 'C:/drive', 'x\\y']:
            with self.assertRaises(ValueError):
                b.safe_path(path)
        with self.store.lock():
            with self.assertRaises(FileExistsError):
                with self.store.lock():
                    pass
        self.assertFalse((self.store.root/'backup.lock').exists())

    def test_wait_capture_failure_and_race_resume_only_original_services(self):
        for failure, race in [(False,False), (True,False), (False,True)]:
            docker = FakeDocker(failure, race)
            old_latest = self.store.latest()
            with patch.object(b.subprocess, 'run'), patch.object(b, 'local_entries', return_value={}), patch.object(b.time, 'sleep') as sleep:
                if failure or race:
                    with self.assertRaises(RuntimeError):
                        b.backup(self.store, 'full', docker)
                    self.assertEqual(self.store.latest(), old_latest)
                else:
                    b.backup(self.store, 'full', docker)
                    sleep.assert_called_once_with(5)
            self.assertEqual(docker.calls[-1], ('start','postgres','airflow-scheduler'))

    def test_busy_timeout_stops_nothing(self):
        docker = FakeDocker()
        with self.assertRaises(TimeoutError):
            b.backup(self.store, 'full', docker, timeout=0)
        self.assertEqual([call[0] for call in docker.calls], ['ps'])
        self.assertIsNone(self.store.latest())

    def test_resume_failure_does_not_publish_candidate(self):
        docker = FakeDocker()
        original = docker.compose
        def compose(*args):
            if args[0] == 'start':
                raise RuntimeError('synthetic resume failure')
            return original(*args)
        docker.compose = compose
        with patch.object(b.subprocess, 'run'), patch.object(b, 'local_entries', return_value={}), patch.object(b.time, 'sleep'):
            with self.assertRaisesRegex(RuntimeError, 'resume failure'):
                b.backup(self.store, 'full', docker)
        self.assertIsNone(self.store.latest())
        self.assertEqual(len(list((self.store.root/'snapshots').iterdir())), 1)

    @unittest.skipUnless(os.environ.get('FLIGHT_BACKUP_DOCKER_TEST') == '1', 'Set FLIGHT_BACKUP_DOCKER_TEST=1 for a real isolated Docker volume roundtrip')
    def test_real_docker_tar_capture_and_restore(self):
        docker = b.FlightDocker()
        suffix = 'test_backup_'+uuid.uuid4().hex
        volume = 'depi-flight-pipeline_'+suffix
        b.subprocess.run([docker.docker, 'volume', 'create', volume], check=True, capture_output=True)
        try:
            def write(payload):
                b.subprocess.run([docker.docker, 'run', '--rm', '--pull=never', '--network=none', '-i',
                    '--mount', f'type=volume,src={volume},dst=/source', '--entrypoint', 'sh',
                    'postgres:14', '-c', 'cat > /source/db'], input=payload, check=True)
            for mode, payload in [('full', b'A'*b.CHUNK_SIZE+b'B'*b.CHUNK_SIZE),
                                  ('incremental', b'A'*b.CHUNK_SIZE+b'C'*b.CHUNK_SIZE)]:
                write(payload)
                self.store.new_bytes = 0
                entries = docker.capture_volume(self.store, suffix)
                snapshot, manifest = self.store.save(mode, entries, dict(volumes=[suffix]))
                self.store.publish(snapshot)
                if mode == 'incremental':
                    self.assertEqual(manifest['new_object_bytes'], b.CHUNK_SIZE)
                target = self.root/snapshot
                b.reconstruct(self.store, snapshot, target)
                with tarfile.open(target/(suffix+'.tar')) as restored:
                    names = [name for name in restored.getnames() if name.rstrip('/').endswith('db')]
                    self.assertEqual(restored.extractfile(names[0]).read(), payload)
        finally:
            # Exactly the UUID volume created above; never a business volume.
            b.subprocess.run([docker.docker, 'volume', 'rm', volume], check=True, capture_output=True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
