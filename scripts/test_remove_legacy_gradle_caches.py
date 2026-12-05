#!/usr/bin/env python3
"""Local fixtures only; never contact PVE or Docker."""
from contextlib import ExitStack
import copy
import importlib.util
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    'legacy_gradle_cleanup', Path(__file__).with_name('remove-legacy-gradle-caches-20261205.py'))
cleanup = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cleanup)


class CleanupTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.source = self.root / 'source'
        self.source.mkdir()
        self.names = sorted(cleanup.NAMES)
        self.expected = {'restoreVerified': True, 'removed': [], 'manifests': {}, 'volumes': []}
        self.archive = self.source / 'legacy-gradle-caches.tar.gz'
        with tarfile.open(self.archive, 'w:gz') as archive:
            for name in self.names:
                root = tarfile.TarInfo(name)
                root.type, root.mode, root.uid, root.gid = tarfile.DIRTYPE, 0o757, 1000, 1000
                archive.addfile(root)
                file = tarfile.TarInfo(name + '/cache')
                file.size, file.mode, file.uid, file.gid = 5, 0o640, 1000, 1000
                archive.addfile(file, io.BytesIO(b'cache'))
                self.expected['manifests'][name] = {
                    '.': dict(type='directory', mode=0o757, uid=1000, gid=1000, size=None, sha256=None),
                    'cache': dict(type='file', mode=0o640, uid=1000, gid=1000, size=5,
                                  sha256=cleanup.digest(b'cache'))}
                self.expected['volumes'].append(dict(
                    Name=name, Driver='local', Scope='local', Options=None,
                    Labels={'com.docker.volume.anonymous': ''}, CreatedAt='original',
                    Mountpoint=f'/var/lib/docker/volumes/{name}/_data'))
        self.manifest = self.source / 'legacy-gradle-caches.json'
        self.manifest.write_text(json.dumps(self.expected))
        self.patches = self.enterContext(ExitStack())
        for key, value in dict(SOURCE=self.source, ARCHIVE_SHA=cleanup.digest(self.archive.read_bytes()),
                               MANIFEST_SHA=cleanup.digest(self.manifest.read_bytes())).items():
            self.patches.enter_context(patch.object(cleanup, key, value))
        # All subprocess use is forbidden unless an individual test installs a fake.
        self.patches.enter_context(patch.object(cleanup.subprocess, 'run',
                                               side_effect=AssertionError('unexpected subprocess')))

    def test_exact_archive_matches_all_entries(self):
        self.assertEqual(cleanup.fixed_archive(), self.expected)

    def test_changed_archive_or_manifest_rejected(self):
        original = self.archive.read_bytes()
        self.archive.write_bytes(original + b'changed')
        with self.assertRaises(ValueError):
            cleanup.fixed_archive()
        self.archive.write_bytes(original)
        self.manifest.write_text('{}')
        with self.assertRaises(ValueError):
            cleanup.fixed_archive()

    def test_archive_rejects_traversal_links_duplicates_and_wrong_content(self):
        for kind in ('traversal', 'link', 'duplicate', 'content'):
            with self.subTest(kind=kind):
                with tarfile.open(self.archive, 'w:gz') as archive:
                    member = tarfile.TarInfo(self.names[0] + ('/../escape' if kind == 'traversal' else '/cache'))
                    member.size = 5
                    if kind == 'link':
                        member.type, member.linkname, member.size = tarfile.SYMTYPE, '/elsewhere', 0
                    archive.addfile(member, io.BytesIO(b'other') if member.isfile() else None)
                    if kind == 'duplicate':
                        archive.addfile(member, io.BytesIO(b'other'))
                with patch.object(cleanup, 'ARCHIVE_SHA', cleanup.digest(self.archive.read_bytes())):
                    with self.assertRaises(ValueError):
                        cleanup.fixed_archive()

    def test_named_volume_and_overlapping_bind_consumers_rejected(self):
        root = f'/var/lib/docker/volumes/{self.names[0]}/_data'
        for mount in [dict(Type='volume', Name=self.names[0]),
                      *[dict(Type='bind', Source=p) for p in (root, root + '/cache', '/var/lib/docker')]]:
            with self.subTest(mount=mount), self.assertRaises(ValueError):
                cleanup.check_consumers([{'Mounts': [mount]}])
        cleanup.check_consumers([{'Mounts': [{'Type': 'bind', 'Source': '/unrelated'}]}])

    def test_guest_mount_guard_rejects_same_device_aliases_and_nested_mounts(self):
        code = {}
        exec(compile(cleanup.MOUNT_GUARD, '<mount-guard-fixture>', 'exec'), code)
        path = code['pathlib'].PurePosixPath
        root = path('/var/lib/docker/volumes/cache/_data')
        normal = [('0:1', path('/guest'), path('/')),
                  ('0:2', path('/appdata'), path('/srv/appdata/docker'))]
        code['check_mounts']([root], [path('/srv/appdata/docker/unrelated')], normal)
        alias = ('0:1', path('/guest') / root.relative_to('/'), path('/tmp/cache-alias'))
        for extra in (alias, ('0:1', path('/guest'), path('/tmp/root-alias')),
                      ('0:1', path('/elsewhere'), root / 'nested')):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                code['check_mounts']([root], [], normal + [extra])
        # A symlink source is resolved in the guest before comparison.
        volume_root = self.root / 'volume'
        volume_root.mkdir()
        alias_path = self.root / 'alias'
        alias_path.symlink_to(volume_root)
        value = {'roots': [str(volume_root)], 'sources': [str(alias_path)]}
        with patch.object(cleanup.sys, 'stdin', io.StringIO(json.dumps(value))), \
                patch.object(Path, 'read_text', return_value='1 0 0:1 /guest / rw - ext4 /dev/x rw'), \
                self.assertRaises(ValueError):
            code['main']()

    def test_mountinfo_octal_paths_are_decoded(self):
        code = {}
        exec(compile(cleanup.MOUNT_GUARD, '<mount-guard-fixture>', 'exec'), code)
        row = code['parse_mounts']('21 1 0:7 /with\\040space /other\\134path rw - ext4 /dev/x rw')[0]
        self.assertEqual(str(row[1]), '/with space')
        self.assertEqual(str(row[2]), '/other\\path')

    def mocked_guard(self, *, changed=None, removed=()):
        volumes = {row['Name']: copy.deepcopy(row) for row in self.expected['volumes']
                   if row['Name'] not in removed}
        volumes['protected-database'] = {'Name': 'protected-database', 'Driver': 'local'}
        if changed:
            changed(volumes)
        self.patches.enter_context(patch.object(cleanup, 'volume_snapshot', return_value=volumes))
        self.patches.enter_context(patch.object(cleanup, 'runtime', return_value={'containers': [], 'compose': {}}))
        self.patches.enter_context(patch.object(cleanup, 'state', return_value={'queue': 'unchanged'}))
        self.patches.enter_context(patch.object(cleanup, 'images', return_value=[{'id': 'image', 'tags': [], 'digests': []}]))
        self.patches.enter_context(patch.object(cleanup, 'docker', return_value=''))
        return self.patches.enter_context(patch.object(cleanup, 'verify_live'))

    def test_guard_checks_remaining_cache_and_preserves_other_volumes(self):
        verified = self.mocked_guard(removed=[self.names[0]])
        baseline = cleanup.guard(self.expected, [self.names[0]])
        self.assertEqual(set(baseline['other_volumes']), {'protected-database'})
        verified.assert_called_once_with(self.expected, cleanup.NAMES - {self.names[0]})
        changed = copy.deepcopy(baseline)
        changed['other_volumes']['protected-database'] = 'changed'
        with self.assertRaises(ValueError):
            cleanup.guard(self.expected, [self.names[0]], changed)

    def test_changed_selected_metadata_blocks_guard(self):
        self.mocked_guard(changed=lambda volumes: volumes[self.names[0]].update(Options={'device': '/other'}))
        with self.assertRaises(ValueError):
            cleanup.guard(self.expected, [])

    def test_no_execution_flag_cannot_touch_subprocesses(self):
        with patch.object(cleanup.sys, 'argv', ['cleanup']), self.assertRaises(SystemExit):
            cleanup.main()

    def test_queue_references_or_active_work_rejected(self):
        runner = self.root / 'runner.json'
        queue = self.root / 'previews.json'
        runner.write_text('{}')
        queue.write_text(json.dumps({'environments': [{'status': 'ready'}]}))
        with patch.object(cleanup, 'STATE_FILES', (runner, queue)):
            self.assertEqual(len(cleanup.state()), 2)
            for row in ({'status': 'building'}, {'status': 'starting'}, {'status': 'stopping'},
                        {'status': 'stopped', 'cleanupPending': True}):
                queue.write_text(json.dumps({'environments': [row]}))
                with self.subTest(row=row), self.assertRaises(ValueError):
                    cleanup.state()
            queue.write_text(json.dumps({'environments': []}))
            runner.write_text(json.dumps({'reference': self.names[0]}))
            with self.assertRaises(ValueError):
                cleanup.state()

    def test_state_or_container_drift_blocks_before_cache_verification(self):
        verified = self.mocked_guard()
        baseline = cleanup.guard(self.expected, [])
        for key in ('containers', 'state_files', 'images'):
            changed = copy.deepcopy(baseline)
            changed[key] = 'changed'
            verified.reset_mock()
            with self.subTest(key=key), self.assertRaises(ValueError):
                cleanup.guard(self.expected, [], changed)
            verified.assert_not_called()

    def test_guest_full_content_verifier_rejects_changes_links_and_open_references(self):
        volume_root = self.root / 'volumes'
        cache = volume_root / self.names[0] / '_data'
        cache.mkdir(parents=True, mode=0o757)
        cache.chmod(0o757)
        file = cache / 'cache'
        file.write_bytes(b'cache')
        file.chmod(0o640)
        proc = self.root / 'proc'
        proc.mkdir()
        expected = copy.deepcopy(self.expected['manifests'][self.names[0]])
        for row in expected.values():
            row.update(uid=os.getuid(), gid=os.getgid())
        code = cleanup.VERIFY_CACHES.replace("pathlib.Path('/var/lib/docker/volumes')", f'pathlib.Path({str(volume_root)!r})')
        code = code.replace("pathlib.Path('/proc')", f'pathlib.Path({str(proc)!r})')

        def verify():
            stdin = io.StringIO(json.dumps({self.names[0]: expected}))
            with patch.object(cleanup.sys, 'stdin', stdin), patch.object(cleanup.sys, 'stdout', io.StringIO()):
                exec(compile(code, '<read-only-cache-fixture>', 'exec'), {})

        verify()
        file.write_bytes(b'changed')
        with self.assertRaises(ValueError):
            verify()
        file.write_bytes(b'cache')
        file.chmod(0o600)
        with self.assertRaises(ValueError):
            verify()
        file.chmod(0o640)
        (cache / 'link').symlink_to(file)
        with self.assertRaises(ValueError):
            verify()
        (cache / 'link').unlink()
        process = proc / '999999999'
        (process / 'fd').mkdir(parents=True)
        (process / 'cwd').symlink_to(cache)
        with self.assertRaises(ValueError):
            verify()

    def test_image_snapshot_includes_tags_and_digests(self):
        outputs = ['image-b\nimage-a', '\n'.join(json.dumps(row) for row in [
            {'id': 'image-b', 'tags': ['tag2', 'tag1'], 'digests': None},
            {'id': 'image-a', 'tags': None, 'digests': ['digest']}])]
        with patch.object(cleanup, 'docker', side_effect=outputs):
            self.assertEqual(cleanup.images(), [
                {'id': 'image-a', 'tags': [], 'digests': ['digest']},
                {'id': 'image-b', 'tags': ['tag1', 'tag2'], 'digests': []}])

    def execution_fixture(self, fail_on=None):
        """Exercise the journal/removal loop with all live boundaries replaced."""
        parent = self.root / 'private-receipts'
        parent.mkdir(mode=0o700)
        destination = parent / 'new-run'
        helper = self.root / 'lock-helper.py'
        helper.write_text('from contextlib import nullcontext\ndef guest_lock(guest): return nullcontext()\n')
        calls, live = [], set(self.names)
        original_open, original_stat = os.open, Path.stat

        def fake_open(path, flags, mode=0o777, **kwargs):
            if str(path).startswith('/run/lock/'):
                path = self.root / Path(path).name
            return original_open(path, flags, mode, **kwargs)

        def fake_stat(path, *args, **kwargs):
            value = original_stat(path, *args, **kwargs)
            if path == parent:
                values = list(value)
                values[4] = 0  # Receipt parent ownership guard; fixtures run without root.
                return os.stat_result(values)
            return value

        def fake_docker(*args, **kwargs):
            if args == ('info', '--format', '{{.Name}}'):
                return 'staging'
            self.assertEqual(args[:2], ('volume', 'rm'))
            self.assertEqual(kwargs, {'timeout': None})
            name = args[2]
            self.assertIn(name, cleanup.NAMES)
            index = len(calls) + 1
            intent = json.loads((destination / f'{index:02d}-intent.json').read_text())
            self.assertEqual(intent, {'volume': name, 'action': 'non-force volume rm'})
            self.assertEqual(cleanup.digest((destination / self.archive.name).read_bytes()), cleanup.ARCHIVE_SHA)
            calls.append(name)
            if index == fail_on:
                raise subprocess.CalledProcessError(1, ['fake'])
            live.remove(name)
            return name

        for key, value in dict(DESTINATION=destination, HELPER=helper,
                               HELPER_SHA=cleanup.digest(helper.read_bytes())).items():
            self.patches.enter_context(patch.object(cleanup, key, value))
        self.patches.enter_context(patch.object(cleanup.sys, 'argv', ['cleanup', '--execute-exact-20-after-images-done']))
        self.patches.enter_context(patch.object(cleanup.os, 'geteuid', return_value=0))
        self.patches.enter_context(patch.object(cleanup.os, 'open', side_effect=fake_open))
        self.patches.enter_context(patch.object(Path, 'stat', fake_stat))
        self.patches.enter_context(patch.object(cleanup, 'no_image_jobs'))
        self.patches.enter_context(patch.object(cleanup, 'run', side_effect=lambda args: 'afa' if args[0] == 'hostname' else 'vault/shared'))
        self.patches.enter_context(patch.object(cleanup, 'docker', side_effect=fake_docker))
        self.patches.enter_context(patch.object(cleanup, 'volume_snapshot', side_effect=lambda: dict.fromkeys(live)))
        self.patches.enter_context(patch.object(cleanup, 'guard', return_value={'unchanged': True}))
        self.patches.enter_context(patch('builtins.print'))
        original_mask = os.umask(0o077)
        self.addCleanup(os.umask, original_mask)
        return destination, calls

    def test_exact_removal_journals_and_readbacks_without_force_or_retry(self):
        destination, calls = self.execution_fixture()
        cleanup.main()
        self.assertEqual(calls, self.names)
        result = json.loads((destination / 'complete.json').read_text())
        self.assertEqual(result['removed'], self.names)
        self.assertIn('creation timestamps are recreated', result['rollback_limit'])
        manifest = json.loads((destination / 'checksums.json').read_text())
        for row in manifest:
            file = destination / row['path']
            self.assertEqual(cleanup.digest(file.read_bytes()), row['sha256'])
            self.assertEqual(stat.S_IMODE(file.stat().st_mode), 0o600)
        self.assertTrue(self.archive.exists())
        self.assertTrue(self.manifest.exists())

    def test_first_remove_failure_stops_and_keeps_uncertain_intent(self):
        destination, calls = self.execution_fixture(fail_on=2)
        with self.assertRaises(subprocess.CalledProcessError):
            cleanup.main()
        self.assertEqual(calls, self.names[:2])
        self.assertTrue((destination / '01-removed.json').exists())
        self.assertTrue((destination / '02-intent.json').exists())
        self.assertFalse((destination / '02-removed.json').exists())
        failure = json.loads((destination / 'failure.json').read_text())
        self.assertEqual(failure['confirmed_removed'], self.names[:1])
        self.assertTrue(failure['no_automatic_retry_or_restore'])
        self.assertFalse((destination / 'complete.json').exists())


if __name__ == '__main__':
    unittest.main()
