#!/usr/bin/env python3
"""Scoped VM116 logical backup and isolated restore check; default action is read-only."""
import argparse
from contextlib import contextmanager
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile
import time

ENVIRONMENT = Path('/workspace/development/skill-circuits/mac-36d5-core-918e')
PROJECT = 'vm116-skills-mac-36d5-core-918e'
IMAGE = 'mysql@sha256:92dc869678019f65d761155dacac660a904f6245bfe1b7997da0a73b2bfc68c9'
CORE_SHA = '918e66364a2c219d117683ad2419e8106910aa13'
DOCKER = ('docker', '--host', 'unix:///var/run/docker.sock')
SCHEMAS = ('labracore', 'skills')
HEAVY_UNITS = ('codex-skills-build-', 'codex-skills-e2e-', 'codex-skills-core-resolve-',
               'codex-core-dependencies-', 'codex-playwright-')
INSTALLED = Path('/usr/local/lib/codex-dev/skill-circuits-backup.py')
QUERY = 'export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"; exec mysql --user=root --batch --skip-column-names --raw --execute "$1"'
DUMP = ('export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"; exec mysqldump --user=root '
        '--single-transaction --routines --events --triggers --hex-blob '
        '--set-gtid-purged=OFF --no-tablespaces --databases labracore skills')
RESTORE = 'export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"; exec mysql --user=root'


def capture(*args):
    return subprocess.check_output(args, text=True, stderr=subprocess.DEVNULL, timeout=30).strip()


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def canonical(path):
    path = Path(path).absolute()
    if path != path.resolve() or not path.is_relative_to(ENVIRONMENT):
        raise ValueError('Refusing a symlink or path outside the owned environment')
    return path


def private_directory(path):
    path = canonical(path)
    if path.exists():
        state = path.stat()
        if not path.is_dir() or state.st_uid != os.geteuid() or state.st_mode & 0o077:
            raise ValueError('Preserve unexpected recovery directory ownership or permissions')
    else:
        path.mkdir(mode=0o700)
    return path


def environment_paths():
    for path in (ENVIRONMENT, ENVIRONMENT / 'mysql', ENVIRONMENT / 'seed-state',
                 ENVIRONMENT / 'backups', ENVIRONMENT / 'restore-tests', ENVIRONMENT / 'builds'):
        canonical(path)
        if path.exists() and not path.is_dir():
            raise ValueError('Unexpected environment path type')


def child(path, parent):
    path = canonical(path)
    if path != path.resolve() or path.parent != parent or not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,60}', path.name):
        raise ValueError('Expected one new nonsymlink directory below ' + str(parent))
    return path


def atomic_json(path, value):
    canonical(path)
    private_directory(path.parent)
    descriptor, name = tempfile.mkstemp(prefix='.' + path.name + '-', dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, 'w') as stream:
            json.dump(value, stream, indent=2)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


@contextmanager
def operation_lock():
    path = ENVIRONMENT.parent / '.build.lock'
    if path != path.resolve() or not path.is_file():
        raise ValueError('Refusing an unexpected shared operation lock')
    with path.open('r+') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('An owned build/start/stop/recovery operation is active') from None
        yield


def owned_database():
    environment_paths()
    state = json.loads(canonical(ENVIRONMENT / 'environment.json').read_text())
    if state.get('format') != 1 or state.get('project') != PROJECT:
        raise ValueError('Unexpected development environment identity')
    if not state.get('current'):
        return None
    ids = capture(*DOCKER, 'ps', '--all', '--filter', 'label=com.docker.compose.project=' + PROJECT,
                  '--filter', 'label=com.docker.compose.service=database', '--format', '{{.ID}}').splitlines()
    if not ids:
        for running in capture(*DOCKER, 'ps', '--quiet').splitlines():
            if not re.fullmatch(r'[a-f0-9]{12,64}', running):
                raise ValueError('Unexpected running container identity')
            mounts = json.loads(capture(*DOCKER, 'inspect', '--format', '{{json .Mounts}}', running))
            if any(mount.get('Source') == str(ENVIRONMENT / 'mysql') and mount.get('RW') for mount in mounts):
                raise ValueError('An unexpected running container mounts the owned database directory')
        return {'container': None, 'status': 'absent', 'health': 'none'}
    if len(ids) != 1 or not re.fullmatch(r'[a-f0-9]{12,64}', ids[0]):
        raise ValueError('Expected exactly one owned database container')
    identifier = ids[0]
    template = ('{{json .Config.Labels}}\n{{json .Mounts}}\n{{json .Config.Image}}\n'
                '{{json .Image}}\n{{json .State.Status}}\n'
                '{{if .State.Health}}{{json .State.Health.Status}}{{else}}"none"{{end}}')
    labels, mounts, image, image_id, status, health = map(json.loads, capture(*DOCKER, 'inspect', '--format', template, identifier).splitlines())
    if labels.get('com.docker.compose.project') != PROJECT or labels.get('com.docker.compose.service') != 'database':
        raise ValueError('Database container labels changed')
    initializers = [mount for mount in mounts if mount.get('Destination') == '/docker-entrypoint-initdb.d']
    if len(initializers) != 1:
        raise ValueError('Expected one owned database initialization mount')
    init_directory = canonical(initializers[0]['Source'])
    relative = init_directory.relative_to(ENVIRONMENT / 'builds').parts
    if len(relative) != 8 or relative[1:] != ('source', 'end_to_end', 'src', 'test', 'resources', 'mysql', '0_before_start'):
        raise ValueError('Database initialization is outside a retained build generation')
    generation = child(ENVIRONMENT / 'builds' / relative[0], ENVIRONMENT / 'builds')
    provenance = json.loads(canonical(generation / 'build-provenance.json').read_text())
    if (not init_directory.is_dir() or provenance.get('coreSha') != CORE_SHA
            or not re.fullmatch(re.escape('branchline-skills:' + PROJECT) + r'-[0-9a-f]{8}', provenance.get('images', {}).get('skills', ''))):
        raise ValueError('Database initialization does not match an owned retained generation')
    expected = {'/var/lib/mysql': (str(ENVIRONMENT / 'mysql'), True),
                '/docker-entrypoint-initdb.d': (str(init_directory), False)}
    actual = {entry['Destination']: (entry.get('Source'), entry.get('RW')) for entry in mounts if entry.get('Type') == 'bind'}
    if len(mounts) != 2 or actual != expected:
        raise ValueError('Database mounts do not match the owned environment')
    if image != IMAGE or image_id != capture(*DOCKER, 'image', 'inspect', '--format', '{{.Id}}', IMAGE):
        raise ValueError('Database image does not match the pinned runtime')
    return {'container': identifier, 'imageId': image_id, 'status': status, 'health': health,
            'initDirectory': expected['/docker-entrypoint-initdb.d'][0], 'generation': generation.name}


def query(container, sql, log):
    result = subprocess.run([*DOCKER, 'exec', container, 'sh', '-c', QUERY, 'backup-query', sql],
                            stdout=subprocess.PIPE, stderr=log, check=True, timeout=30)
    return result.stdout.decode().strip()


def counts(container, log):
    rows = query(container, "SELECT TABLE_SCHEMA,TABLE_NAME,ENGINE FROM information_schema.TABLES "
                 "WHERE TABLE_SCHEMA IN ('labracore','skills') AND TABLE_TYPE='BASE TABLE' ORDER BY 1,2", log)
    tables = []
    for row in rows.splitlines():
        schema, table, engine = row.split('\t')
        if schema not in SCHEMAS or not re.fullmatch(r'[A-Za-z0-9_]+', table) or engine != 'InnoDB':
            raise ValueError('Only the two expected InnoDB application schemas are supported')
        tables.append((schema, table))
    if {schema for schema, _ in tables} != set(SCHEMAS):
        raise ValueError('Both initialized application schemas are required')
    sql = ' UNION ALL '.join(f"SELECT '{schema}.{table}',COUNT(*) FROM `{schema}`.`{table}`" for schema, table in tables)
    result = {}
    for row in query(container, sql, log).splitlines():
        name, count = row.split('\t')
        result[name] = int(count)
    if set(result) != {schema + '.' + table for schema, table in tables}:
        raise ValueError('Incomplete table-count result')
    return result


def fingerprints(container, log):
    table_counts = counts(container, log)
    tables = [name.split('.') for name in sorted(table_counts)]
    sql = 'CHECKSUM TABLE ' + ','.join(f'`{schema}`.`{table}`' for schema, table in tables) + ' EXTENDED'
    checksums = {}
    for row in query(container, sql, log).splitlines():
        name, checksum = row.split('\t')
        if not checksum.isdigit():
            raise ValueError('A table does not support a comparable row checksum')
        checksums[name] = int(checksum)
    if set(checksums) != set(table_counts):
        raise ValueError('Incomplete table-checksum result')
    fixture_rows = (query(container, "SELECT username,default_role FROM labracore.concrete_person "
                          "WHERE username IN ('admin1','cseteacher1') ORDER BY username", log).splitlines()
                    if 'labracore.concrete_person' in table_counts else [])
    fixtures = [row.split('\t') for row in fixture_rows]
    if any(len(row) != 2 or row[0] not in ('admin1', 'cseteacher1') or not row[1].isdigit() for row in fixtures):
        raise ValueError('Unexpected fixture-identity result')
    return {'tableCounts': table_counts, 'tableChecksums': checksums, 'fixtureRoles': fixtures}


def backup(database):
    environment_paths()
    root = private_directory(ENVIRONMENT / 'backups')
    directory = root / ('backup-' + datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d%H%M%S') + '-' + secrets.token_hex(4))
    directory.mkdir(mode=0o700)
    dump = directory / 'application.sql'
    with (directory / 'private.log').open('xb') as log:
        os.fchmod(log.fileno(), 0o600)
        before = fingerprints(database['container'], log)
        with dump.open('xb') as stream:
            os.fchmod(stream.fileno(), 0o600)
            subprocess.run([*DOCKER, 'exec', database['container'], 'sh', '-c', DUMP],
                           stdout=stream, stderr=log, check=True, timeout=180)
            stream.flush()
            os.fsync(stream.fileno())
        after = fingerprints(database['container'], log)
    if not dump.stat().st_size or before != after:
        raise ValueError('Database changed during the check or dump was empty; previous successful backup retained')
    receipt = {'status': 'complete', 'project': PROJECT, 'schemas': list(SCHEMAS), 'image': IMAGE,
               'imageId': database['imageId'], 'generation': database['generation'],
               'dumpSha256': digest(dump), **after,
               'consistency': 'single-transaction dump; before/after counts and row checksums agreed, without a write lock',
               'completedAt': datetime.datetime.now(datetime.timezone.utc).isoformat()}
    atomic_json(directory / 'receipt.json', receipt)
    latest = canonical(root / 'latest.json')
    previous = json.loads(latest.read_text()).get('current') if latest.exists() else None
    atomic_json(latest, {'current': directory.name, 'previous': previous})
    return {'backup': str(directory), 'sha256': receipt['dumpSha256'], 'tables': len(after['tableCounts'])}


def require_idle_restore():
    if capture(*DOCKER, 'ps', '--filter', 'label=com.docker.compose.project=' + PROJECT,
               '--filter', 'label=com.docker.compose.service=skills', '--format', '{{.ID}}'):
        raise ValueError('Stop only the owned application before restore testing; its database can remain running')
    if capture(*DOCKER, 'ps', '--filter', 'label=io.branchline.preview', '--format', '{{.ID}}'):
        raise ValueError('A bounded builder is still running')
    units = capture('systemctl', 'list-units', '--type=service', '--state=active,activating', '--no-legend', '--plain')
    if any(line.split()[0].startswith(HEAVY_UNITS) for line in units.splitlines() if line.split()):
        raise ValueError('A development build/test/dependency unit is still active')


def owned_restore_exists(name, data):
    ids = capture(*DOCKER, 'ps', '--all', '--filter', 'name=^/' + name + '$',
                  '--filter', 'label=io.vm116.skill-circuits.recovery=true', '--format', '{{.ID}}').splitlines()
    if not ids:
        return False
    if len(ids) != 1:
        raise ValueError('Ambiguous restore container; no cleanup attempted')
    labels, mounts, container_name, image = map(json.loads, capture(
        *DOCKER, 'inspect', '--format', '{{json .Config.Labels}}\n{{json .Mounts}}\n{{json .Name}}\n{{json .Config.Image}}', ids[0]).splitlines())
    if (container_name != '/' + name or image != IMAGE
            or labels.get('io.vm116.skill-circuits.recovery') != 'true'
            or not any(mount.get('Type') == 'bind' and mount.get('Source') == str(data)
                       and mount.get('Destination') == '/var/lib/mysql' for mount in mounts)):
        raise ValueError('Restore container ownership changed; no cleanup attempted')
    return True


def restore_test(directory, backup_directory, database):
    environment_paths()
    require_idle_restore()
    directory = child(directory, ENVIRONMENT / 'restore-tests')
    backup_directory = child(backup_directory, ENVIRONMENT / 'backups')
    private_directory(backup_directory)
    receipt = json.loads(canonical(backup_directory / 'receipt.json').read_text())
    dump = canonical(backup_directory / 'application.sql')
    if (receipt.get('status') != 'complete' or receipt.get('project') != PROJECT
            or receipt.get('schemas') != list(SCHEMAS) or receipt.get('image') != IMAGE
            or digest(dump) != receipt['dumpSha256']):
        raise ValueError('Backup identity or checksum mismatch')
    if directory.exists():
        raise ValueError('Restore target must be new; existing data is retained')
    private_directory(directory.parent)
    directory.mkdir(mode=0o700)
    data = directory / 'mysql'
    data.mkdir(mode=0o700)
    os.chown(data, 999, 999)
    envfile = directory / 'runtime.env'
    with envfile.open('x') as stream:
        os.fchmod(stream.fileno(), 0o600)
        stream.write('MYSQL_ROOT_PASSWORD=' + secrets.token_hex(24) + '\n')
    name = 'vm116-skills-restore-' + secrets.token_hex(6)
    network = name + '-net'
    succeeded = False
    result = {'backup': str(backup_directory), 'container': name, 'network': network, 'status': 'failed'}
    with (directory / 'private.log').open('xb') as log:
        os.fchmod(log.fileno(), 0o600)
        try:
            subprocess.run([*DOCKER, 'network', 'create', '--internal', '--label', 'io.vm116.skill-circuits.recovery=true', network],
                           stdout=log, stderr=log, check=True, timeout=30)
            subprocess.run([*DOCKER, 'run', '--detach', '--name', name, '--network', network,
                            '--label', 'io.vm116.skill-circuits.recovery=true', '--restart=no',
                            '--memory=768m', '--memory-swap=768m', '--cpus=1', '--pids-limit=256',
                            '--cap-drop=ALL', '--security-opt=no-new-privileges', '--user=999:999',
                            '--env-file', str(envfile), '--mount', f'type=bind,source={data},target=/var/lib/mysql',
                            '--mount', f'type=bind,source={database["initDirectory"]},target=/docker-entrypoint-initdb.d,readonly',
                            IMAGE, '--lower-case-table-names=1'], stdout=log, stderr=log, check=True, timeout=60)
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline:
                try:
                    # The entrypoint's temporary server accepts socket queries
                    # while init SQL runs, but keeps networking disabled.
                    if query(name, 'SELECT @@GLOBAL.skip_networking=0', log) == '1':
                        break
                except subprocess.SubprocessError:
                    pass
                time.sleep(1)
            else:
                raise ValueError('Isolated MySQL did not become ready; retained private log')
            with dump.open('rb') as stream:
                subprocess.run([*DOCKER, 'exec', '--interactive', name, 'sh', '-c', RESTORE],
                               stdin=stream, stdout=log, stderr=log, check=True, timeout=180)
            restored = fingerprints(name, log)
            if any(restored[key] != receipt[key] for key in ('tableCounts', 'tableChecksums', 'fixtureRoles')):
                raise ValueError('Restored counts, row checksums or fixture identities differ from the backup')
            succeeded = True
            result.update(status='restored', **restored, dumpSha256=receipt['dumpSha256'])
        finally:
            try:
                # A timed-out docker run can leave a created/running container.
                owned = owned_restore_exists(name, data)
                if owned:
                    subprocess.run([*DOCKER, 'stop', '--time', '30', name], stdout=log, stderr=log, check=True, timeout=45)
                if succeeded and owned:
                    subprocess.run([*DOCKER, 'rm', name], stdout=log, stderr=log, check=True, timeout=30)
                if succeeded:
                    subprocess.run([*DOCKER, 'network', 'rm', network], stdout=log, stderr=log, check=True, timeout=30)
                    result.update(status='passed', ownedRuntimeRemoved=True)
            except (ValueError, OSError, subprocess.SubprocessError):
                result.update(status='cleanup-error', ownedRuntimeRemoved=False)
                raise
            finally:
                result['dataRetained'] = str(data)
                atomic_json(directory / 'result.json', result)
    return {'restore': str(directory), 'status': result['status'], 'dataRetained': str(data)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', nargs='?', default='plan', choices=('plan', 'backup', 'restore-test'))
    parser.add_argument('--scheduled', action='store_true')
    parser.add_argument('--directory', type=Path)
    parser.add_argument('--backup', type=Path)
    args = parser.parse_args()
    if os.geteuid() != 0 or not os.path.ismount('/workspace'):
        parser.error('Run as operator root on VM116 with canonical /workspace mounted')
    if args.scheduled:
        if args.action != 'backup' or Path(__file__).resolve() != INSTALLED:
            parser.error('Scheduled backups require the fixed root-owned installed helper')
        for path in (INSTALLED, INSTALLED.parent):
            if path.stat().st_uid != 0 or path.stat().st_mode & 0o022:
                parser.error('Scheduled helper and parent must be root-owned and not writable by others')
    os.umask(0o077)
    environment_paths()
    if not ENVIRONMENT.exists() and args.scheduled:
        print(json.dumps({'skipped': 'environment not enrolled'}))
        return
    if capture(*DOCKER, 'info', '--format', '{{.Name}}') != 'codex-dev':
        parser.error('Expected the local codex-dev Docker daemon')
    with operation_lock():
        database = owned_database()
        if args.action == 'plan':
            print(json.dumps({'environment': str(ENVIRONMENT), 'database': database, 'schemas': SCHEMAS,
                              'backupDirectory': str(ENVIRONMENT / 'backups'),
                              'restore': 'new directory; same image; no ports; 768MiB/1CPU; owned runtime removed only on success; data retained'}))
            return
        if args.scheduled and (database is None or database['status'] in ('absent', 'exited', 'created')):
            print(json.dumps({'skipped': 'database absent, stopped or not initialized', 'protection': 'cold filesystem scope only; prior logical backups retained'}))
            return
        healthy = database is not None and database['status'] == 'running' and database['health'] == 'healthy'
        stopped_restore = args.action == 'restore-test' and database is not None and database['status'] == 'exited'
        if not healthy and not stopped_restore:
            raise ValueError('Backup requires a healthy source database; restore requires a healthy or stopped owned source')
        if args.action == 'backup':
            print(json.dumps(backup(database)))
        else:
            if not args.directory or not args.backup:
                parser.error('restore-test requires a new --directory and explicit --backup directory')
            print(json.dumps(restore_test(args.directory, args.backup, database)))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print('Recovery operation failed; retained data and previous successful backup. '
              + (str(error) if isinstance(error, ValueError) else 'Inspect the private operation log.'), file=__import__('sys').stderr)
        raise SystemExit(1)
