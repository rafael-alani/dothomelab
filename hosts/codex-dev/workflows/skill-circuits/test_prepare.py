import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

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
             patch.object(workflow.subprocess, 'run', side_effect=subprocess.CalledProcessError(1, 'config')) as run:
            with self.assertRaises(subprocess.CalledProcessError):
                workflow.operate('start', directory, state)
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[0][-2:], ['config', '--quiet'])
        with patch.object(workflow, 'running_projects', return_value=set()), \
             patch.object(workflow, 'check_runtime_contract'), \
             patch.object(workflow.subprocess, 'run') as run:
            workflow.operate('start', directory, state)
            self.assertEqual(run.call_args_list[0].args[0][-2:], ['config', '--quiet'])
            self.assertIn('--no-build', run.call_args_list[1].args[0])
            self.assertEqual(run.call_args_list[1].args[0][-2:], ['database', 'skills'])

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
        with patch.object(workflow.subprocess, 'run') as run:
            workflow.operate('stop', directory, {'project': 'vm116-skills-one', 'current': 'build-one'})
        command = run.call_args.args[0]
        self.assertEqual(command[-3:], ['stop', 'skills', 'database'])
        self.assertIn('vm116-skills-one', command)
        self.assertEqual(command[:3], list(workflow.DOCKER))
        self.assertNotIn('down', command)
        self.assertTrue((directory / 'builds/build-one').exists())


if __name__ == '__main__':
    unittest.main()
