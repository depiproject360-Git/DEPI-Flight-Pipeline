"""Cold full/incremental backups of flight data, with verified offline reconstruction."""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile
import tempfile
import time
import uuid
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
FLIGHT = ROOT/'depi_flight_pipeline'
DEFAULT_STORE = ROOT/'.local-backups/flight_data'
VOLUMES = ['airflow-postgres', 'hdfs-namenode', 'hdfs-datanode', 'hive-metastore-data', 'kafka-data']
LOCAL = ['data', 'outputs/analytics', 'outputs/talend_build', 'outputs/weather_input',
         'outputs/local_desktop_paths.json', 'outputs/public_github_sync.json',
         'airflow/.env', 'booking_portal/.env']
CHUNK_SIZE = 4*1024*1024
DAG = 'hdfs_to_hive_batch_pipeline'


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode('utf-8')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe_path(name):
    path = PurePosixPath(name)
    if path.is_absolute() or '..' in path.parts or '\\' in name or ':' in name:
        raise ValueError(f'Unsafe backup path: {name}')
    return path.as_posix()


class Store:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root/'objects').mkdir(exist_ok=True)
        (self.root/'snapshots').mkdir(exist_ok=True)
        self.new_bytes = 0

    @contextlib.contextmanager
    def lock(self):
        path = self.root/'backup.lock'
        with path.open('x') as stream:
            stream.write(str(os.getpid()))
        try:
            yield
        finally:
            path.unlink()

    def put(self, data):
        checksum = digest(data)
        path = self.root/'objects'/checksum
        if path.exists():
            if digest(path.read_bytes()) != checksum:
                raise ValueError(f'Corrupt existing backup object: {checksum}')
        else:
            temporary = path.with_suffix('.tmp')
            temporary.write_bytes(data)
            os.replace(temporary, path)
            self.new_bytes += len(data)
        return checksum

    def chunks(self, stream):
        return [self.put(chunk) for chunk in iter(lambda: stream.read(CHUNK_SIZE), b'')]

    def get(self, checksum):
        if not re.fullmatch('[0-9a-f]{64}', checksum):
            raise ValueError('Invalid object checksum')
        data = (self.root/'objects'/checksum).read_bytes()
        if digest(data) != checksum:
            raise ValueError(f'Corrupt backup object: {checksum}')
        return data

    def latest(self):
        path = self.root/'LATEST'
        return path.read_text().strip() if path.exists() else None

    def load(self, snapshot, expected=None, seen=None):
        if not re.fullmatch('[0-9A-Za-z_]+', snapshot):
            raise ValueError('Invalid snapshot ID')
        seen = set() if seen is None else seen
        if snapshot in seen:
            raise ValueError('Backup chain cycle')
        seen.add(snapshot)
        path = self.root/'snapshots'/snapshot
        raw = (path/'manifest.json').read_bytes()
        checksum = digest(raw)
        if checksum != (path/'manifest.sha256').read_text().strip() or (expected and checksum != expected):
            raise ValueError('Corrupt backup manifest')
        manifest = json.loads(raw)
        if manifest['version'] != 1 or manifest['snapshot_id'] != snapshot:
            raise ValueError('Unsupported backup manifest')
        parent = manifest['parent']
        entries = self.load(parent['snapshot_id'], parent['sha256'], seen)[1] if parent else {}
        for key in manifest['deleted']:
            entries.pop(key, None)
        for key, entry in manifest['entries'].items():
            safe_path(key)
            entries[key] = entry
        return manifest, entries

    def verify(self, entries):
        checked = set()
        for entry in entries.values():
            size = 0
            for checksum in entry.get('chunks', []):
                if checksum not in checked:
                    self.get(checksum)
                    checked.add(checksum)
                size += (self.root/'objects'/checksum).stat().st_size
            if entry['kind'] == 'file' and size != entry['size']:
                raise ValueError('Backup file size mismatch')

    def save(self, mode, entries, metadata):
        parent_id = self.latest() if mode == 'incremental' else None
        if mode == 'incremental' and not parent_id:
            raise ValueError('Run full backup first')
        previous = self.load(parent_id)[1] if parent_id else {}
        if parent_id:
            self.verify(previous)
        snapshot = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')+'_'+uuid.uuid4().hex[:12]
        parent = None
        if parent_id:
            raw = (self.root/'snapshots'/parent_id/'manifest.json').read_bytes()
            parent = dict(snapshot_id=parent_id, sha256=digest(raw))
        manifest = dict(version=1, snapshot_id=snapshot, mode=mode, parent=parent,
                        created_utc=datetime.now(timezone.utc).isoformat(), metadata=metadata,
                        entries={k:v for k,v in entries.items() if previous.get(k) != v},
                        deleted=sorted(set(previous)-set(entries)), new_object_bytes=self.new_bytes)
        self.verify(entries)
        temporary = self.root/'snapshots'/('.in_progress_'+snapshot)
        temporary.mkdir()
        raw = encoded(manifest)
        (temporary/'manifest.json').write_bytes(raw)
        (temporary/'manifest.sha256').write_text(digest(raw), encoding='ascii')
        os.replace(temporary, self.root/'snapshots'/snapshot)
        self.verify(self.load(snapshot)[1])
        return snapshot, manifest

    def publish(self, snapshot):
        temporary = self.root/'LATEST.tmp'
        temporary.write_text(snapshot, encoding='ascii')
        os.replace(temporary, self.root/'LATEST')


def archive_entries(store, stream, prefix):
    entries = {}
    with tarfile.open(fileobj=stream, mode='r|') as archive:
        for member in archive:
            name = safe_path(member.name)
            if not (member.isfile() or member.isdir() or member.issym() or member.islnk()):
                raise ValueError(f'Unsupported volume entry: {name}')
            info = member.get_info()
            info['pax_headers'] = member.pax_headers
            info['type'] = member.type.decode('latin1')
            entry = dict(kind='file' if member.isfile() else 'tar_member', size=member.size, tar=info)
            if member.isfile():
                with archive.extractfile(member) as payload:
                    entry['chunks'] = store.chunks(payload)
            entries[prefix+'/'+name] = entry
    return entries


def local_entries(store, source):
    entries = {}
    for relative in LOCAL:
        path = source/relative
        if not path.exists():
            continue
        files = sorted(path.rglob('*')) if path.is_dir() else [path]
        for item in files:
            if item.is_symlink():
                raise ValueError(f'Local symlinks are unsupported: {item}')
            if not item.is_file():
                continue
            before = item.stat()
            with item.open('rb') as stream:
                entries['local/'+item.relative_to(source).as_posix()] = dict(
                    kind='file', size=before.st_size, chunks=store.chunks(stream))
            after = item.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise RuntimeError(f'Local data changed during backup: {item}')
    return entries


class ChunkReader:
    def __init__(self, store, chunks):
        self.store, self.chunks, self.buffer, self.position = store, iter(chunks), b'', 0

    def read(self, size):
        parts = []
        while size:
            if self.position == len(self.buffer):
                try:
                    self.buffer = self.store.get(next(self.chunks))
                    self.position = 0
                except StopIteration:
                    break
            count = min(size, len(self.buffer)-self.position)
            parts.append(self.buffer[self.position:self.position+count])
            self.position += count
            size -= count
        return b''.join(parts)


def reconstruct(store, snapshot, destination):
    destination = Path(destination).resolve()
    if destination.exists():
        raise ValueError('Restore destination must not exist; existing data is never overwritten')
    manifest, entries = store.load(snapshot)
    store.verify(entries)
    temporary = destination.with_name(destination.name+'.in_progress_'+uuid.uuid4().hex[:8])
    temporary.mkdir(parents=True)
    # Failed reconstruction stays explicitly marked in_progress for diagnosis.
    for volume in manifest['metadata']['volumes']:
        prefix = 'volumes/'+volume+'/'
        with tarfile.open(temporary/(volume+'.tar'), 'w') as archive:
            for key, entry in sorted(entries.items()):
                if not key.startswith(prefix):
                    continue
                info = dict(entry['tar'])
                info['type'] = info['type'].encode('latin1')
                member = tarfile.TarInfo()
                for name, value in info.items():
                    setattr(member, name, value)
                archive.addfile(member, ChunkReader(store, entry.get('chunks', [])) if member.isfile() else None)
    for key, entry in entries.items():
        if key.startswith('local/'):
            target = temporary/'local_files'/safe_path(key[len('local/'):])
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as output:
                for checksum in entry['chunks']:
                    output.write(store.get(checksum))
    (temporary/'backup_manifest.json').write_bytes(encoded(manifest))
    os.replace(temporary, destination)


def docker_path():
    found = shutil.which('docker')
    if found:
        return found
    candidate = Path(os.environ.get('LOCALAPPDATA', ''))/'Programs/DockerDesktop/resources/bin/docker.exe'
    if candidate.exists():
        return str(candidate)
    raise RuntimeError('Docker CLI unavailable. Start Docker Desktop first.')


class FlightDocker:
    def __init__(self):
        self.docker = docker_path()

    def compose(self, *args):
        return subprocess.run([self.docker, 'compose', *args], cwd=FLIGHT/'airflow',
                              check=True, capture_output=True, text=True).stdout.strip()

    def active_runs(self):
        return int(self.compose('exec', '-T', 'postgres', 'psql', '-U', 'airflow', '-d', 'airflow', '-qAt', '-c',
            f"SELECT count(*) FROM dag_run WHERE dag_id='{DAG}' AND state IN ('running','queued');"))

    def capture_volume(self, store, suffix):
        volume = 'depi-flight-pipeline_'+suffix
        args = [self.docker, 'run', '--rm', '--pull=never', '--network=none', '--mount',
                f'type=volume,src={volume},dst=/source,readonly', '--entrypoint', 'tar',
                'postgres:14', '-cf', '-', '-C', '/source', '.']
        with tempfile.TemporaryFile() as errors, subprocess.Popen(args, stdout=subprocess.PIPE, stderr=errors) as process:
            try:
                entries = archive_entries(store, process.stdout, 'volumes/'+suffix)
                while process.stdout.read(1024*1024):
                    pass
                process.stdout.close()
                code = process.wait()
                errors.seek(0)
                error = errors.read().decode(errors='replace')
                if code != 0:
                    raise RuntimeError(f'Volume capture failed: {suffix}: {error}')
                return entries
            except BaseException:
                process.kill()
                process.wait()
                raise


def backup(store, mode, docker, timeout=3600):
    if timeout < 0:
        raise ValueError('Wait timeout must be non-negative')
    for relative in LOCAL:
        if store.root.is_relative_to((FLIGHT/relative).resolve()):
            raise ValueError('Backup store must be outside the captured source paths')
    store.new_bytes = 0
    if mode == 'incremental' and not store.latest():
        raise ValueError('Run full backup first')
    if mode == 'incremental' and store.latest():
        store.verify(store.load(store.latest())[1])
    running = docker.compose('ps', '--services', '--status', 'running').splitlines()
    if 'postgres' not in running:
        raise RuntimeError('PostgreSQL must be running and healthy before backup')
    deadline = time.monotonic()+timeout
    while docker.active_runs():
        if time.monotonic() >= deadline:
            raise TimeoutError('Analytics still active; no services stopped and no backup committed')
        print('Waiting for running/queued analytics to finish...', flush=True)
        time.sleep(5)
    # Capture current state after waiting; include services currently restarting.
    running = list(dict.fromkeys(docker.compose('ps', '--services', '--status', 'running').splitlines() +
                                 docker.compose('ps', '--services', '--status', 'restarting').splitlines()))
    try:
        if 'airflow-scheduler' in running:
            docker.compose('stop', '--timeout', '60', 'airflow-scheduler')
        if docker.active_runs():
            raise RuntimeError('Analytics started during maintenance entry; retry backup after it finishes')
        # Inspect first: a missing volume must never silently become an empty Docker volume.
        for suffix in VOLUMES:
            subprocess.run([docker.docker, 'volume', 'inspect', 'depi-flight-pipeline_'+suffix],
                           check=True, stdout=subprocess.DEVNULL)
        docker.compose('stop', '--timeout', '60')
        entries = {}
        for suffix in VOLUMES:
            print('Reading volume:', suffix, flush=True)
            entries.update(docker.capture_volume(store, suffix))
        entries.update(local_entries(store, FLIGHT))
        snapshot, manifest = store.save(mode, entries, dict(volumes=VOLUMES, originally_running=running,
            scope='Cold Docker business volumes and local data/exports/settings; excludes source, tools and images'))
    finally:
        # Resume exactly the services that were running, even when capture fails.
        docker.compose('start', *running)
    # A service-resume failure must not advance LATEST or print PASS.
    store.publish(snapshot)
    print(f'PASS backup: {snapshot}; mode={mode}; changed_entries={len(manifest["entries"])}; '
          f'deleted={len(manifest["deleted"])}; new_object_bytes={manifest["new_object_bytes"]}', flush=True)
    return snapshot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--store', type=Path, default=DEFAULT_STORE)
    commands = parser.add_subparsers(dest='command', required=True)
    create = commands.add_parser('backup')
    create.add_argument('--mode', choices=['full','incremental'], required=True)
    create.add_argument('--wait-seconds', type=int, default=3600)
    for name in ('verify', 'restore'):
        command = commands.add_parser(name)
        command.add_argument('--snapshot', default='latest')
        if name == 'restore':
            command.add_argument('--destination', type=Path, required=True)
    args = parser.parse_args()
    resolved_store = args.store.resolve()
    if resolved_store.is_relative_to(ROOT) and not resolved_store.is_relative_to(ROOT/'.local-backups'):
        parser.error('Stores inside this repository must be under .local-backups to keep private data out of Git')
    store = Store(args.store)
    with store.lock():
        if args.command == 'backup':
            backup(store, args.mode, FlightDocker(), args.wait_seconds)
        else:
            snapshot = store.latest() if args.snapshot == 'latest' else args.snapshot
            if not snapshot:
                raise ValueError('No completed backup')
            if args.command == 'verify':
                store.verify(store.load(snapshot)[1])
                print('PASS backup integrity:', snapshot)
            else:
                reconstruct(store, snapshot, args.destination)
                print('PASS reconstructed backup:', args.destination)


if __name__ == '__main__':
    main()
