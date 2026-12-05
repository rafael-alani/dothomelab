#!/usr/bin/env python3
"""Protect private configuration during repeat installation."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from unittest import mock

spec = importlib.util.spec_from_file_location('workstation_install', Path(__file__).with_name('install.py'))
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)
launch_spec = importlib.util.spec_from_file_location('workstation_launch', Path(__file__).with_name('launch.py'))
launcher = importlib.util.module_from_spec(launch_spec)
launch_spec.loader.exec_module(launcher)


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


class DesktopControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        installer.WORKSPACE = self.root / 'workspace'
        self.directory = installer.WORKSPACE / 'config/desktop'
        self.directory.mkdir(parents=True)
        self.home = self.root / 'home'
        self.home.mkdir()
        self.defaults = self.root / 'rc.xml'
        self.defaults.write_text('''<openbox_config xmlns="http://openbox.org/3.4/rc">
<keyboard/><mouse><context name="Root"><mousebind button="Right" action="Press">
<action name="ShowMenu"><menu>root-menu</menu></action></mousebind></context></mouse>
<menu><file>menu.xml</file></menu></openbox_config>''')
        self.source = Path(__file__).parent
        self.ns = {'ob': installer.OPENBOX_NS}

    def tearDown(self):
        self.temporary.cleanup()

    def test_first_install_provides_launchers_and_repeat_keeps_customizations(self):
        installer.desktop_controls(self.source, self.home, self.defaults)
        target = self.directory / 'openbox.xml'
        tree = ET.fromstring(target.read_text())
        self.assertEqual(tree.find('.//ob:mouse//ob:menu', self.ns).text, 'vm116-menu')
        bindings = tree.findall('ob:keyboard/ob:keybind', self.ns)
        self.assertEqual({b.get('key') for b in bindings}, {'C-A-t', 'C-A-e', 'W-e', 'C-A-space'})
        self.assertEqual(len(list((self.directory / 'applications').glob('*.desktop'))), 7)
        self.assertEqual((installer.WORKSPACE / 'bin/workstation').stat().st_mode & 0o777, 0o700)
        panel = self.directory / 'tint2.conf'
        panel.write_text('user panel customization\n')
        menu = self.directory / 'workstation-menu.xml'
        menu.write_text('user menu customization\n')
        settings = installer.WORKSPACE / 'editor/vscode/data/User/settings.json'
        self.assertIn('VM116', json.loads(settings.read_text())['window.title'])
        settings.write_text('{"editor.fontSize": 16}\n')
        initial = target.read_text()
        installer.desktop_controls(self.source, self.home, self.defaults)
        self.assertEqual(target.read_text(), initial)
        self.assertEqual(panel.read_text(), 'user panel customization\n')
        self.assertEqual(menu.read_text(), 'user menu customization\n')
        self.assertEqual(settings.read_text(), '{"editor.fontSize": 16}\n')

    def test_user_keyboard_and_mouse_actions_are_retained(self):
        original = self.home / '.config/openbox/rc.xml'
        original.parent.mkdir(parents=True)
        content = self.defaults.read_text().replace('<keyboard/>', '''<keyboard>
<keybind key="C-A-T"><action name="Execute"><command>preferred-terminal</command></action></keybind>
</keyboard>''')
        original.write_text(content)
        installer.desktop_controls(self.source, self.home, self.defaults)
        tree = ET.fromstring((self.directory / 'openbox.xml').read_text())
        self.assertEqual(tree.find('.//ob:mouse//ob:menu', self.ns).text, 'root-menu')
        self.assertEqual(tree.find('.//ob:keybind[@key="C-A-T"]//ob:command', self.ns).text, 'preferred-terminal')
        self.assertEqual(original.read_text(), content)
        self.assertIsNone(tree.find('.//ob:keybind[@key="C-A-t"]', self.ns))

    def test_configuration_update_retains_private_rollback(self):
        target = self.directory / 'openbox.xml'
        original = self.defaults.read_text()
        target.write_text(original)
        installer.desktop_controls(self.source, self.home, self.defaults)
        backup, = self.directory.glob('openbox.xml.before-*')
        self.assertEqual(backup.read_text(), original)
        self.assertEqual(backup.stat().st_mode & 0o777, 0o600)

    def test_browser_launcher_starts_and_focuses_without_restart(self):
        with mock.patch('sys.argv', ['workstation', 'chromium']), \
             mock.patch.object(launcher.os, 'chdir'), \
             mock.patch.object(launcher.os, 'umask'), \
             mock.patch.dict(launcher.os.environ, {}, clear=True), \
             mock.patch.object(launcher.subprocess, 'run') as run:
            run.side_effect = [mock.Mock(returncode=0), mock.Mock(returncode=0, stdout='123\n'), mock.Mock(returncode=0)]
            launcher.main()
            self.assertEqual(run.call_args_list[0].args[0], ['systemctl', '--user', 'start', 'codex-chromium.service'])
            self.assertEqual(run.call_args_list[-1].args[0], ['xdotool', 'windowactivate', '--sync', '123'])
            self.assertEqual(launcher.os.environ['XDG_CONFIG_HOME'], '/workspace/desktop-user/config')

    def test_primary_editor_uses_durable_code_launcher(self):
        with mock.patch('sys.argv', ['workstation', 'editor']), \
             mock.patch.object(launcher.os, 'chdir') as chdir, \
             mock.patch.object(launcher.os, 'umask'), \
             mock.patch.dict(launcher.os.environ, {}, clear=True), \
             mock.patch.object(launcher.os, 'execvpe', side_effect=SystemExit(0)) as execute:
            with self.assertRaises(SystemExit):
                launcher.main()
            chdir.assert_called_once_with('/workspace/repos')
            self.assertEqual(execute.call_args.args[:2], (
                '/workspace/bin/code', ['/workspace/bin/code', '/workspace/repos']))
            self.assertEqual(execute.call_args.args[2]['DISPLAY'], ':1')

    def test_gradle_default_points_to_canonical_cache_and_is_repeatable(self):
        cache = installer.WORKSPACE / 'cache/gradle'
        cache.mkdir(parents=True)
        (cache / 'gradle.properties').write_text('org.gradle.parallel=true\n')
        installer.persistent_gradle(self.home)
        installer.persistent_gradle(self.home)
        self.assertEqual((self.home / '.gradle').resolve(), cache.resolve())
        self.assertEqual((self.home / '.gradle/gradle.properties').read_text(), 'org.gradle.parallel=true\n')

    def test_existing_gradle_settings_are_never_replaced(self):
        existing = self.home / '.gradle'
        existing.mkdir()
        settings = existing / 'gradle.properties'
        settings.write_text('org.gradle.parallel=false\n')
        with self.assertRaises(RuntimeError):
            installer.persistent_gradle(self.home)
        self.assertFalse(existing.is_symlink())
        self.assertEqual(settings.read_text(), 'org.gradle.parallel=false\n')

    def test_unrelated_gradle_symlink_is_preserved(self):
        existing = self.home / '.gradle'
        other = self.root / 'other-cache'
        existing.symlink_to(other, target_is_directory=True)
        with self.assertRaises(RuntimeError):
            installer.persistent_gradle(self.home)
        self.assertEqual(existing.readlink(), other)


class SvelteSupport(unittest.TestCase):
    def test_existing_older_or_newer_extension_is_preserved(self):
        for version in ('109.0.0', '110.3.4', '999.0.0'):
            with self.subTest(version=version), \
                 mock.patch.object(installer.subprocess, 'check_output',
                                   return_value=f'other.extension@1.0\nSvelte.svelte-vscode@{version}\n'), \
                 mock.patch.object(installer.subprocess, 'run') as run:
                self.assertEqual(installer.svelte_support(), f'Svelte.svelte-vscode@{version}')
                run.assert_not_called()

    def test_absent_extension_uses_exact_version_and_durable_launcher(self):
        with mock.patch.object(installer.subprocess, 'check_output',
                               side_effect=['other.extension@1.0\n', 'svelte.svelte-vscode@110.3.4\n']), \
             mock.patch.object(installer.subprocess, 'run') as run:
            self.assertEqual(installer.svelte_support(), 'svelte.svelte-vscode@110.3.4')
            run.assert_called_once_with(
                ['/usr/local/bin/code', '--install-extension', 'svelte.svelte-vscode@110.3.4'],
                check=True, stdin=subprocess.DEVNULL, timeout=180)

    def test_failed_inventory_never_triggers_install(self):
        with mock.patch.object(installer.subprocess, 'check_output',
                               side_effect=subprocess.CalledProcessError(1, 'code')), \
             mock.patch.object(installer.subprocess, 'run') as run:
            with self.assertRaises(subprocess.CalledProcessError):
                installer.svelte_support()
            run.assert_not_called()

    def test_successful_command_requires_exact_installed_version(self):
        with mock.patch.object(installer.subprocess, 'check_output',
                               side_effect=['', 'svelte.svelte-vscode@999.0.0\n']), \
             mock.patch.object(installer.subprocess, 'run'):
            with self.assertRaisesRegex(RuntimeError, 'did not report'):
                installer.svelte_support()


class EditorPackageLauncher(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.bin = self.root / 'bin'
        self.bin.mkdir()
        self.installer = Path(__file__).with_name('install-editor.sh').resolve()
        self.wrapper = Path(__file__).with_name('editor.sh').resolve()
        self.target = self.root / 'code'
        self.apt_marker = self.root / 'apt-called'
        for name, script in {
            'dpkg-query': '#!/bin/sh\nprintf "%s\\n" "${EDITOR_TEST_PACKAGE_STATE}"\n',
            'apt-get': '#!/bin/sh\nprintf unexpected > "$EDITOR_TEST_APT_MARKER"\nexit 99\n',
            'curl': '#!/bin/sh\nexit 99\n',
        }.items():
            command = self.bin / name
            command.write_text(script)
            command.chmod(0o700)

    def tearDown(self):
        self.temporary.cleanup()

    def run_installer(self, state='installed 99.0.0'):
        environment = dict(os.environ, PATH=f'{self.bin}:{os.environ["PATH"]}',
                           EDITOR_TEST_PACKAGE_STATE=state, EDITOR_TEST_APT_MARKER=str(self.apt_marker))
        result = subprocess.run(['bash', '-c', 'source "$1"; install_editor "$2" "$3"',
                                 'editor-test', str(self.installer), str(self.wrapper), str(self.target)],
                                env=environment, text=True, capture_output=True)
        self.assertFalse(self.apt_marker.exists(), 'Preserving an installed version must not call apt')
        return result

    def test_existing_newer_package_still_gets_durable_launcher(self):
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Preserving installed VS Code 99.0.0', result.stdout)
        self.assertEqual(self.target.read_bytes(), self.wrapper.read_bytes())
        self.assertEqual(self.target.stat().st_mode & 0o777, 0o755)

    def test_identical_launcher_is_not_rewritten(self):
        self.target.write_bytes(self.wrapper.read_bytes())
        self.target.chmod(0o755)
        os.utime(self.target, ns=(1234567890000000000, 1234567890000000000))
        before = self.target.stat().st_mtime_ns
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.target.stat().st_mtime_ns, before)

    def test_unrelated_launcher_is_preserved(self):
        self.target.write_text('existing custom launcher\n')
        result = self.run_installer()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Preserve the unrelated launcher', result.stderr)
        self.assertEqual(self.target.read_text(), 'existing custom launcher\n')

    def test_symlink_is_preserved_even_if_contents_match(self):
        self.target.symlink_to(self.wrapper)
        result = self.run_installer()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.target.readlink(), self.wrapper)

    def test_partial_package_does_not_create_launcher(self):
        result = self.run_installer('unpacked 1.149.0')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('incomplete package state', result.stderr)
        self.assertFalse(self.target.exists())


if __name__ == '__main__':
    unittest.main()
