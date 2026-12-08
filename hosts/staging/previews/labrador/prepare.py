#!/usr/bin/env python3
"""Adapt the repository's E2E Compose stack to an isolated, exact-source preview.

The dependency bundle is an explicit offline build input, never a source of app
classes. Both applications are compiled from source; project Gradle repositories
and the original Dockerfile's GitLab clone are never contacted.
"""
from pathlib import Path
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import zipfile


HERE = Path(__file__).resolve().parent
BUILDERS = {}
ADMIN_FIXTURE = """USE labracore;
START TRANSACTION;
SET @preview_admin_id = (SELECT id FROM concrete_person WHERE username = 'admin1');
INSERT INTO person (id) SELECT NULL WHERE @preview_admin_id IS NULL;
INSERT INTO concrete_person
    (id, username, display_name, number, email, external_id, default_role, account_disabled, two_fa_enabled)
SELECT LAST_INSERT_ID(), 'admin1', 'Admin 1', 900001, 'admin1@tudelft.nl', 'admin1', 5, 0, 0
WHERE @preview_admin_id IS NULL;
COMMIT;
"""

DEVELOPMENT_STARTUP = r"""#!/bin/bash
set -eu
pids=""
trap 'kill $pids 2>/dev/null || true' EXIT
trap 'exit 143' TERM INT

seed_profile() {
    local app="$1" profile="$2"
    if [ ! -f "/preview-state/$app-development-seeded" ]; then
        if [ -f /preview-state/core-seeded ] || [ -f "/preview-state/$app-development-started" ]; then
            echo "Refusing to reseed an old or partially initialized preview; restart it through Branchline." >&2
            exit 1
        fi
        touch "/preview-state/$app-development-started"
        profile="$profile,$3"
    fi
    printf '%s' "$profile"
}

wait_ready() {
    local pid="$1" url="$2"
    for attempt in {1..180}; do
        kill -0 "$pid" 2>/dev/null || return 1
        if curl -fsS --max-time 3 "$url" >/dev/null 2>&1; then return 0; fi
        sleep 3
    done
    return 1
}

core_profile=$(seed_profile core preview development)
cd /var/www/labracore
java -Dspring.profiles.active="$core_profile" -jar labracore.jar &
core_pid=$!
pids="$core_pid"
wait_ready "$core_pid" http://localhost:8082/api-docs
if [ ! -f /preview-state/core-development-seeded ]; then
    mysql -h database -u root < /initdb.d/01_apikey.sql
    touch /preview-state/core-development-seeded
    # Development also bypasses API authentication; use it only to initialize.
    kill "$core_pid"
    wait "$core_pid" || true
    java -Dspring.profiles.active=preview -jar labracore.jar &
    core_pid=$!
    pids="$core_pid"
    wait_ready "$core_pid" http://localhost:8082/api-docs
fi

skills_profile=$(seed_profile skills e2e development-data)
cd /var/www/skills
if [ ! -f /preview-state/skills-development-seeded ]; then
    # Migrate first: the historical fixture's 2078 deadline exceeds TIMESTAMP.
    java -Dspring.profiles.active=e2e -jar skills.jar --server.address=127.0.0.1 &
    skills_pid=$!
    pids="$core_pid $skills_pid"
    wait_ready "$skills_pid" http://localhost:8084/
    kill "$skills_pid"
    wait "$skills_pid" || true
    mysql -h database -u root -e 'ALTER TABLE skills.checkpoint MODIFY deadline DATETIME NOT NULL'
fi
java -Dspring.profiles.active="$skills_profile" -jar skills.jar &
skills_pid=$!
pids="$pids $skills_pid"
wait_ready "$skills_pid" http://localhost:8084/
[ -f /preview-state/skills-development-seeded ] || touch /preview-state/skills-development-seeded
wait -n "$core_pid" "$skills_pid"
exit 1
"""


@contextmanager
def build_lock():
    # Both repository runners share the same bounded builder capacity.
    with open('/run/branchline-preview/build.lock', 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def preview_seed(source, directory, *, development_data=False):
    seed = directory / 'core-seed'
    if not development_data:
        shutil.copytree(source / 'end_to_end/src/test/resources/mysql/1_after_labracore',
                        seed, dirs_exist_ok=True)
        (seed / '99_preview_admin.sql').write_text(ADMIN_FIXTURE)
        return
    seed.mkdir(parents=True, exist_ok=True)
    # Domain data comes from the applications' development loaders, not E2E SQL.
    api = source / 'end_to_end/src/test/resources/mysql/1_after_labracore/01_apikey.sql'
    (seed / api.name).write_text(api.read_text().replace('PROGRARM_READ', 'PROGRAM_READ'))


def stop_builders(*_):
    for name, docker_command in list(BUILDERS.items()):
        subprocess.run([*docker_command, 'stop', '--time', '1', name], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=5)
    if _:
        raise SystemExit(128 + _[0])


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*command, cwd=None, env=None):
    subprocess.run(command, cwd=cwd, check=True, env=env)


def change(text, pattern, replacement):
    result, count = re.subn(pattern, replacement, text, flags=re.M)
    if count != 1:
        raise ValueError('Unsupported application Dockerfile: expected one ' + pattern)
    return result


def checked_artifacts(root):
    manifest = json.loads((root / 'manifest.json').read_text())
    for app, entries in manifest['dependencies'].items():
        for entry in entries:
            if digest(root / 'dependencies' / app / entry['name']) != entry['sha256']:
                raise ValueError('Dependency checksum mismatch: ' + entry['name'])
    for name, expected in manifest['coreSource'].items():
        if digest(root / 'core-source' / name) != expected:
            raise ValueError('LabraCore source checksum mismatch: ' + name)
    return manifest


def manifest_bytes(main, libraries):
    # JAR manifests require byte-wrapped continuation lines, including Class-Path.
    lines = ['Manifest-Version: 1.0', 'Main-Class: ' + main,
             'Class-Path: ' + ' '.join('lib/' + name for name in libraries)]
    output = bytearray()
    for line in lines:
        data = line.encode('utf-8')
        output += data[:70] + b'\r\n'
        data = data[70:]
        while data:
            output += b' ' + data[:69] + b'\r\n'
            data = data[69:]
    return bytes(output) + b'\r\n'


def builder(image, mounts, command, network='none', memory='2g', cpus=2,
            environment=None, identity=None, memory_swap=None, docker_command=('docker',), user='0:0'):
    name = 'bl-build-' + secrets.token_hex(8)
    args = [*docker_command, 'run', '--rm', '--name', name, '--network', network, '--cpus=' + str(cpus),
            '--memory=' + memory, '--pids-limit=256', '--cap-drop=ALL',
            '--security-opt=no-new-privileges', '--user=' + user]
    args += ['--label', 'io.branchline.preview=' + (identity or os.environ['BRANCHLINE_PREVIEW_ID'])]
    if memory_swap:
        args += ['--memory-swap=' + memory_swap]
    for key, value in (environment or {}).items():
        args += ['--env', key + '=' + value]
    for source, target, readonly in mounts:
        args += ['--mount', f'type=bind,source={source},target={target}' + (',readonly' if readonly else '')]
    BUILDERS[name] = docker_command
    try:
        run(*args, image, *command)
    finally:
        subprocess.run([*docker_command, 'stop', '--time', '1', name], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=5)
        BUILDERS.pop(name, None)


def compile_app(source, output, artifacts, app, manifest, java_image, *,
                builder_options=None, javac_heap='1024m'):
    classes = output / 'classes'
    classes.mkdir(parents=True, exist_ok=True)
    sources = sorted(source / name for name in manifest['coreSource'] if name.startswith('src/main/java/') and name.endswith('.java')) if app == 'core' else sorted((source / 'src/main/java').rglob('*.java'))
    if not sources:
        raise ValueError('No Java sources for ' + app)
    entries = manifest['dependencies'][app]
    def selected(configuration):
        return [entry['name'] for entry in entries
                if 'configurations' not in entry or configuration in entry['configurations']]
    names = selected('runtimeClasspath')
    source_args = ['"/source/' + str(p.relative_to(source)).replace('\\', '\\\\').replace('"', '\\"') + '"' for p in sources]
    if any('\n' in name or '\r' in name for name in source_args):
        raise ValueError('Newlines in Java source paths are not supported')
    (output / 'sources.txt').write_text('\n'.join(source_args) + '\n')
    libraries = ':'.join('/dependencies/' + name for name in selected('compileClasspath'))
    processors = selected('annotationProcessor')
    processor_args = []
    if any('configurations' in entry for entry in entries):
        processor_args = (['-processorpath', ':'.join('/dependencies/' + name for name in processors)]
                          if processors else ['-proc:none'])
    builder(java_image, [(source, '/source', True), (output, '/output', False),
                        (artifacts / 'dependencies' / app, '/dependencies', True)],
            ['javac', '-J-Xmx' + javac_heap, '--release', '21', '-parameters', '-Xmaxwarns', '3', *processor_args,
             '-cp', libraries, '-d', '/output/classes', '@/output/sources.txt'],
            **(builder_options or {}))
    resources = [source / name for name in manifest['coreSource'] if name.startswith('src/main/resources/')] if app == 'core' else (source / 'src/main/resources').rglob('*')
    for resource in resources:
        if resource.is_file() and not resource.name.startswith('application'):
            destination = classes / resource.relative_to(source / 'src/main/resources')
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(resource, destination)
    version = re.search(r'^version\s*=\s*"([^"]+)"', (source / 'build.gradle.kts').read_text(), re.M)
    meta = classes / 'META-INF/build-info.properties'
    meta.parent.mkdir(parents=True, exist_ok=True)
    meta.write_text(f'build.artifact={app}\nbuild.name={app}\nbuild.version={version.group(1) if version else "preview"}\n')
    libdir = output / 'context/build/preview-libs'
    libdir.mkdir(parents=True, exist_ok=True)
    for name in names:
        shutil.copy2(artifacts / 'dependencies' / app / name, libdir / name)
    return names


def package_app(output, main, libraries):
    jar = output / 'context/build/libs/application.jar'
    jar.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(jar, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('META-INF/MANIFEST.MF', manifest_bytes(main, libraries))
        for resource in sorted((output / 'classes').rglob('*')):
            # Spring discovers package roots through directory resources. JARs
            # with class files alone load Main but silently lose component scans.
            if resource.is_dir():
                archive.write(resource, str(resource.relative_to(output / 'classes')) + '/')
            elif resource.is_file() and str(resource.relative_to(output / 'classes')) != 'META-INF/MANIFEST.MF':
                archive.write(resource, str(resource.relative_to(output / 'classes')))


def frontend(source, output, node_image, *, builder_options=None):
    target = output / 'frontend'
    shutil.copytree(source / 'frontend', target, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns('node_modules', 'build', 'dist', '.env*', '.npmrc'))
    lock = json.loads((target / 'package-lock.json').read_text())
    for entry in lock.get('packages', {}).values():
        resolved = entry.get('resolved', '')
        if resolved and not resolved.startswith('https://registry.npmjs.org/'):
            raise ValueError('Frontend dependency is outside the approved public npm registry')
    assets = output / 'frontend-assets'
    assets.mkdir(exist_ok=True)
    mounts = [(target, '/frontend', False), (assets, '/assets', False)]
    builder(node_image, mounts, ['npm', '--prefix', '/frontend', 'ci', '--ignore-scripts',
                                '--no-audit', '--no-fund', '--userconfig=/dev/null',
                                '--registry=https://registry.npmjs.org'], network='bridge',
            **(builder_options or {}))
    builder(node_image, mounts, ['sh', '-c', 'cd /frontend && node node_modules/vite/bin/vite.js build --outDir /assets'],
            **(builder_options or {}))
    shutil.copytree(assets, output / 'classes/static', dirs_exist_ok=True)


def overlay(directory, source, port, bind, image, memory, cpus, database_image='mysql:9.0.1',
            *, development_data=False):
    health = ('      test: ["CMD-SHELL", "test -f /preview-state/skills-development-seeded '
              '&& curl -fsS http://localhost:8082/api-docs >/dev/null '
              '&& curl -fsS http://localhost:8084/ >/dev/null"]\n') if development_data else ''
    # !override replaces fixed upstream ports instead of appending a second bind.
    return f'''services:
  database:
    image: {json.dumps(database_image)}
    # Historical migrations mix table-name case; use a fresh, explicitly
    # case-insensitive preview database without changing application commits.
    command: ["--lower-case-table-names=1"]
    ports: !override []
    environment:
      MYSQL_ALLOW_EMPTY_PASSWORD: null
      MYSQL_ROOT_PASSWORD: ${{PREVIEW_DB_ROOT_PASSWORD:?}}
    volumes:
      - {json.dumps(str(directory / 'mysql') + ':/var/lib/mysql')}
      - {json.dumps(str(source / 'end_to_end/src/test/resources/mysql/0_before_start') + ':/docker-entrypoint-initdb.d:ro')}
    user: "999:999"
    restart: unless-stopped
    mem_limit: 768m
    cpus: 1
    pids_limit: 256
    cap_drop: [ALL]
    security_opt: [no-new-privileges:true]
    labels:
      wud.watch: "false"
  jaeger:
    profiles: [tracing]
    ports: !override []
    mem_limit: 256m
    cpus: 0.5
    pids_limit: 128
    cap_drop: [ALL]
    security_opt: [no-new-privileges:true]
    labels:
      wud.watch: "false"
  skills:
    image: {image}
    ports: !override
      - {json.dumps(f'{bind}:{port}:8084')}
    links: !override [database]
    environment:
      MYSQL_PWD: ${{PREVIEW_DB_ROOT_PASSWORD:?}}
      OTEL_SDK_DISABLED: "true"
      JAVA_TOOL_OPTIONS: "-XX:MaxRAMPercentage=35 -XX:ActiveProcessorCount=2"
    volumes:
      - {json.dumps(str(directory / 'seed-state') + ':/preview-state')}
      - {json.dumps(str(source / 'end_to_end/src/test/resources/application.properties') + ':/var/www/skills/application-e2e.properties:ro')}
      - {json.dumps(str(directory / 'core-seed') + ':/initdb.d:ro')}
    init: true
    tmpfs:
      - /home/gradle/.gradle:size=16m
    restart: unless-stopped
    mem_limit: {memory}
    cpus: {cpus}
    pids_limit: 256
    cap_drop: [ALL]
    security_opt: [no-new-privileges:true]
    labels:
      wud.watch: "false"
    healthcheck:
{health}\
      # Both applications migrate fresh schemas before Skills can serve HTTP.
      start_period: 600s
      interval: 5s
      timeout: 5s
      retries: 30
'''


def prepare(environ=os.environ, *, core_source=None, manifest=None,
            builder_options=None, javac_heap='1024m', image_build_options=(),
            image_build_env=None, preserve_schema_validation=False,
            runtime_directory=None, prepare_runtime=True, docker_command=('docker',)):
    source = Path(environ['BRANCHLINE_SOURCE']).resolve()
    directory = Path(environ['BRANCHLINE_PREVIEW_DIR']).resolve()
    runtime = Path(runtime_directory).resolve() if runtime_directory else directory
    artifacts = Path(environ['LABRADOR_ARTIFACTS']).resolve()
    identifier = environ['BRANCHLINE_PREVIEW_ID']
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,80}', identifier):
        raise ValueError('Invalid preview identity')
    port = int(environ['BRANCHLINE_PORT'])
    if not 1024 <= port <= 65535:
        raise ValueError('Invalid preview port')
    manifest = checked_artifacts(artifacts) if manifest is None else manifest
    if digest(source / 'build.gradle.kts') not in manifest['skillsBuildContracts']:
        raise ValueError('This branch changes the Java build contract; prepare a matching offline dependency bundle')
    java_image = environ.get('LABRADOR_JAVA_IMAGE', 'gradle:jdk21')
    node_image = environ.get('LABRADOR_NODE_IMAGE', 'node:24-trixie-slim')
    # Pulls are explicit and precede network-disabled compilation.
    run(*docker_command, 'pull', java_image)
    run(*docker_command, 'pull', node_image)
    core = directory / 'build-core'
    skills = directory / 'build-skills'
    for folder in [core, skills]:
        folder.mkdir(parents=True, exist_ok=True)
    seed_mode = environ.get('LABRADOR_SEED_MODE', 'e2e')
    if seed_mode not in ('e2e', 'development'):
        raise ValueError('Unsupported Labrador seed mode')
    if prepare_runtime:
        for folder in [runtime / 'mysql', runtime / 'seed-state']:
            folder.mkdir(parents=True, exist_ok=True)
        os.chown(runtime / 'mysql', 999, 999)
        preview_seed(source, runtime, development_data=seed_mode == 'development')
    options = {'builder_options': builder_options, 'javac_heap': javac_heap}
    core_libraries = compile_app(core_source or artifacts / 'core-source', core, artifacts, 'core', manifest, java_image, **options)
    package_app(core, 'nl.tudelft.labracore.LabracoreApplication', core_libraries)
    skills_libraries = compile_app(source, skills, artifacts, 'skills', manifest, java_image, **options)
    frontend(source, skills, node_image, builder_options=builder_options)
    package_app(skills, 'nl.tudelft.skills.SkillCircuitsApplication', skills_libraries)

    core_image = 'branchline-labracore:' + identifier
    skills_image = 'branchline-skills:' + identifier
    core_docker = (source / 'docker/labracore/Dockerfile').read_text()
    core_docker = change(core_docker, r'^FROM .*$', 'FROM ' + java_image)
    core_docker = change(core_docker, r'^RUN git clone .*$', 'COPY build/libs/application.jar /var/www/labracore/labracore.jar\nCOPY build/preview-libs /var/www/labracore/lib')
    # Public base images vary in Debian/Ubuntu packaging; default-mysql-client is
    # the Debian package while Ubuntu provides mysql-client.
    core_docker = change(core_docker, r'^RUN apt update && apt install mysql-client -y$', 'RUN apt-get update && (apt-get install -y --no-install-recommends mysql-client curl || apt-get install -y --no-install-recommends default-mysql-client curl)')
    if 'gitlab' in core_docker.lower():
        raise ValueError('Unsupported Docker recipe still references GitLab')
    (core / 'context/Dockerfile').write_text(core_docker)
    shutil.copy2(source / 'docker/labracore/application.yaml', core / 'context/application.yaml')
    run(*docker_command, 'build', *image_build_options, '--tag', core_image, str(core / 'context'), env=image_build_env)

    skills_docker = (source / 'docker/Dockerfile').read_text()
    skills_docker = change(skills_docker, r'^FROM .*$', 'FROM ' + core_image)
    skills_docker = change(skills_docker, r'^COPY build/libs/\*\.jar /var/www/skills/skills.jar$', 'COPY build/libs/application.jar /var/www/skills/skills.jar\nCOPY build/preview-libs /var/www/skills/lib')
    # Compiled frontend assets need no Node runtime. Seed each application once,
    # after its schema migrations, and retain the original health command.
    skills_docker = re.sub(r'^RUN curl -fsSL https://deb.nodesource.com/[^\n]+\n\s*&& apt install -y nodejs\n', '', skills_docker, flags=re.M)
    if seed_mode == 'development':
        skills_docker = change(skills_docker, r'^CMD \\\n(?:[^\n]*\\\n)*[^\n]*',
                               'COPY preview-start.sh /var/www/preview-start.sh\nCMD ["/bin/bash", "/var/www/preview-start.sh"]')
        (skills / 'context/preview-start.sh').write_text(DEVELOPMENT_STARTUP)
    else:
        skills_docker = change(skills_docker, r'for sqlfile in /initdb.d/\*; do mysql -h database -u root < "\$sqlfile"; done', 'if [ ! -f /preview-state/core-seeded ]; then for sqlfile in /initdb.d/*; do mysql -h database -u root < "$sqlfile" || exit 1; done; touch /preview-state/core-seeded; fi')
    if 'gitlab' in skills_docker.lower():
        raise ValueError('Unsupported Docker recipe still references GitLab')
    (skills / 'context/Dockerfile').write_text(skills_docker)
    (skills / 'context/docker').mkdir(exist_ok=True)
    # Preserve Core validation. Only Skills has the historical MySQL boolean
    # mismatch; its preview schema remains entirely owned by Liquibase.
    skills_config = (source / 'docker/application.yaml').read_text()
    if not preserve_schema_validation:
        skills_config = change(skills_config, r'^      ddl-auto: validate$', '      ddl-auto: none')
    (skills / 'context/docker/application.yaml').write_text(skills_config)
    run(*docker_command, 'build', *image_build_options, '--tag', skills_image, str(skills / 'context'), env=image_build_env)

    envfile = runtime / 'runtime.env'
    if not envfile.exists():
        descriptor = os.open(envfile, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, 'w') as stream:
            stream.write('PREVIEW_DB_ROOT_PASSWORD=' + secrets.token_hex(24) + '\n')
    (directory / 'compose.override.yaml').write_text(overlay(runtime, source, port,
        environ.get('LABRADOR_BIND_IP', '127.0.0.1'), skills_image,
        environ.get('LABRADOR_APP_MEMORY', '2g'), float(environ.get('LABRADOR_APP_CPUS', '2')),
        environ.get('LABRADOR_DATABASE_IMAGE', 'mysql:9.0.1'), development_data=seed_mode == 'development'))
    (directory / 'build-provenance.json').write_text(json.dumps({
        'skillsSha': environ['BRANCHLINE_SHA'], 'coreSha': manifest['coreSha'],
        'artifactsSha256': digest(artifacts / 'manifest.json'), 'recipeSha256': digest(Path(__file__)),
        'composeSha256': digest(source / 'end_to_end/compose.yml'),
        'seedMode': seed_mode,
        'images': {'skills': skills_image, 'core': core_image},
        'builderImages': {image: subprocess.check_output([*docker_command, 'image', 'inspect', '--format', '{{.Id}}', image], text=True).strip()
                          for image in [java_image, node_image]},
    }, indent=2) + '\n')


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, stop_builders)
    signal.signal(signal.SIGINT, stop_builders)
    try:
        with build_lock():
            prepare()
    except subprocess.CalledProcessError as error:
        print(f'Preview build command failed ({error.returncode}): {error.cmd[0]}', file=sys.stderr)
        raise SystemExit(error.returncode)
