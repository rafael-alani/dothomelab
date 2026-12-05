#!/usr/bin/env python3
"""Export exact Core Git objects and selected cached Maven inputs; never home state."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import subprocess
import tarfile

CORE_SHA = '918e66364a2c219d117683ad2419e8106910aa13'
BUILD_SHA = '69fb2b73928604d631eb6a2b6d774d4841717c8ada7e9bc021474705d237607d'
PRIVATE = {
    ('librador', '1.5.2'): {
        'plain.jar': 'faa2fc9a9859d555e9f097f84c82882b9fed53cb89b59777429d5dcbfe02596e',
        'pom': '9155814a10d752730023c5c8457ee9f0f80818ea2771fce19ee394b5b3ce22af'},
    ('tudelft-api', '0.0.2-preview'): {
        'plain.jar': '418b0d2b0159c672a8dc0a752df6ff198ab5f1d30b2893d0a9883255fdc39135',
        'pom': '2f02c3d77c3b29d8b209d50d2752ac56dbd58e50a7c46e79bdc31f5f8768da3c'},
}
FILES = {'build.gradle.kts', 'settings.gradle.kts', 'gradlew',
         'gradle/wrapper/gradle-wrapper.jar', 'gradle/wrapper/gradle-wrapper.properties',
         'src/main/resources/changelog-master.yaml', 'src/main/resources/logback-spring.xml',
         'src/main/resources/migrations.yaml', 'src/main/resources/table-setup.yaml'}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args])


def source_files(repo, commit=CORE_SHA, build_sha=BUILD_SHA):
    if git(repo, 'rev-parse', '--verify', commit + '^{commit}').decode().strip() != commit:
        raise ValueError('Exact full commit is required')
    result = {}
    for row in git(repo, 'ls-tree', '-r', '-z', commit).split(b'\0'):
        if not row:
            continue
        metadata, raw_path = row.split(b'\t', 1)
        mode, kind, oid = metadata.decode().split()
        name = raw_path.decode()
        if name not in FILES and not (name.startswith('src/main/java/') and name.endswith('.java')):
            continue
        if mode not in ('100644', '100755') or kind != 'blob':
            raise ValueError('Refuse non-regular source: ' + name)
        data = git(repo, 'cat-file', 'blob', oid)
        result['core-source/' + name] = (data, 0o755 if mode == '100755' else 0o644)
    if not FILES <= {name.removeprefix('core-source/') for name in result}:
        raise ValueError('Required tracked build/resource input is absent')
    if sha(result['core-source/build.gradle.kts'][0]) != build_sha:
        raise ValueError('Core build contract changed')
    return result


def private_files(cache, specifications=PRIVATE):
    result = {}
    for (artifact, version), entries in specifications.items():
        for extension, expected in entries.items():
            name = artifact + '-' + version + ('-plain.jar' if extension == 'plain.jar' else '.pom')
            matches = list((cache / 'nl.tudelft.labrador' / artifact / version).glob('*/' + name))
            if len(matches) != 1 or matches[0].is_symlink() or not matches[0].is_file():
                raise ValueError('Expected one regular cached input: ' + name)
            data = matches[0].read_bytes()
            if sha(data) != expected:
                raise ValueError('Private input checksum mismatch: ' + name)
            result[f'maven/nl/tudelft/labrador/{artifact}/{version}/{name}'] = (data, 0o644)
    return result


def write_bundle(path, files, core_sha=CORE_SHA):
    for name in files:
        p = PurePosixPath(name)
        if p.is_absolute() or '..' in p.parts or '\\' in name:
            raise ValueError('Unsafe archive path')
    manifest = {'coreSha': core_sha, 'coreBuildContracts': [sha(files['core-source/build.gradle.kts'][0])],
                'coreSource': {n.removeprefix('core-source/'): sha(v[0]) for n, v in files.items() if n.startswith('core-source/')},
                'files': {n: sha(v[0]) for n, v in files.items()}}
    files = {**files, 'input-manifest.json': ((json.dumps(manifest, indent=2) + '\n').encode(), 0o644)}
    with path.open('xb') as stream, tarfile.open(fileobj=stream, mode='w') as archive:
        for name, (data, mode) in sorted(files.items()):
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(data), mode
            archive.addfile(info, io.BytesIO(data))
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--cache', type=Path, required=True, help='Gradle caches/modules-2/files-2.1 directory')
    parser.add_argument('--output', type=Path, required=True, help='New tar file; existing files are refused')
    args = parser.parse_args()
    manifest = write_bundle(args.output, {**source_files(args.repo), **private_files(args.cache)})
    print(json.dumps({'archive': str(args.output), 'sha256': sha(args.output.read_bytes()),
                      'coreSha': CORE_SHA, 'files': len(manifest['files'])}))


if __name__ == '__main__':
    main()
