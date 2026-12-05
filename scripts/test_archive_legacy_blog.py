import importlib.util
from contextlib import nullcontext
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('legacy_blog', Path(__file__).with_name('archive-legacy-blog.py'))
cleanup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cleanup)


class LegacyBlogTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.source = self.root / 'obsolete'
        self.source.mkdir()
        self.file = self.source / 'binary'
        self.file.write_bytes(bytes(range(256)))
        self.file.chmod(0o751)
        self.archive = self.root / 'archive'
        self.archive.mkdir(mode=0o700)
        self.addCleanup(patch.stopall)
        if not hasattr(os, 'listxattr'):
            patch.object(cleanup.os, 'listxattr', return_value=[], create=True).start()
        patch.object(cleanup, 'mountpoints', return_value=[]).start()
        patch.object(cleanup, 'source_for', return_value=self.source).start()
        patch.object(cleanup, 'build_locks', return_value=nullcontext()).start()
        self.native = {'current': {'release': '1-aaaaaaaaaaaa'}, 'previous': {'release': '2-aaaaaaaaaaaa'}}
        self.probe = patch.object(cleanup, 'inspect_native', return_value=self.native).start()

    def fake_archive(self, source, archive, log):
        archive.write_bytes(b'validated fixture archive')
        return hashlib.sha256(archive.read_bytes()).hexdigest()

    def test_exact_target_allowlist_excludes_native_editorial_and_other_apps(self):
        self.assertEqual(len(cleanup.TARGETS), 5)
        for guest, path in cleanup.TARGETS.values():
            self.assertIn(guest, (114, 115))
            self.assertNotIn('/dothomelab-blog', path)
            self.assertNotIn('editorial', path)
            self.assertIn('/blog', path)
        with self.assertRaises(KeyError):
            cleanup.TARGETS['staging-branchline']

    def test_guest_probe_embeds_complete_compilable_source(self):
        patch.stopall()
        def capture(*args):
            self.assertEqual(args[:6], ('pct', 'exec', '114', '--', 'python3', '-c'))
            compile(args[6], '<guest-probe>', 'exec')
            return json.dumps(self.native)
        with patch.object(cleanup, 'run', side_effect=capture):
            self.assertEqual(cleanup.inspect_native(114, '/var/lib/dothomelab-staging/blog'), self.native)

    def test_rejects_target_symlink_mount_and_nested_escape(self):
        link = self.root / 'link'
        link.symlink_to(self.source)
        with self.assertRaisesRegex(ValueError, 'symlink'):
            cleanup.fingerprint(link)
        with patch.object(cleanup, 'mountpoints', return_value=[self.source / 'nested']):
            with self.assertRaisesRegex(ValueError, 'mount'):
                cleanup.fingerprint(self.source)
        (self.source / 'escape').symlink_to(self.root)
        with self.assertRaisesRegex(ValueError, 'escaping'):
            cleanup.fingerprint(self.source)

    def test_fingerprint_detects_equal_length_edits_and_tracks_safe_links(self):
        (self.source / 'link').symlink_to('binary')
        os.link(self.file, self.source / 'hardlink')
        before = cleanup.fingerprint(self.source)
        self.assertEqual(before['logicalBytes'], 256)
        self.file.write_bytes(bytes(reversed(range(256))))
        self.assertNotEqual(cleanup.fingerprint(self.source)['sha256'], before['sha256'])

    def test_archive_failure_never_deletes_source(self):
        with patch.object(cleanup, 'archive_and_compare', side_effect=subprocess.CalledProcessError(1, 'tar')):
            with self.assertRaises(subprocess.CalledProcessError):
                cleanup.apply_one('staging-builds', self.archive)
        self.assertTrue(self.file.is_file())
        receipt = json.loads((self.archive / 'staging-builds/receipt.json').read_text())
        self.assertTrue(receipt['failed'])
        self.assertEqual(receipt['status'], 'archiving')

    def test_source_change_after_archival_refuses_removal(self):
        def changed(source, archive, log):
            checksum = self.fake_archive(source, archive, log)
            self.file.write_bytes(b'new tracked content')
            return checksum
        with patch.object(cleanup, 'archive_and_compare', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'changed during archival'):
                cleanup.apply_one('staging-builds', self.archive)
        self.assertEqual(self.file.read_bytes(), b'new tracked content')

    def test_native_selection_change_refuses_removal(self):
        self.probe.side_effect = [self.native, {'current': {'release': 'new'}}]
        with patch.object(cleanup, 'archive_and_compare', side_effect=self.fake_archive):
            with self.assertRaisesRegex(ValueError, 'Native selection'):
                cleanup.apply_one('staging-builds', self.archive)
        self.assertTrue(self.file.exists())
        self.assertTrue((self.archive / 'staging-builds/source.tar').is_file())

    def test_delete_is_last_and_only_exact_verified_tree(self):
        retained = self.root / 'editorial'
        retained.mkdir()
        (retained / 'keep').write_text('keep')
        def remove(path):
            receipt = json.loads((self.archive / 'staging-builds/receipt.json').read_text())
            self.assertEqual(receipt['status'], 'removing')
            self.assertIn('archiveSha256', receipt)
            self.assertEqual(path, self.source)
        with patch.object(cleanup, 'archive_and_compare', side_effect=self.fake_archive), \
             patch.object(cleanup.shutil, 'rmtree', side_effect=remove) as delete:
            delete.avoids_symlink_attacks = True
            result = cleanup.apply_one('staging-builds', self.archive)
        delete.assert_called_once_with(self.source)
        self.assertEqual(result['status'], 'removed')
        self.assertEqual((retained / 'keep').read_text(), 'keep')

    def test_partial_delete_error_is_recorded_and_archive_retained(self):
        with patch.object(cleanup, 'archive_and_compare', side_effect=self.fake_archive), \
             patch.object(cleanup.shutil, 'rmtree', side_effect=OSError('failure')) as delete:
            delete.avoids_symlink_attacks = True
            with self.assertRaises(OSError):
                cleanup.apply_one('staging-builds', self.archive)
        receipt = json.loads((self.archive / 'staging-builds/receipt.json').read_text())
        self.assertTrue(receipt['failed'])
        self.assertEqual(receipt['status'], 'removing')
        self.assertTrue((self.archive / 'staging-builds/source.tar').is_file())

    def test_native_current_and_previous_require_matching_pointer_and_git_objects(self):
        state = self.root / 'state'
        cache = self.root / 'native'
        state.mkdir()
        for label, release in (('current', '1-aaaaaaaaaaaa'), ('previous', '2-aaaaaaaaaaaa')):
            site = cache / 'site' / release / 'client'
            site.mkdir(parents=True)
            (site / 'index.html').write_text(label)
            (state / (label + '.json')).write_text(json.dumps({'native': True, 'release': release, 'commit': 'a' * 40}))
        pointer = cache / 'site/current'
        pointer.symlink_to('1-aaaaaaaaaaaa')
        with patch.object(cleanup, 'run') as run:
            self.assertEqual(cleanup.native_releases(state, cache)['current']['commit'], 'a' * 40)
            run.assert_called_once_with('git', '--git-dir', str(cache / 'repository.git'), 'fsck',
                                        '--connectivity-only', '--no-reflogs', '--no-dangling', 'a' * 40)
            pointer.unlink()
            pointer.symlink_to('2-aaaaaaaaaaaa')
            with self.assertRaisesRegex(ValueError, 'pointer'):
                cleanup.native_releases(state, cache)
        pointer.unlink()
        pointer.symlink_to('1-aaaaaaaaaaaa')
        with patch.object(cleanup, 'run', side_effect=subprocess.CalledProcessError(1, 'git')):
            with self.assertRaises(subprocess.CalledProcessError):
                cleanup.native_releases(state, cache)

    def test_archive_root_refuses_existing_or_outside_directory(self):
        retention = self.root / 'retention'
        retention.mkdir(mode=0o700)
        target = retention / 'blog-existing'
        target.mkdir()
        with patch.object(cleanup, 'RETENTION', retention), patch.object(cleanup, 'run', return_value='vault/shared'):
            with self.assertRaises(ValueError):
                cleanup.archive_root(self.root / 'foreign')
            # Existing paths are never reused, even when their parent is acceptable.
            with patch.object(cleanup.os, 'geteuid', return_value=0):
                with self.assertRaises((ValueError, FileExistsError)):
                    cleanup.archive_root(target)

    @unittest.skipUnless('GNU tar' in subprocess.run(['tar', '--version'], capture_output=True, text=True).stdout,
                         'Full GNU tar comparison runs on the declared PVE/Linux runtime')
    def test_actual_archive_compare_and_isolated_restore_preserve_bytes_metadata_links(self):
        (self.source / 'link').symlink_to('binary')
        os.link(self.file, self.source / 'hardlink')
        tar = self.archive / 'source.tar'
        with (self.archive / 'log').open('wb') as log:
            checksum = cleanup.archive_and_compare(self.source, tar, log)
        self.assertEqual(hashlib.sha256(tar.read_bytes()).hexdigest(), checksum)
        restored = self.root / 'restored'
        restored.mkdir()
        subprocess.run(['tar', '--extract', '--numeric-owner', '--acls', '--xattrs', '--file', str(tar),
                        '--directory', str(restored)], check=True)
        restored_file = restored / 'obsolete/binary'
        self.assertEqual(restored_file.read_bytes(), self.file.read_bytes())
        self.assertEqual(restored_file.stat().st_mode, self.file.stat().st_mode)
        self.assertEqual(restored_file.stat().st_uid, self.file.stat().st_uid)
        self.assertEqual(restored_file.stat().st_gid, self.file.stat().st_gid)
        self.assertEqual((restored / 'obsolete/link').readlink(), Path('binary'))
        self.assertEqual(restored_file.stat().st_ino, (restored / 'obsolete/hardlink').stat().st_ino)


if __name__ == '__main__':
    unittest.main()
