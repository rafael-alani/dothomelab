#!/usr/bin/env python3
"""Compile a selected Core commit with the pinned migrated Skill Circuits UI."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('labrador_recipe', HERE.parent / 'labrador/prepare.py')
labrador = importlib.util.module_from_spec(spec)
spec.loader.exec_module(labrador)


def checked_manifest(artifacts):
    manifest = labrador.checked_artifacts(artifacts)
    if not manifest.get('skillsSource') or not manifest.get('skillsSha') or not manifest.get('coreBuildContracts'):
        raise ValueError('Migration bundle is missing source or build-contract provenance')
    for name, expected in manifest['skillsSource'].items():
        path = Path(name)
        if path.is_absolute() or '..' in path.parts or (artifacts / 'skills-source' / path).is_symlink():
            raise ValueError('Unsafe pinned Skill Circuits source path')
        if labrador.digest(artifacts / 'skills-source' / path) != expected:
            raise ValueError('Skill Circuits source checksum mismatch: ' + name)
    return manifest


def prepare(environ=os.environ):
    source = Path(environ['BRANCHLINE_SOURCE']).resolve()
    directory = Path(environ['BRANCHLINE_PREVIEW_DIR']).resolve()
    artifacts = Path(environ['LABRADOR_ARTIFACTS']).resolve()
    manifest = checked_manifest(artifacts)
    if labrador.digest(source / 'build.gradle.kts') not in manifest['coreBuildContracts']:
        raise ValueError('This Core branch needs a matching reviewed migration dependency bundle')
    skills = directory / 'skills-source'
    skills.mkdir(parents=True, exist_ok=True)
    skills.chmod(0o755)
    for name in manifest['skillsSource']:
        destination = skills / name
        parent = skills
        for part in Path(name).parts[:-1]:
            parent = parent / part
            parent.mkdir(exist_ok=True)
            parent.chmod(0o755)
        shutil.copyfile(artifacts / 'skills-source' / name, destination)
        destination.chmod(0o644)
    selected = copy.deepcopy(manifest)
    selected['coreSha'] = environ['BRANCHLINE_SHA']
    # The selected Git snapshot owns its source list, including newly added files.
    selected['coreSource'] = {str(file.relative_to(source)): labrador.digest(file)
                              for file in (source / 'src/main').rglob('*') if file.is_file()}
    labrador.prepare({**environ, 'BRANCHLINE_SOURCE': str(skills)}, core_source=source, manifest=selected)
    # Release-history clients have fixed external endpoints; preview runtime stays offline.
    with (directory / 'compose.override.yaml').open('a') as compose:
        compose.write('\nnetworks:\n  default:\n    internal: true\n')
    provenance_path = directory / 'build-provenance.json'
    provenance = json.loads(provenance_path.read_text())
    provenance.update(coreSha=environ['BRANCHLINE_SHA'], skillsSha=manifest['skillsSha'],
                      recipeSha256=labrador.digest(Path(__file__)),
                      sharedRecipeSha256=labrador.digest(HERE.parent / 'labrador/prepare.py'),
                      sourceShas={**manifest.get('sourceShas', {}), 'labracore': environ['BRANCHLINE_SHA'],
                                  'skills': manifest['skillsSha']},
                      libraryArtifacts=manifest.get('libraryArtifacts', {}))
    provenance_path.write_text(json.dumps(provenance, indent=2) + '\n')


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, labrador.stop_builders)
    signal.signal(signal.SIGINT, labrador.stop_builders)
    try:
        with labrador.build_lock():
            prepare()
    except subprocess.CalledProcessError as error:
        print(f'Preview build command failed ({error.returncode}): {error.cmd[0]}', file=sys.stderr)
        raise SystemExit(error.returncode)
