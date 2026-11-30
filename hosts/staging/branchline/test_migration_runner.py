import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('installer', Path(__file__).with_name('install-migration-runner.py'))
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class MigrationRunnerTests(unittest.TestCase):
    def test_configuration_pins_resolved_bundle_when_alias_changes(self):
        images = {name: 'image@sha256:' + 'a' * 64 for name in
                  ['LABRADOR_JAVA_IMAGE', 'LABRADOR_NODE_IMAGE', 'LABRADOR_DATABASE_IMAGE']}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first, second, alias = root / 'artifacts-v1', root / 'artifacts-v2', root / 'artifacts'
            first.mkdir()
            second.mkdir()
            alias.symlink_to(first.name, target_is_directory=True)
            with patch.object(installer, 'ARTIFACTS', alias):
                original = installer.configuration('revision', root / 'prepare.py', root / 'cleanup.py', images)
                alias.unlink()
                alias.symlink_to(second.name, target_is_directory=True)
                updated = installer.configuration('revision', root / 'prepare.py', root / 'cleanup.py', images)
            self.assertEqual(original['recipe']['environment']['LABRADOR_ARTIFACTS'], str(first.resolve()))
            self.assertEqual(updated['recipe']['environment']['LABRADOR_ARTIFACTS'], str(second.resolve()))

    def test_install_refuses_port_collision_unpinned_images_and_old_unlocked_recipe(self):
        images = {name: 'image@sha256:' + 'a' * 64 for name in
                  ['LABRADOR_JAVA_IMAGE', 'LABRADOR_NODE_IMAGE', 'LABRADOR_DATABASE_IMAGE']}
        with tempfile.TemporaryDirectory() as tmp:
            shared = Path(tmp) / 'prepare.py'
            shared.write_text('recipe with shared lock')
            previous = Path(tmp) / 'previous.py'
            previous.write_text('old recipe')
            default = {'portStart': 12000, 'portEnd': 12899, 'recipe': {'prepare': ['python3', str(shared)]}}
            installer.validate_inputs(default, images, shared)
            with self.assertRaisesRegex(RuntimeError, 'overlap'):
                installer.validate_inputs({**default, 'portEnd': 12900}, images, shared)
            with self.assertRaisesRegex(RuntimeError, 'exactly pinned'):
                installer.validate_inputs(default, {**images, 'LABRADOR_JAVA_IMAGE': 'image:latest'}, shared)
            with self.assertRaisesRegex(RuntimeError, 'build lock'):
                installer.validate_inputs({**default, 'recipe': {'prepare': ['python3', str(previous)]}}, images, shared)


if __name__ == '__main__':
    unittest.main()
