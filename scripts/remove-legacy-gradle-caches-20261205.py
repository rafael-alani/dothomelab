#!/usr/bin/env python3
"""One operation only: the twenty archived CT114 Gradle caches, after image cleanup."""
from contextlib import ExitStack
import datetime
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys
import tarfile

sys.dont_write_bytecode = True

SOURCE = Path('/srv/appdata/docker/staging/branchline/release-checks/resource-invariant')
MANIFEST_SHA = 'f23952b701768fd762910e89e5ca96d8cc3a959e372672db60d14454ae807b9b'
ARCHIVE_SHA = 'ba097d3093a285a5298023b5f15c8c579d7c982a1b729c83e7c29b2e788cbac9'
HELPER = Path('/root/dothomelab-cleanup-releases/2ace40856fe9deb98930a8d10f22d1b89b109431/scripts/archive-unused-images.py')
HELPER_SHA = '6cb4daf5d81b8e864c1c15af2bd0655e079c6112daa7a17bd85d59ed7379fae6'
DESTINATION = Path('/vault/shared/retention/ssd-cleanup-20261205/legacy-gradle-cache-cleanup')
STATE_ROOT = Path('/srv/appdata/docker/staging/branchline')
STATE_FILES = tuple(STATE_ROOT / name for name in (
    'runner.json', 'migration-runner.json', 'preview-state/previews.json',
    'migration-preview-state/previews.json'))
NAMES = frozenset('''
2aef00119456ce3d7ff1c2a0c90b53df141a486222a85cb44b5a92e4c847a16a
2ed420b103188fdb3af661613588e78038fef15c3d48ba4e7b1cbcf17cfccf61
3053bf25d595b0cf29fad903ebcb2491a805ba95afc3aaaa380188211cb5a1b1
3f58d4741ba0be86832c88b0b57fb514a548eb030a5e8cf65c8553a9ddcd69fa
4241f7dd4f06d8a4bfd4a113fca9ccd667b0503888de7a2e735a62c3ea5febc0
4d5e6fe25e0f707010adcc8659c69bea5613a442573d0227a82d4ba43fd86821
6d8266f63590bd6cccab5d104cba16f61a95beaae827e2278b9616e138ba8304
9620a73f824dbafcf45a3c1fcb1c897b7a118fd7291f2fa6310696abaf060671
9b226e55a20f9b84a4d3bbccf626adb54dc51e02daec052b42ee25a4c7c6180d
9e21f6dd380af639d375ecdcec6f7db05a81e42bafc1036de3e460fa86eb006c
a23c1cd8c4589cab3bb54fffe16fd15e8795c78f37062905ee20367e86f06d73
aaf20bdfe137f22ca9cb90031cfb1e599731baec3424eb9efa8624abe1310cd0
b0b8cf5f61a843168b2c9b0e481da3aab822f86f7e2888a2e70e621fc0279818
b24ca4c3a3caf6a746376f07c2113479534ed02c2ee1c849fd0f26ab0a5243a7
b48fb59a8c76d4053da501cecb3af862ccef0ded5f89aa106c7d0422e2b322df
c56660dcf9e9103748bf812f60c7db5435e6481a174808c0f7c72e8d02aa6aea
cd6f3034a0824c63b960e93a108fcd8089dd814822a83bb5966d1f1b1fff4155
d1afeaafa763b76ce0006de5098d1ae39b2556919ac2ffaf498f0e1f8c028df9
d869bcbdaa5ebc539b28a73508edb47ee720da5a3bdb98e83da645b9e895814d
eb6f1af32ae14b29b8cdf78106e053945ff6a86e3388d891d0f3a62609f6c1a1
'''.split())


def require(value):
    if not value:
        raise ValueError('Guard failed; no further removals')


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def fingerprint(value):
    return digest(json.dumps(value, sort_keys=True, separators=(',', ':')).encode())


def run(args, *, input_text=None, timeout=60):
    return subprocess.run(args, input=input_text, text=True, capture_output=True,
                          check=True, timeout=timeout).stdout.strip()


def docker(*args, timeout=60):
    return run(['pct', 'exec', '114', '--', 'docker', '--host',
                'unix:///var/run/docker.sock', *args], timeout=timeout)


def write(path, blob):
    with path.open('xb') as stream:
        stream.write(blob)
        stream.flush()
        os.fsync(stream.fileno())
    require(path.read_bytes() == blob)
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def record(name, value):
    write(DESTINATION / name, (json.dumps(value, indent=2) + '\n').encode())


def fixed_archive():
    receipt = SOURCE / 'legacy-gradle-caches.json'
    archive = SOURCE / 'legacy-gradle-caches.tar.gz'
    for path in (receipt, archive):
        require(path.resolve(strict=True) == path and stat.S_ISREG(path.stat().st_mode))
    raw = receipt.read_bytes()
    require(digest(raw) == MANIFEST_SHA and digest(archive.read_bytes()) == ARCHIVE_SHA)
    expected = json.loads(raw)
    require(expected['restoreVerified'] is True and not expected['removed'])
    require(set(expected['manifests']) == NAMES and len(expected['volumes']) == 20)
    require({v['Name'] for v in expected['volumes']} == NAMES)
    actual = {name: {} for name in NAMES}
    with tarfile.open(archive, 'r:gz') as saved:
        for member in saved:
            path = PurePosixPath(member.name)
            require(not path.is_absolute() and '..' not in path.parts and path.parts[0] in NAMES)
            require(member.isfile() or member.isdir())
            name, relative = path.parts[0], str(PurePosixPath(*path.parts[1:]))
            require(relative not in actual[name])
            entry = dict(mode=member.mode, uid=member.uid, gid=member.gid,
                         type='file' if member.isfile() else 'directory', sha256=None, size=None)
            if member.isfile():
                with saved.extractfile(member) as stream:
                    entry.update(sha256=hashlib.file_digest(stream, 'sha256').hexdigest(), size=member.size)
            actual[name][relative] = entry
    require(actual == expected['manifests'])
    return expected


def state():
    result = {}
    for path in STATE_FILES:
        require(path.resolve(strict=True) == path and path.is_file())
        raw = path.read_bytes()
        require(not any(name.encode() in raw for name in NAMES))
        value = json.loads(raw)
        if path.name == 'previews.json':
            require(isinstance(value.get('environments'), list))
            require(not any(row.get('status') in {'building', 'starting', 'stopping'} or
                            row.get('cleanupPending') for row in value['environments']))
        result[str(path)] = digest(raw)
    return result


def check_consumers(rows):
    roots = [PurePosixPath('/var/lib/docker/volumes') / name / '_data' for name in NAMES]
    for row in rows:
        for mount in row.get('Mounts', []):
            require(not (mount.get('Type') == 'volume' and mount.get('Name') in NAMES))
            if mount.get('Source'):
                source = PurePosixPath(mount['Source'])
                require(not any(source == root or source in root.parents or root in source.parents for root in roots))


MOUNT_GUARD = r'''
import json,pathlib,re,sys

def overlap(left,right):
 return left==right or left in right.parents or right in left.parents

def parse_mounts(raw):
 def unescape(value):return re.sub(r'\\([0-7]{3})',lambda m:chr(int(m[1],8)),value)
 result=[]
 for line in raw.splitlines():
  fields=line.split()
  result.append((fields[2],pathlib.PurePosixPath(unescape(fields[3])),pathlib.PurePosixPath(unescape(fields[4]))))
 return result

def backing(path,mounts):
 matches=[row for row in mounts if row[2]==path or row[2] in path.parents]
 if not matches:raise ValueError('mount mapping absent')
 device,root,point=max(matches,key=lambda row:len(row[2].parts))
 return device,root/path.relative_to(point)

def check_mounts(roots,sources,mounts):
 for root in roots:
  device,physical=backing(root,mounts)
  for other_device,other_root,point in mounts:
   if point==root or root in point.parents:raise ValueError('nested cache mount')
   if point in root.parents:continue
   if device==other_device and overlap(physical,other_root):raise ValueError('aliased cache mount')
  for source in sources:
   source_device,source_physical=backing(source,mounts)
   if device==source_device and overlap(physical,source_physical):raise ValueError('bind cache consumer')

def main():
 value=json.load(sys.stdin)
 roots=[pathlib.Path(name) for name in value['roots']]
 if any(root.resolve(strict=True)!=root for root in roots):raise ValueError('cache symlink')
 sources=[pathlib.Path(name).resolve(strict=True) for name in value['sources']]
 check_mounts(roots,sources,parse_mounts(pathlib.Path('/proc/self/mountinfo').read_text()))
 print(json.dumps({'mount_guards_passed':True}))
'''


def check_mount_consumers(rows, remaining):
    value = {'roots': [f'/var/lib/docker/volumes/{name}/_data' for name in sorted(remaining)],
             'sources': sorted({mount['Source'] for row in rows for mount in row.get('Mounts', [])
                                if mount.get('Type') == 'bind'})}
    result = run(['pct', 'exec', '114', '--', 'python3', '-c', MOUNT_GUARD + '\nmain()'],
                 input_text=json.dumps(value))
    require(json.loads(result)['mount_guards_passed'] is True)


def runtime(remaining):
    ids = docker('ps', '-aq', '--no-trunc').split()
    rows = json.loads(docker('inspect', *ids)) if ids else []
    check_consumers(rows)
    check_mount_consumers(rows, remaining)
    safe = []
    compose_files = set()
    for row in rows:
        safe.append(dict(id=row['Id'], image=row['Image'], state=row['State']['Status'],
                         started=row['State']['StartedAt'], pid=row['State']['Pid'],
                         restarts=row['RestartCount'], configHash=fingerprint(row['Config']),
                         hostConfigHash=fingerprint(row['HostConfig']),
                         mountsHash=fingerprint(sorted(row['Mounts'], key=lambda x: x['Destination']))))
        labels = row['Config'].get('Labels') or {}
        for path in labels.get('com.docker.compose.project.config_files', '').split(','):
            if path.startswith('/srv/appdata/docker/staging/previews/'):
                compose_files.add(path)
    # Inspect only declared Compose text, never .env or database contents.
    compose_hashes = {}
    for path in sorted(compose_files):
        file = Path(path)
        require(file.resolve(strict=True) == file and file.is_file() and file.stat().st_size < 1024**2)
        raw = file.read_bytes()
        require(not any(name.encode() in raw for name in NAMES))
        compose_hashes[path] = digest(raw)
    return dict(containers=sorted(safe, key=lambda x: x['id']), compose=compose_hashes)


def volume_snapshot():
    names = docker('volume', 'ls', '-q').split()
    rows = json.loads(docker('volume', 'inspect', *names)) if names else []
    return {row['Name']: row for row in rows}


def images():
    identifiers = sorted(set(docker('image', 'ls', '-aq', '--no-trunc').split()))
    template = '{"id":{{json .Id}},"tags":{{json .RepoTags}},"digests":{{json .RepoDigests}}}'
    rows = [json.loads(line) for line in docker('image', 'inspect', '--format', template,
                                               *identifiers).splitlines()] if identifiers else []
    return sorted((dict(id=row['id'], tags=sorted(row['tags'] or []),
                        digests=sorted(row['digests'] or [])) for row in rows), key=lambda row: row['id'])


# Guest-side read-only checks. Never print cache filenames or file contents.
VERIFY_CACHES = r'''
import hashlib,json,os,pathlib,stat,sys
expected=json.load(sys.stdin)
roots={name:pathlib.Path('/var/lib/docker/volumes')/name/'_data' for name in expected}
for name,root in roots.items():
 for component in (root,*root.parents):
  if component.is_symlink():raise ValueError('symlink component')
 device=root.stat().st_dev;actual={};pending=[root]
 while pending:
  path=pending.pop();s=path.lstat();relative=str(path.relative_to(root))
  if s.st_dev!=device or stat.S_ISLNK(s.st_mode):raise ValueError('mount or link')
  kind='directory' if stat.S_ISDIR(s.st_mode) else 'file' if stat.S_ISREG(s.st_mode) else 'special'
  if kind=='special':raise ValueError('special file')
  entry=dict(mode=stat.S_IMODE(s.st_mode),uid=s.st_uid,gid=s.st_gid,type=kind,sha256=None,size=None)
  if kind=='directory':pending.extend(path.iterdir())
  else:
   fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
   with os.fdopen(fd,'rb') as stream:
    before=os.fstat(stream.fileno())
    h=hashlib.file_digest(stream,'sha256').hexdigest();after=os.fstat(stream.fileno())
   identity=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
   if identity(s)!=identity(before) or identity(s)!=identity(after):raise ValueError('file changed')
   entry.update(sha256=h,size=s.st_size)
  actual[relative]=entry
 if actual!=expected[name]:raise ValueError('manifest mismatch')
for process in pathlib.Path('/proc').iterdir():
 if not process.name.isdigit() or int(process.name)==os.getpid():continue
 try:links=[process/'cwd',*list((process/'fd').iterdir())]
 except FileNotFoundError:continue
 for link in links:
  try:target=os.readlink(link).removesuffix(' (deleted)')
  except (FileNotFoundError,ProcessLookupError):continue
  if any(target==str(root) or target.startswith(str(root)+'/') for root in roots.values()):raise ValueError('open cache reference')
print(json.dumps({'matched_volumes':len(roots)}))
'''


def verify_live(expected, remaining):
    subset = {name: expected['manifests'][name] for name in sorted(remaining)}
    result = run(['pct', 'exec', '114', '--', 'ionice', '-c3', 'nice', '-n', '19',
                  'python3', '-c', VERIFY_CACHES], input_text=json.dumps(subset))
    require(json.loads(result)['matched_volumes'] == len(remaining))


def guard(expected, removed, baseline=None):
    remaining = NAMES - set(removed)
    current = runtime(remaining)
    current['state_files'] = state()
    current['images'] = images()
    volumes = volume_snapshot()
    require(set(volumes) & NAMES == remaining)
    original = {row['Name']: row for row in expected['volumes']}
    for name in remaining:
        require(volumes[name] == original[name])
        require(volumes[name]['Driver'] == 'local' and volumes[name]['Scope'] == 'local')
        require(volumes[name]['Options'] is None and volumes[name]['Labels'] == {'com.docker.volume.anonymous': ''})
        require(volumes[name]['Mountpoint'] == f'/var/lib/docker/volumes/{name}/_data')
        require(not docker('ps', '-aq', '--filter', 'volume=' + name))
    current['other_volumes'] = {name: fingerprint(row) for name, row in volumes.items() if name not in NAMES}
    if baseline is not None:
        require(current == baseline)
    verify_live(expected, remaining)
    return current


def no_image_jobs():
    require(not run(['systemctl', 'list-units', '--plain', '--no-legend',
                     '--state=active,activating,deactivating', 'dothomelab-cleanup-images-*.service']))


def main():
    if sys.argv[1:] != ['--execute-exact-20-after-images-done']:
        raise SystemExit('Prepared only. Exact execution flag and parent images-done authorization required.')
    require(os.geteuid() == 0 and run(['hostname', '-s']) == 'afa' and len(NAMES) == 20)
    no_image_jobs()
    require(docker('info', '--format', '{{.Name}}') == 'staging')
    require(HELPER.resolve(strict=True) == HELPER and digest(HELPER.read_bytes()) == HELPER_SHA)
    spec = importlib.util.spec_from_file_location('maintained_image_cleanup', HELPER)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    os.umask(0o077)
    removed = []
    with ExitStack() as locks:
        for path in ('/run/lock/dothomelab-wud-update.lock', '/run/lock/dothomelab-appdata-backup.lock',
                     '/run/lock/dothomelab-image-cleanup.lock'):
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
            stream = locks.enter_context(os.fdopen(descriptor, 'a'))
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        locks.enter_context(helper.guest_lock(114))
        no_image_jobs()
        expected = fixed_archive()
        baseline = guard(expected, removed)
        require(run(['findmnt', '-n', '-o', 'SOURCE', '-T', '/vault/shared']) == 'vault/shared')
        for path in (DESTINATION.parent, *DESTINATION.parent.parents):
            require(path.is_dir() and not path.is_symlink())
        require(not DESTINATION.exists() and DESTINATION.parent.stat().st_uid == 0)
        require(stat.S_IMODE(DESTINATION.parent.stat().st_mode) == 0o700)
        DESTINATION.mkdir(mode=0o700)
        write(DESTINATION / 'legacy-gradle-caches.tar.gz', (SOURCE / 'legacy-gradle-caches.tar.gz').read_bytes())
        write(DESTINATION / 'legacy-gradle-caches.json', (SOURCE / 'legacy-gradle-caches.json').read_bytes())
        write(DESTINATION / 'execution.py', Path(__file__).read_bytes())
        require(digest((DESTINATION / 'legacy-gradle-caches.tar.gz').read_bytes()) == ARCHIVE_SHA)
        require(digest((DESTINATION / 'legacy-gradle-caches.json').read_bytes()) == MANIFEST_SHA)
        record('before.json', baseline)
        try:
            for index, name in enumerate(sorted(NAMES), 1):
                fixed_archive()
                guard(expected, removed, baseline)
                record(f'{index:02d}-intent.json', {'volume': name, 'action': 'non-force volume rm'})
                # No timeout/retry/force: wait for this single daemon operation to return.
                output = docker('volume', 'rm', name, timeout=None)
                require(output == name and name not in volume_snapshot())
                removed.append(name)
                record(f'{index:02d}-removed.json', {'volume': name, 'removed': True})
                print(json.dumps({'removed': index, 'of': 20}), flush=True)
            fixed_archive()
            after = guard(expected, removed, baseline)
            record('after.json', after)
            record('complete.json', {'status': 'passed', 'removed': removed,
                   'containers_images_other_volumes_state_unchanged': True,
                   'archive_originals_preserved': True, 'archive_copies_readback': True,
                   'rollback_limit': 'Cache recovery restores names/labels/driver/content/owners/modes; Docker creation timestamps are recreated.',
                   'finished_utc': datetime.datetime.now(datetime.timezone.utc).isoformat()})
        except Exception as error:
            record('failure.json', {'error_type': type(error).__name__, 'confirmed_removed': removed,
                                    'inspect_intent_receipts_for_uncertain_last_operation': True,
                                    'no_automatic_retry_or_restore': True})
            raise
        finally:
            manifest = [{'path': path.name, 'bytes': path.stat().st_size, 'sha256': digest(path.read_bytes())}
                        for path in sorted(DESTINATION.iterdir()) if path.is_file()]
            record('checksums.json', manifest)
        print(json.dumps({'status': 'complete', 'receipt': str(DESTINATION),
                          'manifest_sha256': digest((DESTINATION / 'checksums.json').read_bytes())}), flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(json.dumps({'status': 'failed', 'error_type': type(error).__name__,
                          'no_automatic_retry': True}), flush=True)
        raise SystemExit(1) from None
