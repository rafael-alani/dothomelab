import importlib.util
import os
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('installer', Path(__file__).with_name('install-runner.py'))
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class GatewayInstallationTests(unittest.TestCase):
    def test_restrictive_config_umask_does_not_hide_gateway_code_from_its_user(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'source.mjs'
            source.write_text('export const gateway = true;\n')
            root = Path(tmp) / 'gateway'
            previous_umask = os.umask(0o077)
            try:
                installed = installer.install_gateway(source, root)
                self.assertEqual(root.stat().st_mode & 0o777, 0o755)
                self.assertEqual(installed.parent.stat().st_mode & 0o777, 0o755)
                self.assertEqual(installed.stat().st_mode & 0o777, 0o644)
                self.assertEqual(installed.read_bytes(), source.read_bytes())
                installed.chmod(0o600)
                self.assertEqual(installer.install_gateway(source, root), installed)
                self.assertEqual(installed.stat().st_mode & 0o777, 0o644)
                installed.write_text('unexpected replacement')
                with self.assertRaisesRegex(RuntimeError, 'Immutable gateway'):
                    installer.install_gateway(source, root)
            finally:
                os.umask(previous_umask)


if __name__ == '__main__':
    unittest.main()
