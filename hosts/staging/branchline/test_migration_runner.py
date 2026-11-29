import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('installer', Path(__file__).with_name('install-migration-runner.py'))
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class MigrationRunnerTests(unittest.TestCase):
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
