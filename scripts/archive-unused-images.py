#!/usr/bin/env python3
"""PVE: archive and remove an explicitly reviewed list of unused Docker images."""
import argparse
from contextlib import ExitStack, contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import select
import shutil
import subprocess
import tarfile
import tempfile
import zlib

GUESTS = {102, 110, 112, 114, 115}
ARCHIVES = Path('/vault/shared/retention/docker-images-20261205')
ID = re.compile(r'sha256:[0-9a-f]{64}')
FORBIDDEN = re.compile(r'immich|pg14-vchord|contentflow|droppedneedle', re.I)
FORMAT = ('{"id":{{json .Id}},"tags":{{json .RepoTags}},'
          '"digests":{{json .RepoDigests}},"layers":{{json .RootFS.Layers}}}')

# pct moves the attached command into the guest's cgroup. Killing its PVE
# caller alone therefore does not stop docker save. The private stdin pipe is
# a lease: caller death/closure cancels only this wrapper's child process group.
EXPORT_LEASE = r'''
import os, select, signal, subprocess, sys, time

def cancelled(signum, frame):
    raise SystemExit(128 + signum)

signal.signal(signal.SIGTERM, cancelled)
signal.signal(signal.SIGINT, cancelled)
child = None
try:
    deadline = time.monotonic() + float(sys.argv[1])
    child = subprocess.Popen(sys.argv[2:], stdin=subprocess.DEVNULL, start_new_session=True)
    while child.poll() is None:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise SystemExit(124)
        if select.select([sys.stdin], [], [], min(0.25, remaining))[0] and not os.read(0, 1):
            raise SystemExit(125)
    raise SystemExit(child.returncode)
finally:
    if child is not None and child.poll() is None:
        try:
            os.killpg(child.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            child.wait()
'''


def run(*args, timeout=60):
    return subprocess.check_output(args, text=True, stderr=subprocess.DEVNULL, timeout=timeout).strip()


def guest(guest_id, *args, timeout=60):
    return run('pct', 'exec', str(guest_id), '--', *args, timeout=timeout)


def normalized(image):
    return {'id': image['id'], 'tags': sorted(image.get('tags') or []),
            'digests': sorted(image.get('digests') or []), 'layers': image['layers']}


def write_receipt(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def validate_plan(plan):
    if plan['guest'] not in GUESTS or not plan['images']:
        raise ValueError('Expected one managed guest and explicit images')
    protected = {entry['id'] for entry in plan['protected']}
    selected = set()
    for image in plan['images']:
        identifier = image['id']
        if not ID.fullmatch(identifier) or identifier in protected or identifier in selected:
            raise ValueError('Invalid, duplicate or protected image')
        references = (image.get('tags') or []) + (image.get('digests') or [])
        if not references:
            raise ValueError('Unattributed images require separate provenance review')
        if FORBIDDEN.search(' '.join(references)):
            raise ValueError('Immich and custom recovery images are verification-only')
        selected.add(identifier)
    for record in plan.get('stateFiles', []):
        path = Path(record['path'])
        if (not path.is_absolute() or '..' in path.parts or '\n' in str(path)
                or not re.fullmatch(r'[0-9a-f]{64}', record['sha256'])):
            raise ValueError('Invalid deployment-state fingerprint')


def containers(guest_id):
    identifiers = guest(guest_id, 'docker', 'ps', '-aq', '--no-trunc').splitlines()
    if not identifiers:
        return []
    fmt = '{"id":{{json .Id}},"image":{{json .Image}},"status":{{json .State.Status}},"started":{{json .State.StartedAt}}}'
    return sorted((json.loads(line) for line in guest(
        guest_id, 'docker', 'inspect', '--format', fmt, *identifiers).splitlines()), key=lambda row: row['id'])


def check(plan, baseline=None):
    current = containers(plan['guest'])
    if baseline is not None and current != baseline:
        raise ValueError('Container inventory changed; retain archive and replan')
    used = {row['image'] for row in current}
    identifiers = sorted({row['id'] for row in plan['images'] + plan['protected']})
    inspected = {row['id']: row for row in (json.loads(line) for line in guest(
        plan['guest'], 'docker', 'image', 'inspect', '--format', FORMAT, *identifiers).splitlines())} if identifiers else {}
    for expected in plan['images']:
        if expected['id'] in used:
            raise ValueError('A selected image is referenced by a container')
        if normalized(inspected.get(expected['id'], {})) != normalized(expected):
            raise ValueError('Image references or identity changed')
    if not {row['id'] for row in plan['protected']} <= inspected.keys():
        raise ValueError('Protected image missing')
    state = plan.get('stateFiles', [])
    if state:
        actual = [line.split()[0] for line in guest(
            plan['guest'], 'sha256sum', '--', *[row['path'] for row in state]).splitlines()]
        if actual != [row['sha256'] for row in state]:
            raise ValueError('Deployment state changed')
    return current


@contextmanager
def guest_lock(guest_id):
    paths = ['/run/lock/dothomelab-runtime-cleanup.lock']
    if guest_id in (114, 115):
        name = 'staging' if guest_id == 114 else 'production'
        paths.append(f'/srv/appdata/docker/{name}/deploy.lock')
    if guest_id == 114:
        paths.append('/run/branchline-preview/build.lock')
    code = ('import fcntl,sys; handles=[open(p,"a") for p in sys.argv[1:]]; '
            '[fcntl.flock(h,fcntl.LOCK_EX|fcntl.LOCK_NB) for h in handles]; '
            'print("locked",flush=True); sys.stdin.buffer.read()')
    process = subprocess.Popen(['pct', 'exec', str(guest_id), '--', 'python3', '-c', code, *paths],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    try:
        if not select.select([process.stdout], [], [], 30)[0]:
            process.kill()
            raise ValueError('Guest lock did not respond')
        if process.stdout.readline().strip() != 'locked':
            raise ValueError('Guest deployment/cleanup lock busy')
        yield
    finally:
        process.stdin.close()
        process.wait(timeout=15)


def save_images(guest_id, identifiers, path):
    with path.open('xb') as output:
        save = subprocess.Popen(['pct', 'exec', str(guest_id), '--', 'ionice', '-c', '3', 'nice', '-n', '19',
                                 'python3', '-c', EXPORT_LEASE, '7200', 'docker', 'image', 'save', *identifiers],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        compress = None
        try:
            compress = subprocess.Popen(['zstd', '-q', '-T1', '-3'], stdin=save.stdout, stdout=output,
                                        stderr=subprocess.DEVNULL)
            save.stdout.close()
            compress_status = compress.wait(timeout=7200)
            if compress_status:
                raise ValueError('Image compression failed; partial archive retained')
            save_status = save.wait(timeout=60)
            if save_status:
                raise ValueError('Image export failed; partial archive retained')
        finally:
            # Closing the lease must precede terminating pct so the guest can
            # cancel its owned Docker client and let dockerd remove export temp.
            save.stdin.close()
            save.stdout.close()
            if compress is not None and compress.poll() is None:
                compress.kill()
                compress.wait()
            try:
                save.wait(timeout=15)
            except subprocess.TimeoutExpired:
                save.kill()
                save.wait()
        output.flush()
        os.fsync(output.fileno())


def verify_tar(stream, expected):
    """Verify every blob plus image config and layer identities, without extraction."""
    hashes, diff_ids, configs, manifest = {}, {}, {}, None
    wanted = {row['id'].removeprefix('sha256:'): row for row in expected}
    with tarfile.open(fileobj=stream, mode='r|') as archive:
        for member in archive:
            name = member.name.removeprefix('./')
            if name.startswith('/') or '..' in Path(name).parts or name in hashes:
                raise ValueError('Unsafe or duplicate archive member')
            if member.isdir():
                continue
            if not member.isfile():
                raise ValueError('Unexpected archive member type')
            digest = hashlib.sha256()
            expanded = hashlib.sha256()
            decompressor = None
            first = True
            data = bytearray() if member.size <= 8 * 2**20 else None
            with archive.extractfile(member) as source:
                while block := source.read(2**20):
                    if first and name.startswith('blobs/sha256/'):
                        if block.startswith(b'\x1f\x8b'):
                            decompressor = zlib.decompressobj(16 + zlib.MAX_WBITS)
                        elif block.startswith(b'\x28\xb5\x2f\xfd'):
                            raise ValueError('Unsupported zstd OCI layer; preserve images')
                    first = False
                    digest.update(block)
                    if decompressor is None:
                        expanded.update(block)
                    else:
                        pending = block
                        while pending:
                            expanded.update(decompressor.decompress(pending, 2**20))
                            pending = decompressor.unconsumed_tail
                    if data is not None:
                        data.extend(block)
            if decompressor is not None and (not decompressor.eof or decompressor.unused_data):
                raise ValueError('Incomplete or trailing compressed layer data')
            hashes[name] = digest.hexdigest()
            diff_ids[name] = 'sha256:' + expanded.hexdigest()
            if name.startswith('blobs/sha256/') and Path(name).name != hashes[name]:
                raise ValueError('OCI blob checksum mismatch')
            if name == 'manifest.json':
                manifest = json.loads(data)
            if hashes[name] in wanted:
                config = json.loads(data)
                if config.get('rootfs', {}).get('diff_ids') != wanted[hashes[name]]['layers']:
                    raise ValueError('Image filesystem identity mismatch')
                configs[hashes[name]] = name
    if set(configs) != set(wanted) or not manifest:
        raise ValueError('Archive omits selected image configs')
    found = set()
    for row in manifest:
        config_id = hashes.get(row['Config'])
        if config_id not in wanted:
            raise ValueError('Unexpected archived image')
        layers = row['Layers']
        if len(layers) != len(wanted[config_id]['layers']) or any(name not in hashes for name in layers):
            raise ValueError('Archive omits image layers')
        actual = [diff_ids[name] for name in layers]
        if actual != wanted[config_id]['layers']:
            raise ValueError('Uncompressed layer checksum mismatch')
        found.add(config_id)
    if found != set(wanted):
        raise ValueError('Archive manifest omits selected images')
    return {'images': len(found), 'verifiedFiles': len(hashes)}


def verify_archive(path, images):
    process = subprocess.Popen(['zstd', '-q', '-d', '-c', str(path)], stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL)
    try:
        result = verify_tar(process.stdout, images)
        # Consume final tar padding so decompression also verifies the frame checksum.
        while process.stdout.read(2**20):
            pass
        if process.wait(timeout=30):
            raise ValueError('Compressed archive failed verification')
        return result
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()


def remove_images(plan, baseline):
    for image in sorted(plan['images'], key=lambda row: len(row['layers']), reverse=True):
        # Docker's non-force removal independently refuses a newly referenced image.
        check({**plan, 'images': [image]}, baseline)
        for ref in (image.get('tags') or []) + (image.get('digests') or []):
            remaining = set(guest(plan['guest'], 'docker', 'image', 'ls', '--all', '-q', '--no-trunc').splitlines())
            if image['id'] not in remaining:
                break
            actual = json.loads(guest(plan['guest'], 'docker', 'image', 'inspect', '--format', FORMAT, image['id']))
            if ref not in (actual.get('tags') or []) + (actual.get('digests') or []):
                continue
            if guest(plan['guest'], 'docker', 'image', 'inspect', '--format', '{{.Id}}', ref) != image['id']:
                raise ValueError('Tag moved after archive verification')
            guest(plan['guest'], 'docker', 'image', 'rm', '--no-prune', ref, timeout=300)
        remaining = set(guest(plan['guest'], 'docker', 'image', 'ls', '--all', '-q', '--no-trunc').splitlines())
        if image['id'] in remaining:
            guest(plan['guest'], 'docker', 'image', 'rm', '--no-prune', image['id'], timeout=300)
        print('Removed archived image ' + image['id'][:19], flush=True)
    check({**plan, 'images': []}, baseline)
    remaining = set(guest(plan['guest'], 'docker', 'image', 'ls', '--all', '-q', '--no-trunc').splitlines())
    if remaining & {row['id'] for row in plan['images']}:
        raise ValueError('Some selected images remain; inspect retained archive receipt')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plan', type=Path)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    validate_plan(plan)
    if os.geteuid() != 0 or run('hostname', '-s') != 'afa':
        raise ValueError('Run on PVE afa as root')
    os.umask(0o077)
    with ExitStack() as stack:
        for path in ('/run/lock/dothomelab-wud-update.lock', '/run/lock/dothomelab-appdata-backup.lock',
                     '/run/lock/dothomelab-image-cleanup.lock'):
            lock = stack.enter_context(open(path, 'a'))
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        stack.enter_context(guest_lock(plan['guest']))
        baseline = check(plan)
        print(json.dumps({'guest': plan['guest'], 'selected': len(plan['images']),
                          'protected': len(plan['protected']), 'apply': args.apply}), flush=True)
        if not args.apply:
            return
        if run('findmnt', '-n', '-o', 'SOURCE', '-T', '/vault/shared') != 'vault/shared':
            raise ValueError('Expected mounted HDD shared dataset')
        if ARCHIVES != ARCHIVES.resolve():
            raise ValueError('Archive parent is a symlink')
        ARCHIVES.mkdir(parents=True, mode=0o700, exist_ok=True)
        if ARCHIVES.stat().st_uid != 0 or ARCHIVES.stat().st_mode & 0o077:
            raise ValueError('Archive parent must be private and root-owned')
        if shutil.disk_usage(ARCHIVES).free < 256 * 2**30:
            raise ValueError('Insufficient HDD archive headroom')
        destination = Path(tempfile.mkdtemp(prefix=f'ct{plan["guest"]}-', dir=ARCHIVES))
        write_receipt(destination / 'plan.json', plan)
        write_receipt(destination / 'containers-before.json', baseline)
        archive = destination / 'images.tar.zst'
        print('Archiving to ' + str(destination), flush=True)
        save_images(plan['guest'], [row['id'] for row in plan['images']], archive)
        verified = verify_archive(archive, plan['images'])
        with archive.open('rb') as stream:
            verified['sha256'] = hashlib.file_digest(stream, 'sha256').hexdigest()
        write_receipt(destination / 'verified.json', verified)
        print('Verified archive: ' + json.dumps(verified), flush=True)
        check(plan, baseline)
        remove_images(plan, baseline)
        write_receipt(destination / 'complete.json', {'removed': [row['id'] for row in plan['images']],
                                                     'containersUnchanged': True})
        print('Completed; retained recovery archive ' + str(destination), flush=True)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, AssertionError, subprocess.SubprocessError, tarfile.TarError, zlib.error) as error:
        raise SystemExit('Image cleanup stopped: ' + type(error).__name__ + '; retained files require private inspection') from None
