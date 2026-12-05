#!/usr/bin/env python3
"""PVE: archive, verify, then remove explicitly selected obsolete blog trees."""
import argparse
from contextlib import ExitStack, contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile

RETENTION = Path('/vault/shared/retention/ssd-cleanup-20261205')
TARGETS = {
    'staging-builds': (114, '/var/lib/dothomelab-staging/blog'),
    'staging-static': (114, '/srv/appdata/docker/staging/blog/static-site'),
    'staging-releases': (114, '/srv/appdata/docker/staging/blog/releases'),
    'production-builds': (115, '/var/lib/dothomelab-production/blog'),
    'production-releases': (115, '/srv/appdata/docker/production/blog/releases'),
}


def run(*args, **kwargs):
    return subprocess.run(args, check=True, text=True, capture_output=True, timeout=120, **kwargs).stdout.strip()


def canonical(path):
    path = Path(path).absolute()
    if path != path.resolve():
        raise ValueError('Refuse a symlink/noncanonical path: ' + str(path))
    return path


def overlaps(first, second):
    return first.is_relative_to(second) or second.is_relative_to(first)


def source_for(name):
    guest, inside = TARGETS[name]
    path = Path(inside)
    if not inside.startswith('/srv/appdata/docker/'):
        path = Path(f'/rpool/data/subvol-{guest}-disk-0') / path.relative_to('/')
    return canonical(path)


def mountpoints():
    return [Path(re.sub(r'\\([0-7]{3})', lambda m: chr(int(m[1], 8)), line.split()[4]))
            for line in Path('/proc/self/mountinfo').read_text().splitlines()]


def check_source(path):
    canonical(path)
    if not path.is_dir() or any(mount.is_relative_to(path) for mount in mountpoints()):
        raise ValueError('Expected a directory without a mount at/below the selected tree')


def fingerprint(path):
    """Metadata mutation guard; full file bytes are checked separately by GNU tar."""
    check_source(path)
    digest = hashlib.sha256()
    device = path.stat().st_dev
    count = logical = allocated = 0
    seen = set()
    for base, directories, files in os.walk(path, followlinks=False):
        directories.sort()
        files.sort()
        for item in [Path(base), *(Path(base) / name for name in files),
                     *(Path(base) / name for name in directories if (Path(base) / name).is_symlink())]:
            info = item.lstat()
            if info.st_dev != device or not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode)):
                raise ValueError('Refuse a filesystem boundary or special file')
            link = os.readlink(item) if stat.S_ISLNK(info.st_mode) else None
            if link is not None and not item.resolve().is_relative_to(path):
                raise ValueError('Refuse a symlink escaping the selected tree')
            attrs = [(name, hashlib.sha256(os.getxattr(item, name, follow_symlinks=False)).hexdigest())
                     for name in sorted(os.listxattr(item, follow_symlinks=False))]
            row = [str(item.relative_to(path)), info.st_dev, info.st_ino, info.st_mode, info.st_uid,
                   info.st_gid, info.st_size, info.st_mtime_ns, info.st_ctime_ns, link, attrs]
            digest.update(json.dumps(row, ensure_ascii=True).encode() + b'\n')
            count += 1
            identity = (info.st_dev, info.st_ino)
            if identity not in seen:
                seen.add(identity)
                allocated += info.st_blocks * 512
                if stat.S_ISREG(info.st_mode):
                    logical += info.st_size
    return {'sha256': digest.hexdigest(), 'entries': count, 'logicalBytes': logical, 'allocatedBytes': allocated}


def native_releases(root, cache):
    result = {}
    for name in ('current', 'previous'):
        value = json.loads((root / (name + '.json')).read_text())
        release, commit = value.get('release', ''), value.get('commit', '')
        if (value.get('native') is not True or not re.fullmatch(r'[0-9]+-[0-9a-f]{12}', release)
                or not re.fullmatch(r'[0-9a-f]{40}', commit)):
            raise ValueError('Both retained blog releases must be native')
        site = canonical(cache / 'site' / release)
        if not (site / 'client/index.html').is_file():
            raise ValueError('Retained native site is incomplete')
        result[name] = {'release': release, 'commit': commit}
    for commit in {value['commit'] for value in result.values()}:
        run('git', '--git-dir', str(cache / 'repository.git'), 'fsck', '--connectivity-only',
            '--no-reflogs', '--no-dangling', commit)
    if (cache / 'site/current').resolve() != cache / 'site' / result['current']['release']:
        raise ValueError('Native serving pointer disagrees with current metadata')
    return result


def guest_probe(environment, targets):
    """Runs through pct exec; emits only selected public release identities."""
    root = Path('/srv/appdata/docker') / environment / 'blog'
    cache = Path('/var/lib/dothomelab-blog')
    result = native_releases(root, cache)
    nginx = Path('/etc/dothomelab/blog-nginx.conf').read_text()
    if 'root /var/lib/dothomelab-blog/site/current/client;' not in nginx:
        raise ValueError('Unexpected native nginx serving root')
    run('systemctl', 'is-active', '--quiet', 'dothomelab-blog-web.service')
    address = '192.168.0.114' if environment == 'staging' else '192.168.0.115'
    run('curl', '--fail', '--silent', '--show-error', '--max-time', '10', '--output', '/dev/null',
        'http://' + address + ':8084/')
    paths = [Path(target) for target in targets]
    for identifier in run('docker', 'ps', '--all', '--quiet').splitlines():
        mounts = json.loads(run('docker', 'inspect', '--format', '{{json .Mounts}}', identifier))
        if any(mount.get('Type') == 'bind' and any(overlaps(Path(mount['Source']), path) for path in paths)
               for mount in mounts):
            raise ValueError('A retained container still references a selected tree')
    for process in Path('/proc').iterdir():
        if not process.name.isdigit():
            continue
        try:
            links = [process / 'cwd', process / 'exe', *(process / 'fd').iterdir()]
            names = [os.readlink(link).removesuffix(' (deleted)') for link in links if link.is_symlink()]
            names += [line.split(None, 5)[5].removesuffix(' (deleted)')
                      for line in (process / 'maps').read_text().splitlines() if len(line.split(None, 5)) == 6]
        except (FileNotFoundError, ProcessLookupError):
            continue
        if any(name.startswith('/') and any(Path(name).is_relative_to(path) for path in paths) for name in names):
            raise ValueError('A live process still references a selected tree')
    return result


def inspect_native(guest, inside):
    environment = 'staging' if guest == 114 else 'production'
    # Execute this maintained source in the guest without installing or modifying files.
    code = Path(__file__).read_text().rsplit("if __name__ == '__main__':", 1)[0]
    code += '\nprint(json.dumps(guest_probe(' + repr(environment) + ', ' + repr([inside]) + ')))\n'
    return json.loads(run('pct', 'exec', str(guest), '--', 'python3', '-c', code))


@contextmanager
def build_locks(guest):
    environment = 'staging' if guest == 114 else 'production'
    root = Path('/srv/appdata/docker') / environment
    with ExitStack() as stack:
        for path in (root / 'deploy.lock', root / 'blog/native-build.lock'):
            canonical(path)
            if not path.is_file():
                raise ValueError('Expected existing deployment/native-build lock')
            stream = stack.enter_context(path.open('r+'))
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def atomic_json(path, value):
    descriptor, temporary = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
    try:
        with os.fdopen(descriptor, 'w') as stream:
            json.dump(value, stream, indent=2)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        Path(temporary).unlink(missing_ok=True)


def archive_and_compare(source, archive, log):
    common = ['tar', '--numeric-owner', '--acls', '--xattrs', '--one-file-system']
    for command in (
            [*common, '--create', '--format=pax', '--sparse', '--sort=name', '--file', str(archive),
             '--directory', str(source.parent), '--', source.name],
            [*common, '--compare', '--file', str(archive), '--directory', str(source.parent)]):
        subprocess.run(['ionice', '-c3', 'nice', '-n19', *command], check=True, stdout=log, stderr=log, timeout=14400)
    with archive.open('rb') as stream:
        os.fsync(stream.fileno())
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def apply_one(name, archive_directory):
    guest, inside = TARGETS[name]
    source = source_for(name)
    with build_locks(guest):
        native = inspect_native(guest, inside)
        before = fingerprint(source)
    if shutil.disk_usage(archive_directory).free < before['logicalBytes'] * 1.1 + 1024**3:
        raise ValueError('Insufficient HDD archive headroom')
    directory = archive_directory / name
    directory.mkdir(mode=0o700)
    archive = directory / 'source.tar'
    with archive.open('xb') as stream:
        os.fchmod(stream.fileno(), 0o600)
    receipt = {'target': name, 'source': str(source), 'guest': guest, 'guestSource': inside,
               'native': native, 'before': before, 'status': 'archiving',
               'rollback': 'Extract source.tar into a new private directory on PVE with numeric owners, ACLs and xattrs; never extract over live paths.'}
    atomic_json(directory / 'receipt.json', receipt)
    try:
        # Do not delay native publication while copying old, unreferenced files.
        with (directory / 'private.log').open('xb') as log:
            os.fchmod(log.fileno(), 0o600)
            checksum = archive_and_compare(source, archive, log)
        if fingerprint(source) != before:
            raise ValueError('Selected source changed during archival; retain source and archive')
        receipt.update(status='verified', archiveSha256=checksum)
        with (directory / 'SHA256SUMS').open('x') as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(checksum + '  source.tar\n')
            stream.flush()
            os.fsync(stream.fileno())
        atomic_json(directory / 'receipt.json', receipt)
        with build_locks(guest):
            if inspect_native(guest, inside) != native or fingerprint(source) != before:
                raise ValueError('Native selection or obsolete source changed; replan without deleting')
            if not shutil.rmtree.avoids_symlink_attacks:
                raise ValueError('Deletion requires the platform fd-based symlink-safe rmtree')
            receipt['status'] = 'removing'
            atomic_json(directory / 'receipt.json', receipt)
            shutil.rmtree(source)
            receipt['status'] = 'removed'
            atomic_json(directory / 'receipt.json', receipt)
            if inspect_native(guest, inside) != native:
                raise ValueError('Native release changed after cleanup; inspect retained rollback archive')
        return receipt
    except Exception:
        receipt['failed'] = True
        atomic_json(directory / 'receipt.json', receipt)
        raise


def archive_root(path):
    path = canonical(path)
    if path.parent != RETENTION or not re.fullmatch(r'blog-[a-z0-9-]+', path.name):
        raise ValueError('Use one new blog-* directory under the declared retention root')
    if run('findmnt', '-n', '-o', 'SOURCE', '--target', '/vault/shared') != 'vault/shared':
        raise ValueError('Expected the HDD vault/shared mount')
    for parent in (RETENTION.parent, RETENTION):
        canonical(parent)
        if not parent.exists():
            parent.mkdir(mode=0o700)
        info = parent.stat()
        if info.st_uid != 0 or info.st_mode & 0o077:
            raise ValueError('Preserve unexpected archive parent ownership/permissions')
    path.mkdir(mode=0o700)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', action='append', choices=tuple(TARGETS), required=True)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--archive-dir', type=Path)
    args = parser.parse_args()
    if os.geteuid() != 0 or not Path('/etc/pve').is_dir() or run('hostname', '-s') != 'afa':
        parser.error('Run on PVE afa as root; plan is the default')
    if args.apply and not args.archive_dir:
        parser.error('--apply requires an explicit new private HDD archive directory')
    os.umask(0o077)
    if 'GNU tar' not in run('tar', '--version'):
        parser.error('GNU tar with ACL/xattr support is required')
    destination = archive_root(args.archive_dir) if args.apply else None
    for name in dict.fromkeys(args.target):
        guest, inside = TARGETS[name]
        source = source_for(name)
        expected = f'rpool/data/subvol-{guest}-disk-0' if inside.startswith('/var/') else 'rpool/appdata/docker'
        if run('findmnt', '-n', '-o', 'SOURCE', '--target', str(source)) != expected:
            raise ValueError('Selected tree has unexpected backing storage')
        if args.apply:
            print(json.dumps({'target': name, 'phase': 'archive-and-verify-before-removal'}), flush=True)
            result = apply_one(name, destination)
        else:
            with build_locks(guest):
                result = {'target': name, 'source': str(source), 'guest': guest,
                          'native': inspect_native(guest, inside), 'fingerprint': fingerprint(source)}
        print(json.dumps(result), flush=True)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError):
        raise SystemExit('Legacy blog cleanup refused/failed; preserve source and private archive, inspect receipt/log before retrying.') from None
