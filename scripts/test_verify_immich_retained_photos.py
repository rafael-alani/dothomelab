import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest


SPEC = importlib.util.spec_from_file_location('photo_verifier',
    Path(__file__).with_name('verify-immich-retained-photos.py'))
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class VerificationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.source = self.root / 'retained'
        self.target = self.root / 'canonical'
        self.archive = self.root / 'archive'
        for path in (self.source, self.target, self.archive):
            path.mkdir()
        self.receipt = self.root / 'receipt'

    def run_verifier(self, **kwargs):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            result = MODULE.Verifier(self.source,
                {'canonical': self.target, 'archive': self.archive},
                self.receipt, **kwargs).run()
        self.assertNotIn('private-photo-name', output.getvalue())
        return result

    def test_exact_and_renamed_matches_without_source_changes(self):
        (self.source / 'private-photo-name').write_bytes(b'photo')
        (self.archive / 'renamed').write_bytes(b'photo')
        before = (self.source / 'private-photo-name').stat()
        result = self.run_verifier()
        after = (self.source / 'private-photo-name').stat()
        self.assertTrue(result['all_regular_files_duplicated'])
        self.assertEqual({'archive': 1}, result['matches_by_target'])
        self.assertEqual(MODULE.identity(before), MODULE.identity(after))
        self.assertEqual(0o600, (self.receipt / 'result.json').stat().st_mode & 0o777)
        self.assertNotIn('private-photo-name', (self.receipt / 'result.json').read_text())

    def test_same_size_and_mtime_are_not_content_proof(self):
        source = self.source / 'private-photo-name'
        target = self.target / source.name
        source.write_bytes(b'first')
        target.write_bytes(b'other')
        os.utime(target, ns=(source.stat().st_atime_ns, source.stat().st_mtime_ns))
        result = self.run_verifier()
        self.assertFalse(result['all_regular_files_duplicated'])
        self.assertEqual(1, result['unmatched'])

    def test_resume_reuses_unchanged_hashes_and_invalidates_changed_file(self):
        source = self.source / 'photo'
        target = self.target / 'photo'
        source.write_bytes(b'first')
        target.write_bytes(b'first')
        self.run_verifier()
        resumed = self.run_verifier()
        self.assertEqual(0, resumed['bytes_read_this_run'])
        self.assertEqual(2, resumed['cached_hashes_reused'])
        old = target.stat()
        target.write_bytes(b'other')
        os.utime(target, ns=(old.st_atime_ns, old.st_mtime_ns))
        changed = self.run_verifier()
        self.assertFalse(changed['all_regular_files_duplicated'])
        self.assertGreater(changed['bytes_read_this_run'], 0)

    def test_symlinks_excluded_and_symlink_roots_refused(self):
        (self.source / 'photo').write_bytes(b'photo')
        (self.target / 'photo').symlink_to(self.source / 'photo')
        result = self.run_verifier()
        self.assertEqual(1, result['inventories']['canonical']['symlinks_excluded'])
        self.assertEqual(1, result['unmatched'])
        link = self.root / 'linked-root'
        link.symlink_to(self.target, target_is_directory=True)
        with self.assertRaises(ValueError):
            MODULE.Verifier(self.source, {'canonical': link}, self.root / 'other-receipt')

    def test_receipt_must_be_outside_sources(self):
        with self.assertRaises(ValueError):
            MODULE.Verifier(self.source, {'canonical': self.target}, self.source / 'receipt')
        self.assertFalse((self.source / 'receipt').exists())

    def test_timeout_records_incomplete_not_success(self):
        result = self.run_verifier(seconds=0)
        self.assertEqual('bounded-timeout', result['status'])
        self.assertNotIn('all_regular_files_duplicated', result)
        self.assertEqual('bounded-timeout', json.loads(
            (self.receipt / 'result.json').read_text())['status'])

    def test_receipt_database_symlink_cannot_modify_source(self):
        source = self.source / 'photo'
        source.write_bytes(b'photo')
        self.receipt.mkdir(mode=0o700)
        (self.receipt / 'hashes.sqlite3').symlink_to(source)
        with self.assertRaises(ValueError):
            self.run_verifier()
        self.assertEqual(b'photo', source.read_bytes())


if __name__ == '__main__':
    unittest.main()
