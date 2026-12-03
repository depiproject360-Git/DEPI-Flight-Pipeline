"""Verified cold backup of the configured local flight stack (private, not Git).

Run only after analytics jobs finish. Stops the stack, archives five persistent
business volumes, copies local configuration/exports, then resumes in finally.
Installed tools/images and rebuildable Hive client jars are not archived.
"""
import hashlib
import gzip
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
FLIGHT = ROOT / 'depi_flight_pipeline'
COMPOSE = FLIGHT / 'airflow'
DEST = ROOT / '.local-backups' / 'flight_global_20261203' / 'runtime'
VOLUMES = ['airflow-postgres', 'hdfs-namenode', 'hdfs-datanode',
           'hive-metastore-data', 'kafka-data']


def run(*args, **kwargs):
    return subprocess.run(args, cwd=COMPOSE, check=True, **kwargs)


def main():
    if DEST.exists():
        raise RuntimeError('Backup target already exists; preserve it and select a new destination.')
    if shutil.disk_usage(ROOT).free < 1.5 * 1024**3:
        raise RuntimeError('At least 1.5 GiB free is required before this backup.')
    # Refuse to stop a running analytics task.
    result = run('docker', 'compose', 'exec', '-T', 'postgres', 'psql', '-U', 'airflow',
                 '-d', 'airflow', '-qAt', '-c',
                 "SELECT count(*) FROM dag_run WHERE dag_id='hdfs_to_hive_batch_pipeline' AND state='running';",
                 capture_output=True, text=True)
    if result.stdout.strip() != '0':
        raise RuntimeError('Wait for the active analytics DAG to finish first.')
    for suffix in VOLUMES:
        run('docker', 'volume', 'inspect', 'depi-flight-pipeline_' + suffix,
            stdout=subprocess.DEVNULL)
    DEST.mkdir(parents=True)
    manifest = {'created_utc': datetime.now(timezone.utc).isoformat(),
                'scope': 'Five cold Docker volumes, analytics, Talend export, private local settings',
                'files': {}, 'status': 'in_progress'}
    try:
        run('docker', 'compose', 'stop', '--timeout', '60')
        for suffix in VOLUMES:
            volume = 'depi-flight-pipeline_' + suffix
            path = DEST / (suffix + '.tar.gz')
            with path.open('xb') as output:
                run('docker', 'run', '--rm', '--pull=never', '--network=none',
                    '--mount', f'type=volume,src={volume},dst=/source,readonly',
                    '--entrypoint', 'tar', 'postgres:14', '-czf', '-', '-C', '/source', '.',
                    stdout=output)
            with gzip.open(path, 'rb') as compressed:
                while compressed.read(1024 * 1024):
                    pass
            # Read every archived payload and validate tar structure.
            with tarfile.open(path, 'r|gz') as archive:
                for member in archive:
                    if member.isfile():
                        payload = archive.extractfile(member)
                        while payload.read(1024 * 1024):
                            pass
            print('Verified', path.name, path.stat().st_size, flush=True)
        local = DEST / 'local_files'
        for relative in ['outputs/analytics', 'outputs/talend_build', 'outputs/weather_input',
                         'outputs/local_desktop_paths.json', 'outputs/public_github_sync.json',
                         'airflow/.env', 'booking_portal/.env']:
            source = FLIGHT / relative
            if not source.exists():
                continue
            target = local / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            if source.is_dir():
                shutil.copytree(source, target)
            else:
                shutil.copy2(source, target)
        for path in DEST.rglob('*'):
            if path.is_file():
                checksum = hashlib.sha256()
                with path.open('rb') as source:
                    for chunk in iter(lambda: source.read(1024 * 1024), b''):
                        checksum.update(chunk)
                manifest['files'][path.relative_to(DEST).as_posix()] = {
                    'bytes': path.stat().st_size, 'sha256': checksum.hexdigest()}
        manifest['status'] = 'PASS'
    finally:
        try:
            (DEST / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        finally:
            run('powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass',
                '-File', str(FLIGHT / 'scripts/resume_flight_project.ps1'))
    print('PASS: cold backup verified:', DEST, flush=True)


if __name__ == '__main__':
    main()
