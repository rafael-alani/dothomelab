#!/usr/bin/env python3
"""CT114: install the separately bounded Core migration preview runner."""
import hashlib
import http.client
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import time
from uuid import uuid4

HERE = Path(__file__).resolve().parent
ROOT = Path('/srv/appdata/docker/staging/branchline')
ARTIFACTS = ROOT.parent / 'branchline-artifacts/labrador-migration/artifacts'
SOCKET = '/run/branchline-preview/migration.sock'


def state(socket_path):
    client = http.client.HTTPConnection('localhost', timeout=3)
    try:
        client.sock = socket.socket(socket.AF_UNIX)
        client.sock.settimeout(3)
        client.sock.connect(str(socket_path))
        client.request('GET', '/state')
        response = client.getresponse()
        if response.status != 200:
            raise RuntimeError('Preview runner state is unavailable')
        return json.loads(response.read())
    finally:
        client.close()


def configuration(revision, installed, cleanup, images):
    database = images['LABRADOR_DATABASE_IMAGE']
    return {
        'socket': SOCKET,
        'repository': str(ROOT / 'workspace/repositories/local-labracore/repository.git'),
        'stateDir': str(ROOT / 'migration-preview-state'),
        'workDir': '/srv/appdata/docker/staging/previews',
        'portStart': 12900, 'portEnd': 12919,
        'allowedHostIP': '192.168.0.114',
        'limits': {'maxBuilds': 1, 'maxRunning': 1},
        'bounds': {'maxBuilds': 1, 'maxRunning': 1},
        'cleanup': ['python3', str(cleanup)], 'cleanupDeletesData': True,
        'disposableVolumeTargets': ['/home/gradle/.gradle'],
        'ownedImages': ['branchline-skills:{id}', 'branchline-labracore:{id}'],
        'maxServices': 4, 'maxEnvironmentMemoryBytes': 3 * 1024**3 + 64 * 1024**2,
        'healthTimeoutSeconds': 900,
        'recipe': {
            'revision': revision, 'prepare': ['python3', str(installed)],
            'composeFiles': ['{preview}/skills-source/end_to_end/compose.yml', '{preview}/compose.override.yaml', '{preview}/compose.ingress.yaml'],
            'envFile': '{preview}/runtime.env',
            'environment': {'LABRADOR_ARTIFACTS': str(ARTIFACTS.resolve()), 'LABRADOR_BIND_IP': '192.168.0.114',
                            'LABRADOR_APP_MEMORY': '2g', 'LABRADOR_APP_CPUS': '2', **images},
            'allowedServices': ['database', 'skills', 'jaeger', 'ingress'],
            'allowedImages': ['branchline-skills:{id}', database, 'cr.jaegertracing.io/jaegertracing/jaeger:2.10.0', images['LABRADOR_NODE_IMAGE']],
            'urlTemplate': 'https://bl-{port}.staging.rafael.media',
            'healthUrl': 'http://192.168.0.114:{port}/',
        },
    }


def validate_inputs(default, images, shared):
    required = {'LABRADOR_JAVA_IMAGE', 'LABRADOR_NODE_IMAGE', 'LABRADOR_DATABASE_IMAGE'}
    if set(images) != required or any(not isinstance(value, str) or not re.fullmatch(r'[^\s@]+@sha256:[0-9a-f]{64}', value) for value in images.values()):
        raise RuntimeError('Migration builder/runtime images must be exactly pinned')
    if not (default['portEnd'] < 12900 or default['portStart'] > 12919):
        raise RuntimeError('Migration preview ports overlap the default runner allocation')
    if Path(default['recipe']['prepare'][-1]).read_bytes() != shared.read_bytes():
        raise RuntimeError('Install this release of the default recipe first so both runners share the build lock')


def main():
    if os.geteuid() or os.uname().nodename != 'staging':
        raise RuntimeError('Run as root in CT114')
    sha = json.loads((ROOT / 'current.json').read_text())['commit']
    if Path('/opt/branchline-runner/current/DEPLOYED_COMMIT').read_text().strip() != sha:
        raise RuntimeError('Install the native runner matching the accepted web release first')
    workspace = ROOT / 'workspace/repositories/local-labracore'
    if not (workspace / 'graph.json').is_file() or not (workspace / 'repository.git').is_dir():
        raise RuntimeError('Import the local-labracore workspace before enabling migration previews')
    recipe = HERE.parent / 'previews/labrador-migration/prepare.py'
    ingress = recipe.with_name('ingress.mjs')
    shared = HERE.parent / 'previews/labrador/prepare.py'
    cleanup = HERE.parent / 'previews/labrador/cleanup.py'
    spec = importlib.util.spec_from_file_location('migration_recipe', recipe)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.checked_manifest(ARTIFACTS)
    images = json.loads((ARTIFACTS.parent / 'builder-images.json').read_text())
    validate_inputs(json.loads((ROOT / 'runner.json').read_text()), images, shared)
    if Path(SOCKET).exists():
        if any(item['status'] in ['building', 'starting', 'stopping'] for item in state(SOCKET)['environments']):
            raise RuntimeError('Finish active migration preview operations before replacing its runner')
    revision = hashlib.sha256(recipe.read_bytes() + ingress.read_bytes() + shared.read_bytes() + cleanup.read_bytes()
                              + (ARTIFACTS / 'manifest.json').read_bytes()).hexdigest()
    recipe_dir = Path('/opt/branchline-recipes/migration') / revision
    for source, relative in [(recipe, 'labrador-migration/prepare.py'), (ingress, 'labrador-migration/ingress.mjs'), (shared, 'labrador/prepare.py'), (cleanup, 'labrador/cleanup.py')]:
        target = recipe_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and target.read_bytes() != source.read_bytes():
            raise RuntimeError('Immutable migration recipe changed')
        shutil.copyfile(source, target)
        target.chmod(0o755)
    config = configuration(revision, recipe_dir / 'labrador-migration/prepare.py', recipe_dir / 'labrador/cleanup.py', images)
    os.umask(0o077)
    filename = ROOT / 'migration-runner.json'
    if filename.exists():
        shutil.copyfile(filename, ROOT / ('migration-runner.before-' + uuid4().hex + '.json'))
    temporary = filename.with_suffix('.tmp')
    temporary.write_text(json.dumps(config, indent=2) + '\n')
    temporary.replace(filename)
    unit = 'dothomelab-branchline-migration.service'
    shutil.copyfile(HERE / unit, Path('/etc/systemd/system') / unit)
    subprocess.run(['systemctl', 'daemon-reload'], check=True)
    subprocess.run(['systemctl', 'enable', unit], check=True)
    subprocess.run(['systemctl', 'restart', unit], check=True)
    for attempt in range(30):
        try:
            if not state(SOCKET).get('enabled'):
                raise RuntimeError('Migration preview runner did not report ready')
            break
        except (OSError, http.client.HTTPException, RuntimeError):
            if attempt == 29:
                raise RuntimeError('Migration runner did not become ready; inspect its systemd journal')
            time.sleep(0.2)
    print(f'Installed migration preview runner {sha} and recipe {revision}')


if __name__ == '__main__':
    main()
