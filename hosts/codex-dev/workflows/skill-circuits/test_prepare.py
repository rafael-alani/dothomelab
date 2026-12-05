import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location('vm_skills', Path(__file__).with_name('prepare.py'))
workflow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(workflow)


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.source = self.root / 'repos/skills'
        self.source.mkdir(parents=True)
        self.git('init', '-q')
        self.git('config', 'user.email', 'fixture@example.invalid')
        self.git('config', 'user.name', 'Fixture')
        (self.source / 'tracked.txt').write_text('committed\n')
        (self.source / '.gitignore').write_text('private.env\n')
        self.git('add', '.')
        self.git('commit', '-qm', 'Fixture')

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.source), *args], stderr=subprocess.DEVNULL)

    def test_snapshot_preserves_dirty_source_and_excludes_ignored_inputs(self):
        path = self.source / 'tracked.txt'
        path.write_text('staged\n')
        self.git('add', 'tracked.txt')
        path.write_text('working\n')
        (self.source / 'private.env').write_text('not a build input')
        before = self.git('status', '--porcelain=v1')
        index = self.git('show', ':tracked.txt')
        destination = self.root / 'snapshot'
        receipt = workflow.snapshot(self.source, destination)
        self.assertEqual((destination / 'tracked.txt').read_text(), 'working\n')
        self.assertFalse((destination / 'private.env').exists())
        self.assertFalse((destination / '.git').exists())
        self.assertEqual(self.git('status', '--porcelain=v1'), before)
        self.assertEqual(self.git('show', ':tracked.txt'), index)
        self.assertEqual(receipt['gitStatus'], before.decode())
        self.assertEqual(receipt['trackedHashes']['tracked.txt'], workflow.adapter.digest(path))
        self.assertEqual(destination.stat().st_mode & 0o777, 0o755)
        self.assertEqual((destination / 'tracked.txt').stat().st_mode & 0o777, 0o644)

    def test_readable_input_copy_preserves_private_original_permissions(self):
        artifacts = self.root / 'artifacts'
        source = artifacts / 'core-source/build.gradle.kts'
        source.parent.mkdir(parents=True, mode=0o700)
        source.write_text('reviewed build')
        source.chmod(0o600)
        manifest = {'coreSource': {'build.gradle.kts': workflow.adapter.digest(source)},
                    'dependencies': {'core': [], 'skills': []}}
        (artifacts / 'manifest.json').write_text(json.dumps(manifest))
        destination = self.root / 'copied-inputs'
        workflow.copy_inputs(artifacts, destination, manifest)
        self.assertEqual(source.stat().st_mode & 0o777, 0o600)
        self.assertEqual(source.parent.stat().st_mode & 0o777, 0o700)
        copied = destination / 'core-source/build.gradle.kts'
        self.assertEqual(copied.read_bytes(), source.read_bytes())
        self.assertEqual(copied.stat().st_mode & 0o777, 0o644)
        self.assertEqual(copied.parent.stat().st_mode & 0o777, 0o755)

    def test_snapshot_refuses_untracked_and_symlink_inputs(self):
        untracked = self.source / 'new.java'
        untracked.write_text('class New {}')
        with self.assertRaisesRegex(ValueError, 'git add'):
            workflow.snapshot(self.source, self.root / 'untracked-output')
        self.assertFalse((self.root / 'untracked-output').exists())
        untracked.unlink()
        (self.source / 'link').symlink_to('/etc/passwd')
        self.git('add', 'link')
        with self.assertRaisesRegex(ValueError, 'symlinks'):
            workflow.snapshot(self.source, self.root / 'link-output')

    def test_snapshot_refuses_lfs_pointer_and_existing_destination(self):
        destination = self.root / 'existing'
        destination.mkdir()
        (destination / 'keep').write_text('retained')
        with self.assertRaises(FileExistsError):
            workflow.snapshot(self.source, destination)
        self.assertEqual((destination / 'keep').read_text(), 'retained')
        (self.source / 'tracked.txt').write_text('version https://git-lfs.github.com/spec/v1\noid sha256:0000\n')
        with self.assertRaisesRegex(ValueError, 'Git LFS'):
            workflow.snapshot(self.source, self.root / 'lfs-output')

    def test_snapshot_refuses_commit_that_changes_enumerated_index(self):
        original_git = workflow.git
        changed = False
        def concurrent_commit(source, *args):
            nonlocal changed
            result = original_git(source, *args)
            if args == ('ls-files', '--stage', '-z') and not changed:
                changed = True
                (self.source / 'added-during-snapshot.txt').write_text('must not disappear')
                self.git('add', 'added-during-snapshot.txt')
                self.git('commit', '-qm', 'Concurrent change')
            return result
        with patch.object(workflow, 'git', side_effect=concurrent_commit):
            with self.assertRaisesRegex(ValueError, 'Source changed during snapshot'):
                workflow.snapshot(self.source, self.root / 'racing-snapshot')

    def test_pointer_update_failure_keeps_previous_json_intact(self):
        path = self.root / 'environment.json'
        workflow.write_json(path, {'current': 'previous'}, exclusive=True)
        before = path.read_bytes()
        with patch.object(workflow.os, 'replace', side_effect=OSError('interrupted replacement')):
            with self.assertRaisesRegex(OSError, 'interrupted'):
                workflow.write_json(path, {'current': 'new'})
        self.assertEqual(path.read_bytes(), before)
        self.assertFalse(list(self.root.glob('.environment.json-*')))
        workflow.write_json(path, {'current': 'new'})
        self.assertEqual(json.loads(path.read_text()), {'current': 'new'})
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_prepare_refuses_existing_environment_without_touching_data(self):
        base = self.root / 'development/skill-circuits'
        directory = base / 'existing'
        directory.mkdir(parents=True)
        (directory / 'mysql').mkdir()
        (directory / 'mysql/data').write_text('database')
        artifacts = self.root / 'artifacts/exact'
        artifacts.mkdir(parents=True)
        with patch.object(workflow, 'BASE', base), patch.object(workflow, 'REPOS', self.root / 'repos'), \
             patch.object(workflow, 'ARTIFACTS', self.root / 'artifacts'), \
             patch.object(workflow.os, 'geteuid', return_value=0), \
             patch.object(workflow.os.path, 'ismount', return_value=True), \
             patch.object(workflow, 'checked_inputs') as checked:
            with self.assertRaisesRegex(ValueError, 'Preserve existing'):
                workflow.initialize(directory, self.source, artifacts)
            checked.assert_not_called()
        self.assertEqual((directory / 'mysql/data').read_text(), 'database')

    def test_new_runtime_paths_have_their_actual_container_writer_owners(self):
        base = self.root / 'development/skill-circuits'
        directory = base / 'new'
        artifacts = self.root / 'artifacts/exact'
        artifacts.mkdir(parents=True)
        (artifacts / 'manifest.json').write_text('{}')
        with patch.object(workflow, 'BASE', base), patch.object(workflow, 'REPOS', self.root / 'repos'), \
             patch.object(workflow, 'ARTIFACTS', self.root / 'artifacts'), \
             patch.object(workflow, 'INITIAL_SKILLS_SHA', self.git('rev-parse', 'HEAD').decode().strip()), \
             patch.object(workflow.os, 'geteuid', return_value=0), \
             patch.object(workflow.os.path, 'ismount', return_value=True), \
             patch.object(workflow, 'checked_inputs', return_value={}), \
             patch.object(workflow, 'copy_inputs'), patch.object(workflow.os, 'chown') as chown:
            workflow.initialize(directory, self.source, artifacts)
        chown.assert_any_call(directory / 'mysql', 999, 999)
        chown.assert_any_call(directory / 'seed-state', 0, 0)
        chown.assert_any_call(directory, 1000, 1000)
        self.assertEqual((directory / 'seed-state').stat().st_mode & 0o777, 0o700)
        self.assertEqual(directory.stat().st_mode & 0o777, 0o700)

    def test_generated_admin_seed_is_readable_without_dac_override(self):
        directory = self.root / 'new-environment'
        source = self.root / 'seed-source'
        (source / 'end_to_end/src/test/resources/mysql/1_after_labracore').mkdir(parents=True)
        workflow.adapter.preview_seed(source, directory)
        seed = directory / 'core-seed'
        admin = seed / '99_preview_admin.sql'
        admin.chmod(0o600)
        workflow.readable_copy(seed)
        self.assertEqual(seed.stat().st_mode & 0o777, 0o755)
        self.assertEqual(admin.stat().st_mode & 0o777, 0o644)
        self.assertEqual(admin.read_text(), workflow.adapter.ADMIN_FIXTURE)

    def test_compose_is_private_network_isolated_and_bounded(self):
        text = workflow.vm_overlay(Path('/workspace/development/skill-circuits/one'),
                                   Path('/snapshot'), 'fixture:one')
        self.assertEqual(text.count('ports: !override'), 3)
        self.assertIn('127.0.0.1:18084:8084', text)
        self.assertNotIn('3306:', text)
        self.assertIn('internal: true', text)
        self.assertIn('mem_limit: 1792m\n    memswap_limit: 1792m', text)
        self.assertIn('mem_limit: 768m\n    memswap_limit: 768m', text)
        self.assertIn('-Xmx384m -XX:ActiveProcessorCount=1', text)
        self.assertIn('SENTRY_DSN: ""', text)
        self.assertIn('OTEL_SDK_DISABLED: "true"', text)
        self.assertIn('io.vm116.skill-circuits.role: app', text)
        self.assertIn('profiles: [tracing]', text)

    def test_build_refuses_running_app_before_creating_output(self):
        with patch.object(workflow, 'running_projects', return_value={'another'}):
            with self.assertRaisesRegex(ValueError, 'Stop'):
                workflow.build(self.root / 'absent', {})
        self.assertFalse((self.root / 'absent').exists())

    def test_failed_build_preserves_data_source_and_previous_generation(self):
        directory = self.root / 'development/skill-circuits/one'
        (directory / 'builds/previous').mkdir(parents=True)
        (directory / 'mysql').mkdir()
        (directory / 'mysql/data').write_text('retained database')
        (directory / 'core-seed').mkdir()
        (directory / 'core-seed/keep.sql').write_text('retained seed')
        state = {'source': str(self.source), 'artifacts': str(self.root / 'artifacts'),
                 'project': 'vm116-skills-one', 'current': 'previous'}
        with patch.object(workflow, 'running_projects', return_value=set()), \
             patch.object(workflow, 'checked_inputs', return_value={}), \
             patch.object(workflow, 'check_source_contract'), \
             patch.object(workflow.os, 'geteuid', return_value=1000), \
             patch.object(workflow.os, 'getegid', return_value=1000), \
             patch.object(workflow.adapter, 'run') as command, \
             patch.object(workflow.adapter, 'prepare', side_effect=RuntimeError('build failed')) as build:
            with self.assertRaisesRegex(RuntimeError, 'build failed'):
                workflow.build(directory, state)
        options = build.call_args.kwargs
        self.assertTrue(options['preserve_schema_validation'])
        self.assertFalse(options['prepare_runtime'])
        self.assertEqual(options['runtime_directory'], directory)
        self.assertEqual(options['builder_options']['cpus'], 1)
        self.assertEqual(options['builder_options']['memory'], '1280m')
        self.assertEqual(options['builder_options']['user'], '1000:1000')
        self.assertEqual(options['javac_heap'], '768m')
        self.assertEqual(options['image_build_env']['DOCKER_BUILDKIT'], '0')
        self.assertEqual(options['docker_command'], workflow.DOCKER)
        self.assertEqual(command.call_args.args, (*workflow.DOCKER, 'pull', workflow.DATABASE_IMAGE))
        self.assertEqual(state['current'], 'previous')
        self.assertEqual((directory / 'mysql/data').read_text(), 'retained database')
        self.assertEqual((directory / 'core-seed/keep.sql').read_text(), 'retained seed')
        self.assertFalse(self.git('status', '--porcelain=v1'))
        self.assertEqual(len(list((directory / 'builds').iterdir())), 2)

    def test_start_requires_quiet_validation_and_never_builds(self):
        directory = self.root / 'development/skill-circuits/one'
        (directory / 'builds/build-one').mkdir(parents=True)
        state = {'project': 'vm116-skills-one', 'current': 'build-one'}
        with patch.object(workflow, 'running_projects', return_value=set()), \
             patch.object(workflow, 'check_runtime_contract'), \
             patch.object(workflow.proxy, 'start') as proxy_start, \
             patch.object(workflow.subprocess, 'run', side_effect=subprocess.CalledProcessError(1, 'config')) as run:
            with self.assertRaises(subprocess.CalledProcessError):
                workflow.operate('start', directory, state)
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[0][-2:], ['config', '--quiet'])
            proxy_start.assert_not_called()
        with patch.object(workflow, 'running_projects', return_value=set()), \
             patch.object(workflow, 'check_runtime_contract', return_value='owned:image'), \
             patch.object(workflow.proxy, 'start') as proxy_start, \
             patch.object(workflow.subprocess, 'run') as run:
            calls = Mock()
            calls.attach_mock(run, 'compose')
            calls.attach_mock(proxy_start, 'proxy')
            workflow.operate('start', directory, state)
            self.assertEqual(run.call_args_list[0].args[0][-2:], ['config', '--quiet'])
            self.assertIn('--no-build', run.call_args_list[1].args[0])
            self.assertEqual(run.call_args_list[1].args[0][-2:], ['database', 'skills'])
            self.assertEqual([call[0] for call in calls.mock_calls], ['compose', 'compose', 'proxy'])
            proxy_start.assert_called_once_with(directory, state['project'], 'owned:image')

    def test_start_rejects_changed_base_compose_and_generated_policy(self):
        directory = self.root / 'development/skill-circuits/one'
        generation = directory / 'builds/build-one'
        source = generation / 'source'
        (source / 'end_to_end').mkdir(parents=True)
        base = source / 'end_to_end/compose.yml'
        base.write_text('services: {}\n')
        contracts = {'end_to_end/compose.yml': workflow.adapter.digest(base)}
        image = 'branchline-skills:vm116-skills-one-0123abcd'
        state = {'project': 'vm116-skills-one', 'current': 'build-one'}
        (generation / 'build-provenance.json').write_text(json.dumps({'images': {'skills': image}}))
        override = generation / 'compose.override.yaml'
        canonical = workflow.vm_overlay(directory, source, image)
        with patch.object(workflow, 'SOURCE_CONTRACTS', contracts), \
             patch.object(workflow, 'running_projects', return_value=set()), \
             patch.object(workflow.subprocess, 'run') as run:
            for target in (base, override):
                with self.subTest(target=target.name):
                    base.write_text('services: {}\n')
                    override.write_text(canonical)
                    target.write_text(target.read_text() + '\nprivileged: true\n')
                    with self.assertRaisesRegex(ValueError, 'contract changed|policy changed'):
                        workflow.operate('start', directory, state)
                    run.assert_not_called()
            base.write_text('services: {}\n')
            override.write_text(canonical)
            workflow.check_runtime_contract(directory, state, generation)

    def test_stop_only_stops_this_compose_project_and_preserves_files(self):
        directory = self.root / 'development/skill-circuits/one'
        (directory / 'builds/build-one').mkdir(parents=True)
        with patch.object(workflow.proxy, 'stop') as proxy_stop, patch.object(workflow.subprocess, 'run') as run:
            calls = Mock()
            calls.attach_mock(proxy_stop, 'proxy')
            calls.attach_mock(run, 'compose')
            workflow.operate('stop', directory, {'project': 'vm116-skills-one', 'current': 'build-one'})
            self.assertEqual([call[0] for call in calls.mock_calls], ['proxy', 'compose'])
        command = run.call_args.args[0]
        self.assertEqual(command[-3:], ['stop', 'skills', 'database'])
        self.assertIn('vm116-skills-one', command)
        self.assertEqual(command[:3], list(workflow.DOCKER))
        self.assertNotIn('down', command)
        self.assertTrue((directory / 'builds/build-one').exists())

    def test_foreign_proxy_refusal_preserves_app(self):
        directory = self.root / 'development/skill-circuits/one'
        with patch.object(workflow.proxy, 'stop', side_effect=ValueError('foreign proxy')), \
             patch.object(workflow.subprocess, 'run') as run:
            with self.assertRaisesRegex(ValueError, 'foreign proxy'):
                workflow.operate('stop', directory, {'project': 'vm116-skills-one', 'current': 'build-one'})
            run.assert_not_called()


class ProxyTests(unittest.TestCase):
    def test_units_are_loopback_only_and_run_no_privileged_script(self):
        units = workflow.proxy.unit_contents('vm116-skills-one', '172.18.0.3')
        socket_text, service = units.values()
        self.assertIn('ListenStream=127.0.0.1:18084', socket_text)
        self.assertIn('systemd-socket-proxyd 172.18.0.3:8084', service)
        for setting in ['DynamicUser=yes', 'NoNewPrivileges=yes', 'ProtectSystem=strict',
                        'ProtectHome=yes', 'PrivateTmp=yes', 'MemoryMax=32M', 'MemorySwapMax=0', 'TasksMax=16']:
            self.assertIn(setting, service)
        self.assertNotIn('python', service)
        self.assertNotIn('docker', service)

    def test_rejects_malformed_or_noncontainer_addresses(self):
        for value in ['172.18.0.3\nExecStart=/bin/sh', '::1', '127.0.0.1', '0.0.0.0', '8.8.8.8', '169.254.1.1']:
            with self.subTest(value=value), self.assertRaises(ValueError):
                workflow.proxy.unit_contents('vm116-skills-one', value)

    def test_actual_target_requires_owned_healthy_image_and_internal_ipv4(self):
        project = 'vm116-skills-one'
        image = 'branchline-skills:vm116-skills-one-0123abcd'
        networks = {project + '_default': {'IPAddress': '172.18.0.3', 'GlobalIPv6Address': ''}}
        ports = {'8084/tcp': [{'HostIp': '127.0.0.1', 'HostPort': '18084'}]}
        details = [image, 'sha256:fixture', True, 'healthy', networks, ports, {}, project, 'skills', 'app']
        def replies(item, internal=True):
            return ['container-id', json.dumps(item), 'sha256:fixture', json.dumps([internal, 'bridge', [{'Subnet':'172.18.0.0/16'}]])]
        with patch.object(workflow.proxy, 'command', side_effect=replies(details)):
            self.assertEqual(workflow.proxy.inspect_target(project, image)['address'], '172.18.0.3')
        for index, value in [(0, 'foreign:image'), (3, 'unhealthy'), (6, ports), (7, 'other-project')]:
            changed = details.copy()
            changed[index] = value
            with self.subTest(index=index), patch.object(workflow.proxy, 'command', side_effect=replies(changed)):
                with self.assertRaises(ValueError):
                    workflow.proxy.inspect_target(project, image)
        with patch.object(workflow.proxy, 'command', side_effect=replies(details, False)):
            with self.assertRaisesRegex(ValueError, 'internal bridge'):
                workflow.proxy.inspect_target(project, image)

    def test_foreign_unit_is_never_replaced_or_stopped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            units, state = root / 'units', root / 'state'
            units.mkdir(); state.mkdir(mode=0o700)
            name = workflow.proxy.unit_names('vm116-skills-one')[0]
            foreign = units / name
            foreign.write_text('foreign unit\n')
            with patch.object(workflow.proxy, 'UNIT_DIR', units), patch.object(workflow.proxy, 'STATE_DIR', state), \
                 patch.object(workflow.proxy, 'OWNER_UID', os.geteuid()), \
                 patch.object(workflow.proxy, 'unit_metadata', return_value={'LoadState':'loaded', 'FragmentPath':str(foreign), 'DropInPaths':''}), \
                 patch.object(workflow.proxy.subprocess, 'run') as run:
                with self.assertRaisesRegex(ValueError, 'foreign proxy unit'):
                    workflow.proxy.stop('vm116-skills-one')
                run.assert_not_called()
                self.assertEqual(foreign.read_text(), 'foreign unit\n')

    def test_foreign_listener_is_refused_before_unit_writes(self):
        with patch.object(workflow.proxy.socket, 'socket') as sock:
            sock.return_value.__enter__.return_value.bind.side_effect = OSError('in use')
            with self.assertRaisesRegex(ValueError, 'existing listener'):
                workflow.proxy.port_available()
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / 'proxy'
            binary.write_text('fixture'); binary.chmod(0o755)
            with patch.object(workflow.proxy, 'PROXY_BINARY', binary), \
                 patch.object(workflow.proxy, 'require_root'), \
                 patch.object(workflow.proxy, 'inspect_target', return_value={'address':'172.18.0.3'}), \
                 patch.object(workflow.proxy, 'owned_state', return_value=None), \
                 patch.object(workflow.proxy.subprocess, 'run', return_value=Mock(returncode=1)), \
                 patch.object(workflow.proxy, 'port_available', side_effect=ValueError('existing listener')), \
                 patch.object(workflow.proxy, 'atomic_write') as write:
                with self.assertRaisesRegex(ValueError, 'existing listener'):
                    workflow.proxy.start(Path('/fixture'), 'vm116-skills-one', 'owned:image')
                write.assert_not_called()

    def test_stop_only_disables_owned_proxy_units(self):
        project = 'vm116-skills-one'
        names = workflow.proxy.unit_names(project)
        with patch.object(workflow.proxy, 'require_root'), \
             patch.object(workflow.proxy, 'owned_state', return_value={'project':project}), \
             patch.object(workflow.proxy, 'atomic_write'), \
             patch.object(workflow.proxy.subprocess, 'run') as run:
            workflow.proxy.stop(project)
        self.assertEqual([call.args[0] for call in run.call_args_list], [
            ['systemctl', 'disable', '--now', names[0]], ['systemctl', 'stop', names[1]]])

    def test_owned_refresh_retains_previous_units_and_target(self):
        proxy = workflow.proxy
        project = 'vm116-skills-one'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            units, state = root / 'units', root / 'state'
            units.mkdir(); state.mkdir(mode=0o700)
            binary = root / 'socket-proxyd'
            binary.write_text('fixture'); binary.chmod(0o755)
            target = {'address':'172.18.0.3', 'image':'owned:image'}
            def metadata(name):
                path = units / name
                return {'LoadState':'loaded' if path.exists() else 'not-found',
                        'FragmentPath':str(path) if path.exists() else '', 'DropInPaths':''}
            with patch.object(proxy, 'UNIT_DIR', units), patch.object(proxy, 'STATE_DIR', state), \
                 patch.object(proxy, 'OWNER_UID', os.geteuid()), patch.object(proxy, 'PROXY_BINARY', binary), \
                 patch.object(proxy, 'inspect_target', side_effect=lambda *args: dict(target)), \
                 patch.object(proxy, 'unit_metadata', side_effect=metadata), \
                 patch.object(proxy, 'port_available') as available, \
                 patch.object(proxy.subprocess, 'run', return_value=Mock(returncode=1)) as run:
                proxy.start(root, project, 'owned:image')
                saved = json.loads((state / (project + '.json')).read_text())
                target['address'] = '172.18.0.4'
                run.return_value.returncode = 0
                proxy.start(root, project, 'owned:image')
                self.assertEqual(available.call_count, 1)
            backups = list(state.glob(project + '.before-*.json'))
            self.assertEqual(len(backups), 1)
            self.assertEqual(json.loads(backups[0].read_text()), saved)
            current = json.loads((state / (project + '.json')).read_text())
            self.assertEqual(current['target']['address'], '172.18.0.4')
            for name in proxy.unit_names(project):
                self.assertEqual((units / name).read_text(), current['units'][name])
                self.assertEqual((units / name).stat().st_mode & 0o777, 0o644)
            self.assertEqual((state / (project + '.json')).stat().st_mode & 0o777, 0o600)


if __name__ == '__main__':
    unittest.main()
