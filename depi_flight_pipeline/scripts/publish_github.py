"""Publish a source-only flight snapshot to a separate public Git repository.

Uses an isolated checkout; never stages, commits or changes the source repository.
Credentials stay in Git Credential Manager / GitHub CLI, outside this script.
"""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[2]
GIT_ENV = {}
PATTERNS = [
    rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',
    rb'gh[pousr]_[A-Za-z0-9]{30,}', rb'github_pat_[A-Za-z0-9_]{40,}',
    rb'AKIA[0-9A-Z]{16}', rb'AIza[0-9A-Za-z_-]{35}',
    rb'xox[baprs]-[0-9A-Za-z-]{20,}',
]


def git(directory, *args):
    result = subprocess.run(['git', '-C', str(directory), *args], capture_output=True,
                            env=dict(os.environ, GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='Never', **GIT_ENV),
                            timeout=180)
    if result.returncode:
        raise RuntimeError(f'git {args[0]} failed: {result.stderr.decode(errors="replace")}')
    return result.stdout


def check_file(name, data, depth=0):
    parts = Path(name).parts
    if Path(name).name.lower() in ('azure.env', 'demo_access.txt', 'azure_demo_connection.json'):
        raise ValueError(f'Private cloud configuration rejected: {name}')
    if any(p.lower() in ('.env', '.venv', 'outputs', 'logs', '.git', '__pycache__')
           or p.lower().startswith('.env.') for p in parts):
        raise ValueError(f'Private/runtime path rejected: {name}')
    if Path(name).suffix.lower() in ('.pem', '.key', '.pfx', '.p12'):
        raise ValueError(f'Credential file rejected: {name}')
    if len(data) > 90 * 1024 * 1024:
        raise ValueError(f'File exceeds publication size limit: {name}')
    if any(re.search(pattern, data) for pattern in PATTERNS):
        raise ValueError(f'Possible credential rejected (value withheld): {name}')
    if zipfile.is_zipfile(io.BytesIO(data)):
        if depth >= 4:
            raise ValueError(f'Archive nesting limit: {name}')
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if sum(item.file_size for item in archive.infolist()) > 250 * 1024 * 1024:
                raise ValueError(f'Archive unpacked size limit: {name}')
            for item in archive.infolist():
                if not item.is_dir():
                    check_file(item.filename, archive.read(item), depth + 1)


def snapshot(root):
    names = git(root, 'ls-files', '--cached', '--others', '--exclude-standard', '-z',
                '--', 'depi_flight_pipeline', 'open_rahhal_project.cmd',
                'start srvr.cmd', 'shutdown srvr.cmd').decode().split('\0')
    files = {}
    for name in sorted(set(filter(None, names))):
        path = root / name
        if not path.exists():  # Preserve source deletions in the published snapshot.
            continue
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError(f'External file rejected: {name}')
        before = path.stat()
        data = path.read_bytes()
        after = path.stat()
        if (before.st_mtime_ns, before.st_size) != (after.st_mtime_ns, after.st_size):
            raise RuntimeError(f'File changed while reading; retry later: {name}')
        check_file(name, data)
        files[name] = data
    return files


@contextmanager
def locked(path):
    with path.open('a+b') as handle:
        handle.seek(0); handle.write(b'0'); handle.flush(); handle.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            if os.name == 'nt':
                handle.seek(0); msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def publish(root, config, scan_only=False):
    files = snapshot(root)
    print(f'PASS: scanned {len(files)} source files (including archive contents).', flush=True)
    if scan_only:
        return {'status': 'scan_pass', 'files': len(files)}
    remote = config['remote']
    if not re.fullmatch(r'https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\.git', remote):
        raise ValueError('Expected a credential-free GitHub HTTPS remote.')
    target = root / 'depi_flight_pipeline/outputs/github_publish'
    gh = config.get('gh_exe') or shutil.which('gh')
    if not gh:
        raise ValueError('GitHub CLI is required.')
    token = subprocess.run([gh, 'auth', 'token', '--hostname', 'github.com', '--user', config['github_user']], capture_output=True, timeout=30)
    if token.returncode:
        raise RuntimeError('The configured GitHub account is not signed in to GitHub CLI.')
    GIT_ENV.update(GH_TOKEN=token.stdout.decode().strip(),
                   GIT_CONFIG_COUNT='2', GIT_CONFIG_KEY_0='credential.helper', GIT_CONFIG_VALUE_0='',
                   GIT_CONFIG_KEY_1='credential.helper',
                   GIT_CONFIG_VALUE_1='!"' + str(gh).replace('\\', '/') + '" auth git-credential')
    target.parent.mkdir(parents=True, exist_ok=True)
    with locked(target.parent / 'github_publish.lock'):
        if not target.exists():
            git(root, 'clone', '--', remote, str(target))
        if git(target, 'remote', 'get-url', 'origin').decode().strip() != remote:
            raise ValueError('Publication checkout remote mismatch.')
        if git(target, 'status', '--porcelain').strip():
            raise ValueError('Publication checkout has unfinished changes; inspect it before retrying.')
        git(target, 'fetch', '--no-tags', 'origin')
        has_head = subprocess.run(['git', '-C', str(target), 'rev-parse', '--verify', 'HEAD'],
                                  capture_output=True).returncode == 0
        if has_head:
            if git(target, 'branch', '--show-current').decode().strip() != 'main':
                raise ValueError('Publication checkout must be on main.')
            if git(target, 'ls-remote', '--heads', 'origin', 'refs/heads/main').strip():
                git(target, 'merge', '--ff-only', 'origin/main')
        else:
            git(target, 'symbolic-ref', 'HEAD', 'refs/heads/main')
        files['README.md'] = (root / 'depi_flight_pipeline/scripts/public_readme.md').read_bytes()
        files['.gitignore'] = b'outputs/\n.venv/\n.env\n.env.*\n__pycache__/\n*.py[cod]\n**/.pbi/cache.abf\n**/.pbi/localSettings.json\ndeployment/azure/azure.env\n**/azure.env\n**/demo_access.txt\n.local-validation/\n.local-backups/\n'
        # Only previously published source paths are removed; preserve .git.
        for name in git(target, 'ls-files', '-z').decode().split('\0'):
            if name and name not in files:
                (target / name).unlink(missing_ok=True)
        for name, data in files.items():
            destination = target / name
            if destination.is_symlink() or not destination.resolve().is_relative_to(target.resolve()):
                raise ValueError(f'Unsafe publication path: {name}')
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
        git(target, 'add', '--all')
        git(target, 'diff', '--cached', '--check')
        if git(target, 'diff', '--cached', '--name-only').strip():
            git(target, '-c', 'user.name=' + config['author_name'], '-c', 'user.email=' + config['author_email'],
                'commit', '-m', 'Sync flight project source ' + datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC'))
        git(target, 'push', 'origin', 'HEAD:refs/heads/main')
        sha = git(target, 'rev-parse', 'HEAD').decode().strip()
        if git(target, 'ls-remote', 'origin', 'refs/heads/main').decode().split()[0] != sha:
            raise RuntimeError('Remote changed after push; retry synchronization.')
        return {'status': 'success', 'files': len(files), 'commit': sha, 'remote': remote}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--scan-only', action='store_true')
    args = parser.parse_args()
    folder = ROOT / 'depi_flight_pipeline/outputs'
    folder.mkdir(parents=True, exist_ok=True)
    config_path = folder / 'public_github_sync.json'
    status = {'started_at': datetime.now(timezone.utc).isoformat()}
    try:
        config = {} if args.scan_only else json.loads(config_path.read_text(encoding='utf-8-sig'))
        status.update(publish(ROOT, config, args.scan_only))
    except Exception as error:
        status.update(status='failed', error=str(error))
        raise
    finally:
        status['finished_at'] = datetime.now(timezone.utc).isoformat()
        (folder / 'public_github_sync_status.json').write_text(json.dumps(status, indent=2), encoding='utf-8')
        print(json.dumps(status), flush=True)


if __name__ == '__main__':
    main()
