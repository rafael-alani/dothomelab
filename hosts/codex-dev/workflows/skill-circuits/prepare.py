#!/usr/bin/env python3
"""Prepare and operate one private, bounded VM116 Skill Circuits environment."""
import argparse
from contextlib import contextmanager
import datetime
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import subprocess
import tempfile

BASE = Path('/workspace/development/skill-circuits')
REPOS = Path('/workspace/repos')
ARTIFACTS = Path('/workspace/tools/skill-circuits/artifacts')
CORE_SHA = '918e66364a2c219d117683ad2419e8106910aa13'
INITIAL_SKILLS_SHA = '36d5ac3eb7e0bc795d0e14132f7bdabfb9e5755f'
DOCKER = ('docker', '--host', 'unix:///var/run/docker.sock')
JAVA_IMAGE = 'gradle@sha256:607055593f1acc874a98aa7c1cb5adb414b3879bb0a5e1e7240180020fb97277'
NODE_IMAGE = 'node@sha256:af02d57b57719b9657a45199a79264a9437940cd55b3c7b3fc99615654f124a0'
DATABASE_IMAGE = 'mysql@sha256:92dc869678019f65d761155dacac660a904f6245bfe1b7997da0a73b2bfc68c9'
SOURCE_CONTRACTS = {
    'end_to_end/compose.yml': 'ef265ecee20206faf06ac82b265a1f2f36baf9e979960e7dae57f0546385b9f7',
    'docker/Dockerfile': 'df65cb213dae56571172f30b465b4c1d641c1fc7c75540c9ef57f8d784c5a8ae',
    'docker/labracore/Dockerfile': 'e794c847c4f37839ed8e8e1dd396c82652db406d7bb0ecc620316826001ad394',
    'docker/application.yaml': '4121759f43407936474831e8026dc7470c366402cb7fa1c540c17e9806bd2fac',
    'docker/labracore/application.yaml': 'ff7b003146ff8436f1e18b6a8d5568856c3e74c97533b4919c350fdcd71c1a9c',
    'end_to_end/src/test/resources/application.properties': '529278420ac2119585c3667f35c3593ec769c244104f48ee759f64af7a6159ce',
}
ADAPTER = Path(__file__).resolve().parents[3] / 'staging/previews/labrador/prepare.py'
spec = importlib.util.spec_from_file_location('labrador_adapter', ADAPTER)
adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)
proxy_spec = importlib.util.spec_from_file_location('skill_circuits_proxy', Path(__file__).with_name('proxy.py'))
proxy = importlib.util.module_from_spec(proxy_spec)
proxy_spec.loader.exec_module(proxy)


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def git(source, *args):
    return subprocess.check_output(['git', '-c', f'safe.directory={source}', '-C', str(source), *args])


def user_owned(path):
    if os.geteuid() == 0:
        os.chown(path, 1000, 1000)


def readable_copy(directory):
    # Only newly copied nonsecret inputs; never original source or persistent data.
    for path in [directory, *directory.rglob('*')]:
        path.chmod(0o755 if path.is_dir() or path.stat().st_mode & 0o111 else 0o644)
        user_owned(path)


def write_json(path, value, *, exclusive=False):
    temporary = None
    target = path
    if not exclusive:
        descriptor, name = tempfile.mkstemp(prefix='.' + path.name + '-', dir=path.parent)
        os.close(descriptor)
        temporary = target = Path(name)
    try:
        with target.open('x' if exclusive else 'w') as stream:
            json.dump(value, stream, indent=2)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        target.chmod(0o600)
        user_owned(target)
        if temporary:
            os.replace(temporary, path)
    finally:
        if temporary and temporary.exists():
            temporary.unlink()


def scoped(path, parent, *, direct=False):
    path = Path(path).absolute()
    if path != path.resolve() or not path.is_relative_to(parent) or path == parent:
        raise ValueError(f'Expected a nonsymlink path below {parent}')
    if direct and (path.parent != parent or not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,40}', path.name)):
        raise ValueError('Use one new environment name below ' + str(parent))
    return path


def checked_inputs(artifacts, source):
    manifest = json.loads((artifacts / 'manifest.json').read_text())
    if manifest.get('coreSha') != CORE_SHA:
        raise ValueError('The exact upstream Core 918e6636 dependency bundle is required')
    for name in manifest['coreSource']:
        scoped(artifacts / 'core-source' / name, artifacts / 'core-source')
    if set(manifest['dependencies']) != {'core', 'skills'}:
        raise ValueError('Both exact Core and Skills dependency sets are required')
    for app, entries in manifest['dependencies'].items():
        for entry in entries:
            if Path(entry['name']).name != entry['name'] or not entry['name'].endswith('.jar'):
                raise ValueError('Dependency names must be plain filenames')
            scoped(artifacts / 'dependencies' / app / entry['name'], artifacts / 'dependencies' / app)
    adapter.checked_artifacts(artifacts)
    if adapter.digest(artifacts / 'core-source/build.gradle.kts') not in manifest.get('coreBuildContracts', []):
        raise ValueError('Core source does not match its resolved dependency contract')
    if adapter.digest(source / 'build.gradle.kts') not in manifest['skillsBuildContracts']:
        raise ValueError('Skills build changed; resolve a matching dependency bundle first')
    return manifest


def copy_inputs(artifacts, destination, manifest):
    """Make only verified nonsecret build inputs readable inside bounded bind mounts."""
    files = {'core-source/' + name: checksum for name, checksum in manifest['coreSource'].items()}
    for app, entries in manifest['dependencies'].items():
        files.update({'dependencies/' + app + '/' + entry['name']: entry['sha256'] for entry in entries})
    files['manifest.json'] = adapter.digest(artifacts / 'manifest.json')
    destination.mkdir(mode=0o700)
    for name, expected in files.items():
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(artifacts / name, target)
        if adapter.digest(target) != expected:
            raise ValueError('Build input changed while copying: ' + name)
    readable_copy(destination)


def snapshot(source, destination):
    """Copy tracked working bytes, including edits, without ignored inputs or Git state."""
    head = git(source, 'rev-parse', 'HEAD').decode().strip()
    before = git(source, 'status', '--porcelain=v1').decode()
    index = git(source, 'ls-files', '--stage', '-z')
    entries = index.split(b'\0')
    files = []
    for entry in filter(None, entries):
        metadata, raw_name = entry.split(b'\t', 1)
        mode, _, stage = metadata.split()
        name = os.fsdecode(raw_name)
        if stage != b'0' or mode not in (b'100644', b'100755'):
            raise ValueError('Resolve conflicts/submodules/symlinks before building: ' + name)
        path = scoped(source / name, source)
        if path.exists():
            if not path.is_file():
                raise ValueError('Expected tracked regular file: ' + name)
            with path.open('rb') as stream:
                if stream.read(80).startswith(b'version https://git-lfs.github.com/spec/v1'):
                    raise ValueError('Resolve Git LFS inputs explicitly before building: ' + name)
            files.append((name, path))
    untracked = git(source, 'ls-files', '--others', '--exclude-standard', '-z')
    if untracked:
        raise ValueError('Add intended new source with git add before building; untracked files are not copied')
    destination.mkdir(mode=0o700)
    hashes = {}
    for name, path in files:
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        hashes[name] = adapter.digest(target)
        if adapter.digest(path) != hashes[name]:
            raise ValueError('Source changed during snapshot; retain the failed generation')
    if (before != git(source, 'status', '--porcelain=v1').decode()
            or head != git(source, 'rev-parse', 'HEAD').decode().strip()
            or index != git(source, 'ls-files', '--stage', '-z')):
        raise ValueError('Source changed during snapshot; retain the failed generation')
    if any(not path.is_file() or adapter.digest(path) != hashes[name] for name, path in files):
        raise ValueError('Source changed during snapshot; retain the failed generation')
    readable_copy(destination)
    return {'head': head, 'gitStatus': before, 'indexSha256': hashlib.sha256(index).hexdigest(),
            'trackedHashes': hashes}


def initialize(directory, source, artifacts):
    if os.geteuid() != 0:
        raise ValueError('Initial allocation needs the operator to set only the new MySQL directory owner')
    if not os.path.ismount('/workspace'):
        raise ValueError('Canonical /workspace mount is required')
    directory = scoped(directory, BASE, direct=True)
    source = scoped(source, REPOS)
    artifacts = scoped(artifacts, ARTIFACTS)
    if directory.exists():
        raise ValueError('Preserve existing environment; use build/start/status/stop instead')
    if git(source, 'rev-parse', 'HEAD').decode().strip() != INITIAL_SKILLS_SHA:
        raise ValueError('Initial acceptance source must be the selected Mac revision 36d5ac3e')
    manifest = checked_inputs(artifacts, source)
    for path in (BASE.parent, BASE):
        if not path.exists():
            path.mkdir(mode=0o700)
            user_owned(path)
    lock = BASE / '.build.lock'
    if not lock.exists():
        lock.touch(mode=0o600)
        user_owned(lock)
    directory.mkdir(mode=0o700)
    user_owned(directory)
    copy_inputs(artifacts, directory / 'inputs', manifest)
    for name in ('mysql', 'seed-state', 'builds'):
        path = directory / name
        path.mkdir(mode=0o700)
        # The capability-free combined app runs as UID0 and writes its seed marker.
        owner = {'mysql': 999, 'seed-state': 0, 'builds': 1000}[name]
        os.chown(path, owner, owner)
    envfile = directory / 'runtime.env'
    with envfile.open('x') as stream:
        stream.write('PREVIEW_DB_ROOT_PASSWORD=' + secrets.token_hex(24) + '\n')
    envfile.chmod(0o600)
    user_owned(envfile)
    write_json(directory / 'environment.json', {
        'format': 1, 'source': str(source), 'artifacts': str(artifacts),
        'artifactsSha256': adapter.digest(artifacts / 'manifest.json'),
        'project': 'vm116-skills-' + directory.name, 'current': None,
        'runtimeOwners': {'mysql': '999:999', 'seed-state': '0:0', 'source-copies': '1000:1000'},
    }, exclusive=True)
    return directory


def state_for(directory):
    directory = scoped(directory, BASE, direct=True)
    state = json.loads((directory / 'environment.json').read_text())
    if state.get('format') != 1 or state['project'] != 'vm116-skills-' + directory.name:
        raise ValueError('Unexpected environment identity')
    scoped(state['source'], REPOS)
    artifacts = scoped(state['artifacts'], ARTIFACTS)
    if adapter.digest(artifacts / 'manifest.json') != state['artifactsSha256']:
        raise ValueError('Retain the original dependency bundle; it changed after preparation')
    if adapter.digest(directory / 'inputs/manifest.json') != state['artifactsSha256']:
        raise ValueError('The prepared build-input manifest changed')
    return state


@contextmanager
def operation_lock():
    with (BASE / '.build.lock').open('r+') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('Another Skill Circuits build/start/stop is active') from None
        yield


def running_projects():
    return set(output(*DOCKER, 'ps', '--filter', 'label=io.vm116.skill-circuits.role=app',
                      '--format', '{{.Label "com.docker.compose.project"}}').splitlines())


def vm_overlay(directory, source, image):
    text = adapter.overlay(directory, source, 18084, '127.0.0.1', image, '1792m', 2, DATABASE_IMAGE)
    text = text.replace('JAVA_TOOL_OPTIONS: "-XX:MaxRAMPercentage=35 -XX:ActiveProcessorCount=2"',
                        'JAVA_TOOL_OPTIONS: "-Xmx384m -XX:ActiveProcessorCount=1"\n      SENTRY_DSN: ""')
    text = text.replace('      wud.watch: "false"\n    healthcheck:',
                        '      wud.watch: "false"\n      io.vm116.skill-circuits.role: app\n    healthcheck:')
    text = re.sub(r'    mem_limit: (\S+)', r'    mem_limit: \1\n    memswap_limit: \1', text)
    return text + 'networks:\n  default:\n    internal: true\n'


def compose(directory, state, generation):
    generation = scoped(generation, directory / 'builds', direct=True)
    return [*DOCKER, 'compose', '--project-name', state['project'],
            '--env-file', str(directory / 'runtime.env'),
            '-f', str(generation / 'source/end_to_end/compose.yml'),
            '-f', str(generation / 'compose.override.yaml')]


def check_source_contract(source):
    for name, expected in SOURCE_CONTRACTS.items():
        path = scoped(source / name, source)
        if adapter.digest(path) != expected:
            raise ValueError('Deployment contract changed; review before building/starting: ' + name)


def check_runtime_contract(directory, state, generation):
    source = generation / 'source'
    check_source_contract(source)
    provenance = json.loads((generation / 'build-provenance.json').read_text())
    image = provenance['images']['skills']
    if not re.fullmatch(re.escape('branchline-skills:' + state['project']) + r'-[0-9a-f]{8}', image):
        raise ValueError('Unexpected owned application image identity')
    override = scoped(generation / 'compose.override.yaml', generation)
    if override.read_text() != vm_overlay(directory, source, image):
        raise ValueError('Generated Compose policy changed; retain it for review, do not start')
    return image


def build(directory, state):
    if running_projects():
        raise ValueError('Stop the VM116 Skill Circuits app before building; its database is retained')
    generation = directory / 'builds' / ('build-' + datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d%H%M%S') + '-' + secrets.token_hex(4))
    generation.mkdir(mode=0o700)
    user_owned(generation)
    source = generation / 'source'
    source_receipt = snapshot(Path(state['source']), source)
    write_json(generation / 'source.json', source_receipt, exclusive=True)
    check_source_contract(source)
    artifacts = directory / 'inputs'
    manifest = checked_inputs(artifacts, source)
    adapter.run(*DOCKER, 'pull', DATABASE_IMAGE)
    if not (directory / 'core-seed').exists():
        adapter.preview_seed(source, directory)
        readable_copy(directory / 'core-seed')
    identity = state['project'] + '-' + secrets.token_hex(4)
    environ = {'BRANCHLINE_SOURCE': str(source), 'BRANCHLINE_PREVIEW_DIR': str(generation),
               'LABRADOR_ARTIFACTS': str(artifacts), 'BRANCHLINE_PREVIEW_ID': identity,
               'BRANCHLINE_SHA': source_receipt['head'], 'BRANCHLINE_PORT': '18084',
               'LABRADOR_JAVA_IMAGE': JAVA_IMAGE, 'LABRADOR_NODE_IMAGE': NODE_IMAGE}
    adapter.prepare(environ, manifest=manifest, runtime_directory=directory, prepare_runtime=False,
                    preserve_schema_validation=True, javac_heap='768m', docker_command=DOCKER,
                    builder_options={'cpus': 1, 'memory': '1280m', 'memory_swap': '1280m',
                                     'user': f'{os.geteuid()}:{os.getegid()}',
                                     'identity': identity, 'docker_command': DOCKER, 'environment': {
                                         'JAVA_TOOL_OPTIONS': '-XX:ActiveProcessorCount=1',
                                         'npm_config_cache': '/tmp/npm-cache',
                                         'NODE_OPTIONS': '--max-old-space-size=768'}},
                    image_build_options=('--cpu-period=100000', '--cpu-quota=100000',
                                         '--memory=1280m', '--memory-swap=1280m', '--force-rm'),
                    image_build_env={**os.environ, 'DOCKER_BUILDKIT': '0'})
    override = generation / 'compose.override.yaml'
    override.write_text(vm_overlay(directory, source, 'branchline-skills:' + identity))
    user_owned(override)
    user_owned(generation / 'build-provenance.json')
    check_runtime_contract(directory, state, generation)
    subprocess.run([*compose(directory, state, generation), 'config', '--quiet'], check=True)
    state['current'] = generation.name
    write_json(directory / 'environment.json', state)
    return generation


def operate(action, directory, state):
    if not state['current']:
        raise ValueError('Build the prepared environment first')
    command = compose(directory, state, directory / 'builds' / state['current'])
    if action == 'start':
        image = check_runtime_contract(directory, state, directory / 'builds' / state['current'])
        if running_projects() - {state['project']}:
            raise ValueError('Another VM116 Skill Circuits app already owns the bounded runtime capacity')
        subprocess.run([*command, 'config', '--quiet'], check=True)
        subprocess.run([*command, 'up', '--detach', '--no-build', '--pull', 'never',
                        '--wait', '--wait-timeout', '900', 'database', 'skills'], check=True)
        proxy.start(directory, state['project'], image)
    elif action == 'stop':
        proxy.stop(state['project'])
        subprocess.run([*command, 'stop', 'skills', 'database'], check=True)
    else:
        subprocess.run([*command, 'ps', '--all'], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'build', 'start', 'stop', 'status'))
    parser.add_argument('--directory', required=True, type=Path)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--artifacts', type=Path)
    args = parser.parse_args()
    if any(key in os.environ for key in ('DOCKER_HOST', 'DOCKER_CONTEXT', 'COMPOSE_PROFILES', 'COMPOSE_FILE', 'COMPOSE_PROJECT_NAME')):
        parser.error('Unset Docker host/context and Compose overrides; this helper operates only this VM')
    os.umask(0o077)
    if output(*DOCKER, 'info', '--format', '{{.Name}}') != 'codex-dev':
        parser.error('The local Docker daemon must identify as codex-dev')
    signal.signal(signal.SIGTERM, adapter.stop_builders)
    signal.signal(signal.SIGINT, adapter.stop_builders)
    if args.action == 'prepare':
        if not args.source or not args.artifacts:
            parser.error('prepare requires --source and --artifacts')
        initialize(args.directory, args.source, args.artifacts)
        print('Prepared persistent development state; no containers built or started.')
        return
    directory = scoped(args.directory, BASE, direct=True)
    state = state_for(directory)
    with operation_lock():
        if args.action == 'build':
            print('Built ' + str(build(directory, state)))
        else:
            operate(args.action, directory, state)


if __name__ == '__main__':
    main()
