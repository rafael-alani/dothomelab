#!/usr/bin/env python3
import importlib.util
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('sync_skills', Path(__file__).with_name('sync-skills.py'))
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


class SkillSyncTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name).resolve()
        self.source = self.base / 'source'
        self.root = self.base / 'managed'
        self.skills = self.base / 'codex/skills'
        directory = self.source / 'tdd'
        directory.mkdir(parents=True)
        (directory / 'SKILL.md').write_text('---\nname: tdd\n---\nRead references/help.md.\n')
        (directory / 'references').mkdir()
        (directory / 'references/help.md').write_text('Useful resource.\n')
        (directory / 'check.py').write_text('print("test")\n')
        (directory / 'check.py').chmod(0o700)

    def tearDown(self):
        # Test-only temporary releases are intentionally read-only, undo that for cleanup.
        for path in self.base.rglob('*'):
            if not path.is_symlink() and path.is_dir():
                path.chmod(0o700)
        self.tmp.cleanup()

    def payload(self):
        return sync.build(self.source, ['tdd'])

    def install(self, payload=None, apply=False):
        return sync.install(payload or self.payload(), apply, self.root, self.skills)

    def test_preview_has_no_filesystem_side_effects(self):
        result = self.install()
        self.assertEqual(result['mode'], 'dry-run')
        self.assertFalse(self.root.exists())
        self.assertFalse(self.skills.exists())

    def test_apply_preserves_resources_modes_and_previous_release(self):
        first = self.install(apply=True)
        old = Path(first['release'])
        self.assertEqual((self.skills / 'tdd/references/help.md').read_text(), 'Useful resource.\n')
        self.assertTrue((self.skills / 'tdd/check.py').stat().st_mode & 0o100)
        self.assertFalse((self.skills / 'tdd/SKILL.md').stat().st_mode & 0o222)
        (self.source / 'tdd/references/help.md').write_text('Updated.\n')
        second = self.install(apply=True)
        self.assertNotEqual(first['revision'], second['revision'])
        self.assertEqual((old / 'tdd/references/help.md').read_text(), 'Useful resource.\n')
        self.assertEqual(json.loads(Path(second['rollback_record']).read_text())['previous_links']['tdd'], str(old / 'tdd'))

    def test_repeated_apply_is_content_addressed(self):
        first, second = self.install(apply=True), self.install(apply=True)
        self.assertEqual(first['release'], second['release'])
        self.assertEqual(len(list((self.root / 'releases').iterdir())), 1)

    def test_refuses_unrelated_directory_and_dangling_link(self):
        self.skills.mkdir(parents=True)
        (self.skills / 'tdd').mkdir()
        with self.assertRaisesRegex(ValueError, 'unrelated'):
            self.install(apply=True)
        self.assertFalse(self.root.exists())
        (self.skills / 'tdd').rmdir()
        (self.skills / 'tdd').symlink_to(self.base / 'absent')
        with self.assertRaisesRegex(ValueError, 'unrelated'):
            self.install()

    def test_rejects_resource_symlink_and_credential(self):
        link = self.source / 'tdd/leak'
        link.symlink_to(self.base / 'outside')
        with self.assertRaisesRegex(ValueError, 'symlink'):
            self.payload()
        link.unlink()
        secret = self.source / 'tdd/private.key'
        secret.write_text('never copy')
        with self.assertRaisesRegex(ValueError, 'credential'):
            self.payload()
        secret.unlink()
        (self.source / 'tdd/leak.txt').write_text('ghp_' + 'x' * 24)
        with self.assertRaisesRegex(ValueError, 'credential'):
            self.payload()

    def test_rejects_corruption_and_traversal_before_writing(self):
        payload = self.payload()
        payload['contents']['tdd/SKILL.md'] = 'ZGlmZmVyZW50'
        with self.assertRaisesRegex(ValueError, 'checksum'):
            self.install(payload, apply=True)
        self.assertFalse(self.root.exists())
        with self.assertRaises(ValueError):
            sync.resource_path('tdd/../../auth.json')

    def test_rejects_modified_installed_release(self):
        result = self.install(apply=True)
        path = Path(result['release']) / 'tdd/SKILL.md'
        path.chmod(0o600)
        path.write_text('tampered')
        with self.assertRaisesRegex(ValueError, 'differs'):
            self.install(apply=True)

    def test_unrelated_skills_are_untouched(self):
        self.skills.mkdir(parents=True)
        other = self.skills / 'unrelated'
        other.mkdir()
        (other / 'SKILL.md').write_text('retain')
        self.install(apply=True)
        self.assertEqual((other / 'SKILL.md').read_text(), 'retain')

    def test_source_has_only_explicit_portable_names(self):
        with self.assertRaises(ValueError):
            sync.build(self.source, ['homelab-operator'])
        with self.assertRaises(ValueError):
            sync.build(self.source, ['tdd', 'tdd'])

    def test_preflights_every_destination_before_activation(self):
        shutil.copytree(self.source / 'tdd', self.source / 'pr')
        payload = sync.build(self.source, ['tdd', 'pr'])
        self.skills.mkdir(parents=True)
        (self.skills / 'tdd').mkdir()
        with self.assertRaisesRegex(ValueError, 'unrelated'):
            self.install(payload, apply=True)
        self.assertFalse((self.skills / 'pr').exists())
        self.assertFalse(self.root.exists())

    def test_rejects_symlinked_destination_ancestor(self):
        outside = self.base / 'outside'
        outside.mkdir()
        (self.base / 'codex').symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'ancestors'):
            self.install(apply=True)
        self.assertEqual(list(outside.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
