#!/usr/bin/env python3
"""Protect private configuration during repeat installation."""
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('workstation_install', Path(__file__).with_name('install.py'))
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class PrivateWrites(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        installer.WORKSPACE = self.root
        (self.root / 'config/desktop').mkdir(parents=True)

    def tearDown(self):
        self.temporary.cleanup()

    def test_changed_configuration_retains_private_rollback(self):
        target = self.root / 'settings'
        target.write_text('retained credential placeholder')
        installer.write(target, 'new configuration')
        copies = list((self.root / 'config/desktop').iterdir())
        self.assertEqual(len(copies), 1)
        self.assertEqual(copies[0].read_text(), 'retained credential placeholder')
        self.assertEqual(copies[0].stat().st_mode & 0o777, 0o600)
        self.assertEqual(target.stat().st_mode & 0o777, 0o600)
        installer.write(target, 'new configuration')
        self.assertEqual(len(list((self.root / 'config/desktop').iterdir())), 1)

    def test_refuses_symlink_without_touching_target(self):
        original = self.root / 'original'
        original.write_text('keep')
        link = self.root / 'link'
        link.symlink_to(original)
        with self.assertRaises(RuntimeError):
            installer.write(link, 'replace')
        self.assertEqual(original.read_text(), 'keep')


if __name__ == '__main__':
    unittest.main()
