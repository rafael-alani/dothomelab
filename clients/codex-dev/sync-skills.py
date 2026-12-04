#!/usr/bin/env python3
"""Preview or sync selected portable personal skills to VM116 over private SSH.

Only skill directories travel: no Codex account state, MCP config or plugin cache.
The VM retains immutable releases and a record of the replaced managed links.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import socket
import stat
import subprocess
import sys
import tempfile

PORTABLE = (
    'ponytail', 'ponytail-review', 'diagnosing-bugs', 'code-review', 'codebase-design',
    'domain-modeling', 'tdd', 'writing-plans', 'writing-for-agents', 'pr',
    'document-creation', 'document-update', 'document-compaction', 'grounded-deliverable',
    'labrador-research', 'labrador-review', 'labrador-senior-dev',
)
ROOT = Path('/workspace/tools/personal-skills')
SKILLS = Path('/workspace/codex-state/skills')
LIMIT = 16_000_000
# Same narrow credential screen as Symphony's skill packer; not a secret audit.
TOKEN = re.compile(rb'-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----|\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-proj-[A-Za-z0-9_-]{20,})')


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def digest(content):
    return hashlib.sha256(content).hexdigest()


def resource_path(name):
    path = PurePosixPath(name)
    if (path.is_absolute() or path.as_posix() != name or '\\' in name or
            len(path.parts) < 2 or path.parts[0] not in PORTABLE or
            any(part.startswith('.') or part in {'__pycache__', 'node_modules', 'venv'}
                for part in path.parts)):
        raise ValueError('Unsafe skill resource path')
    return path


def check_content(name, content):
    if (len(content) > 4_000_000 or TOKEN.search(content) or
            re.search(r'(?:credentials|id_rsa|id_ed25519|\.pem|\.key)$', name, re.I)):
        raise ValueError('Oversized or credential-like skill resource refused; contents withheld')


def build(source, names):
    names = sorted(names)
    if not names or len(set(names)) != len(names) or not set(names) <= set(PORTABLE):
        raise ValueError('Select unique names from the portable skill list')
    if source.is_symlink() or not source.is_dir():
        raise ValueError('Skill source must be a real directory')
    files, contents = {}, {}
    for name in names:
        directory = source / name
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError(f'Preserve missing or symlinked skill: {name}')
        for path in sorted(directory.rglob('*')):
            relative = path.relative_to(source).as_posix()
            resource_path(relative)
            if path.is_symlink():
                raise ValueError('Skill resources cannot be symlinks')
            if path.is_dir():
                continue
            if not stat.S_ISREG(path.stat().st_mode):
                raise ValueError('Skill resources must be regular files')
            content = path.read_bytes()
            check_content(relative, content)
            files[relative] = {'sha256': digest(content), 'executable': bool(path.stat().st_mode & 0o111)}
            contents[relative] = base64.b64encode(content).decode()
    manifest = {'version': 1, 'skills': names, 'files': files}
    payload = {'revision': digest(encoded(manifest)), 'manifest': manifest, 'contents': contents}
    validate(payload)
    return payload


def validate(payload):
    manifest, contents = payload['manifest'], payload['contents']
    names, files = manifest['skills'], manifest['files']
    if (manifest.get('version') != 1 or names != sorted(set(names)) or not names or
            not set(names) <= set(PORTABLE) or set(contents) != set(files) or
            payload['revision'] != digest(encoded(manifest)) or len(files) > 2048):
        raise ValueError('Invalid skill release manifest')
    decoded = {}
    for relative, expected in files.items():
        if resource_path(relative).parts[0] not in names or set(expected) != {'sha256', 'executable'}:
            raise ValueError('Unexpected skill resource')
        if not isinstance(expected['executable'], bool):
            raise ValueError('Invalid resource executable flag')
        content = base64.b64decode(contents[relative], validate=True)
        check_content(relative, content)
        if digest(content) != expected['sha256']:
            raise ValueError('Skill resource checksum mismatch')
        decoded[relative] = content
    if sum(map(len, decoded.values())) > LIMIT:
        raise ValueError('Skill release exceeds 16 MB')
    for name in names:
        text = decoded[f'{name}/SKILL.md'].decode()
        if not text.strip() or '\x00' in text or len(text) > 64000:
            raise ValueError('SKILL.md must contain 1–64,000 text characters')
    return decoded


def directory(path, create=False):
    for parent in (path, *path.parents):
        if parent.is_symlink():
            raise ValueError('Skill destination ancestors cannot be symlinks')
    if not path.exists():
        if not create:
            return
        path.mkdir(mode=0o700, parents=True)
    if not path.is_dir() or path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o022:
        raise ValueError('Skill destination must be owned by this user and not writable by others')


def verify_release(release, manifest):
    directory(release)
    manifest_path = release / 'manifest.json'
    if manifest_path.is_symlink() or not manifest_path.is_file() or manifest_path.read_bytes() != encoded(manifest):
        raise ValueError('Retained skill manifest differs; preserve it')
    entries = list(release.rglob('*'))
    if any(p.is_symlink() for p in entries):
        raise ValueError('Retained skill release contains a symlink')
    actual = {p.relative_to(release).as_posix() for p in entries if not p.is_dir()}
    if actual != set(manifest['files']) | {'manifest.json'}:
        raise ValueError('Retained skill release has unexpected resources')
    for relative, expected in manifest['files'].items():
        path = release / relative
        if (path.is_symlink() or any(p.is_symlink() for p in path.parents) or
                not path.is_file() or digest(path.read_bytes()) != expected['sha256'] or
                bool(path.stat().st_mode & 0o111) != expected['executable']):
            raise ValueError('Retained skill resource differs; preserve it')


def previous_links(names, root, skills):
    previous = {}
    for name in names:
        target = skills / name
        if target.is_symlink():
            prior = Path(os.readlink(target))
            if not prior.is_absolute() or prior.parent.parent != root / 'releases' or prior.name != name or not re.fullmatch('[0-9a-f]{64}', prior.parent.name):
                raise ValueError(f'Preserve unrelated skill link: {name}')
            manifest_path = prior.parent / 'manifest.json'
            if manifest_path.is_symlink() or not manifest_path.is_file():
                raise ValueError(f'Preserve unverifiable skill link: {name}')
            manifest = json.loads(manifest_path.read_bytes())
            if digest(encoded(manifest)) != prior.parent.name or name not in manifest['skills']:
                raise ValueError(f'Preserve unrecognized skill release: {name}')
            verify_release(prior.parent, manifest)
            previous[name] = str(prior)
        elif target.exists():
            raise ValueError(f'Preserve unrelated skill directory or file: {name}')
        else:
            previous[name] = None
    return previous


def install(payload, apply=False, root=ROOT, skills=SKILLS):
    contents = validate(payload)
    manifest, revision = payload['manifest'], payload['revision']
    for path in (root, root / 'releases', skills):
        directory(path)
    previous = previous_links(manifest['skills'], root, skills)
    release = root / 'releases' / revision
    if release.exists() or release.is_symlink():
        verify_release(release, manifest)
    result = {'mode': 'apply' if apply else 'dry-run', 'revision': revision,
              'release': str(release), 'skills': manifest['skills'], 'files': len(contents),
              'bytes': sum(map(len, contents.values())), 'previous_links': previous}
    if not apply:
        return result
    for path in (root, root / 'releases', skills):
        directory(path, create=True)
    # A single writer lock covers release creation and link replacement.
    import fcntl
    lock_path = root / '.sync.lock'
    with os.fdopen(os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600), 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if previous_links(manifest['skills'], root, skills) != previous:
            raise ValueError('Managed skills changed during preparation; preview again')
        if release.exists():
            verify_release(release, manifest)
        else:
            pending = Path(tempfile.mkdtemp(prefix='.pending-', dir=root / 'releases'))
            for relative, content in contents.items():
                path = pending / relative
                path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                path.write_bytes(content)
                path.chmod(0o500 if manifest['files'][relative]['executable'] else 0o400)
            (pending / 'manifest.json').write_bytes(encoded(manifest))
            (pending / 'manifest.json').chmod(0o400)
            for path in sorted(pending.rglob('*'), reverse=True):
                if path.is_dir():
                    path.chmod(0o500)
            pending.chmod(0o500)
            os.rename(pending, release)
        receipt = encoded({'revision': revision, 'previous_links': previous})
        backup = root / f'links-before-{digest(receipt)}.json'
        if backup.exists():
            if backup.is_symlink() or backup.read_bytes() != receipt:
                raise ValueError('Retained skill rollback record differs')
        else:
            with backup.open('xb') as stream:
                stream.write(receipt)
            backup.chmod(0o600)
        for name in manifest['skills']:
            with tempfile.TemporaryDirectory(prefix='.link-', dir=skills) as temporary:
                link = Path(temporary) / name
                link.symlink_to(release / name)
                os.replace(link, skills / name)
        verify_release(release, manifest)
        if previous_links(manifest['skills'], root, skills) != {name: str(release / name) for name in manifest['skills']}:
            raise ValueError('Skill activation readback failed')
        result['rollback_record'] = str(backup)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path.home() / '.codex/skills')
    parser.add_argument('--skill', choices=PORTABLE, action='append', help='Repeat to select skills; default is the portable coding/documentation cohort')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--dry-run', action='store_true', help='Validate source and remote destinations without changing either (default)')
    mode.add_argument('--apply', action='store_true')
    parser.add_argument('--receive', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.receive:
        if (os.getuid() != 1000 or socket.gethostname() != 'codex-dev' or
                not Path('/workspace').is_mount() or
                (Path.home() / '.codex').resolve(strict=True) != Path('/workspace/codex-state')):
            raise ValueError('Expected codex on VM116 with canonical mounted Codex state')
        raw = sys.stdin.buffer.read(LIMIT * 2 + 1)
        if len(raw) > LIMIT * 2:
            raise ValueError('Skill transport exceeds limit')
        print(json.dumps(install(json.loads(raw), apply=args.apply), sort_keys=True))
        return
    payload = build(args.source, args.skill or PORTABLE)
    # SSH stdin carries the bounded payload; no shell interpolation of file contents.
    command = 'python3 -c ' + shlex.quote(Path(__file__).read_text()) + ' --receive'
    if args.apply:
        command += ' --apply'
    completed = subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
                                'codex-dev', command], input=encoded(payload),
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if completed.returncode:
        # Only expose our structured, content-free validation error, never raw SSH diagnostics.
        try:
            reason = json.loads(completed.stdout)['error']
        except (ValueError, KeyError, TypeError):
            reason = 'SSH transport failed; inspect private connectivity and host-key trust'
        raise ValueError(f'Remote skill validation/sync failed: {reason}')
    result = json.loads(completed.stdout)
    if result.get('revision') != payload['revision']:
        raise ValueError('Remote skill revision readback differs')
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        reason = str(error) if isinstance(error, ValueError) else type(error).__name__
        if '--receive' in sys.argv:
            print(json.dumps({'error': reason}))
        else:
            print(f'Skill sync failed: {reason}', file=sys.stderr)
        raise SystemExit(1)
