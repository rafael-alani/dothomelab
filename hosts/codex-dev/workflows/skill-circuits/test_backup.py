import importlib.util
from contextlib import nullcontext, redirect_stdout
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('vm_backup', Path(__file__).with_name('backup.py'))
backup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backup)
hook_spec = importlib.util.spec_from_file_location('vm_backup_hook', Path(__file__).resolve().parents[4] / 'backup/pbs/codex-dev-database-backup.py')
hook = importlib.util.module_from_spec(hook_spec)
hook_spec.loader.exec_module(hook)


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.env = self.root / 'environment'
        self.env.mkdir(mode=0o700)
        self.addCleanup(patch.stopall)
        patch.object(backup, 'ENVIRONMENT', self.env).start()
        for name in ('mysql', 'seed-state', 'builds'):
            (self.env / name).mkdir()
        self.generation = self.env / 'builds/build-one'
        self.init = self.generation / 'source/end_to_end/src/test/resources/mysql/0_before_start'
        self.init.mkdir(parents=True)
        (self.generation / 'build-provenance.json').write_text(json.dumps({
            'coreSha': backup.CORE_SHA, 'images': {'skills': 'branchline-skills:' + backup.PROJECT + '-0123abcd'}}))
        (self.env / 'environment.json').write_text(json.dumps({'format': 1, 'project': backup.PROJECT, 'current': 'build-one'}))
        self.database = {'container': 'abc012345678', 'imageId': 'sha256:fixture', 'status': 'running',
                         'health': 'healthy', 'generation': 'build-one', 'initDirectory': str(self.init)}
        self.fingerprint = {'tableCounts': {'labracore.concrete_person': 2, 'skills.course': 3},
                            'tableChecksums': {'labracore.concrete_person': 123, 'skills.course': 456},
                            'fixtureRoles': [['admin1', '5'], ['cseteacher1', '2']]}

    def make_backup(self):
        root = self.env / 'backups'
        root.mkdir(mode=0o700)
        directory = root / 'backup-one'
        directory.mkdir(mode=0o700)
        (directory / 'application.sql').write_text('-- private fixture SQL\n')
        receipt = {'status': 'complete', 'project': backup.PROJECT, 'schemas': list(backup.SCHEMAS),
                   'image': backup.IMAGE, 'dumpSha256': backup.digest(directory / 'application.sql'), **self.fingerprint}
        (directory / 'receipt.json').write_text(json.dumps(receipt))
        return directory

    def inspect_rows(self, *, foreign_mount=False, foreign_label=False, status='running'):
        labels = {'com.docker.compose.project': 'foreign' if foreign_label else backup.PROJECT,
                  'com.docker.compose.service': 'database'}
        mounts = [{'Type': 'bind', 'Source': '/foreign/mysql' if foreign_mount else str(self.env / 'mysql'),
                   'Destination': '/var/lib/mysql', 'RW': True},
                  {'Type': 'bind', 'Source': str(self.init), 'Destination': '/docker-entrypoint-initdb.d', 'RW': False}]
        return '\n'.join(map(json.dumps, (labels, mounts, backup.IMAGE, 'sha256:fixture', status, 'healthy')))

    def test_owned_database_requires_exact_labels_image_and_mounts(self):
        with patch.object(backup, 'capture', side_effect=['abc012345678', self.inspect_rows(), 'sha256:fixture']):
            self.assertEqual(backup.owned_database()['container'], 'abc012345678')
        for rows in (self.inspect_rows(foreign_mount=True), self.inspect_rows(foreign_label=True)):
            with patch.object(backup, 'capture', side_effect=['abc012345678', rows]):
                with self.assertRaises(ValueError):
                    backup.owned_database()

    def test_symlinked_recovery_paths_are_refused_without_writes(self):
        foreign = self.root / 'foreign'
        foreign.mkdir()
        (self.env / 'backups').symlink_to(foreign, target_is_directory=True)
        with patch.object(backup, 'fingerprints') as fingerprint:
            with self.assertRaisesRegex(ValueError, 'symlink'):
                backup.backup(self.database)
            fingerprint.assert_not_called()
        self.assertFalse(list(foreign.iterdir()))

    def test_retained_container_generation_survives_new_build_pointer(self):
        state = self.env / 'environment.json'
        state.write_text(json.dumps({'format': 1, 'project': backup.PROJECT, 'current': 'build-two'}))
        for status in ('running', 'exited'):
            with self.subTest(status=status), patch.object(backup, 'capture', side_effect=[
                    'abc012345678', self.inspect_rows(status=status), 'sha256:fixture']):
                result = backup.owned_database()
            self.assertEqual(result['generation'], 'build-one')
            self.assertEqual(result['status'], status)
            self.assertEqual(result['initDirectory'], str(self.init))

    def test_removed_container_is_cold_only_without_another_running_writer(self):
        with patch.object(backup, 'capture', side_effect=['', '']):
            self.assertEqual(backup.owned_database()['status'], 'absent')
        with patch.object(backup, 'capture', side_effect=['', 'abc123456789', json.dumps([
                {'Source': str(self.env / 'mysql'), 'RW': True}])]):
            with self.assertRaisesRegex(ValueError, 'unexpected running container'):
                backup.owned_database()

    def test_retained_generation_mapping_rejects_foreign_provenance(self):
        (self.generation / 'build-provenance.json').write_text(json.dumps({
            'coreSha': backup.CORE_SHA, 'images': {'skills': 'foreign:image'}}))
        with patch.object(backup, 'capture', side_effect=['abc012345678', self.inspect_rows()]):
            with self.assertRaisesRegex(ValueError, 'owned retained generation'):
                backup.owned_database()

    def test_deleted_fixture_identities_do_not_block_routine_backup(self):
        rows = 'labracore.concrete_person\t123\nskills.course\t456'
        with patch.object(backup, 'counts', return_value=self.fingerprint['tableCounts']), \
             patch.object(backup, 'query', side_effect=[rows, '']):
            self.assertEqual(backup.fingerprints('owned', None)['fixtureRoles'], [])

    def test_failed_dump_preserves_previous_successful_pointer(self):
        previous = self.make_backup()
        latest = previous.parent / 'latest.json'
        latest.write_text('{"current":"backup-one"}\n')
        original = latest.read_bytes()
        with patch.object(backup, 'fingerprints', return_value=self.fingerprint), \
             patch.object(backup.subprocess, 'run', side_effect=subprocess.CalledProcessError(1, 'dump')) as run:
            with self.assertRaises(subprocess.CalledProcessError):
                backup.backup(self.database)
        self.assertEqual(latest.read_bytes(), original)
        self.assertTrue((previous / 'application.sql').exists())
        args = run.call_args.args[0]
        self.assertEqual(args[:3], list(backup.DOCKER))
        self.assertIn('--single-transaction', args[-1])
        self.assertIn('$MYSQL_ROOT_PASSWORD', args[-1])
        self.assertNotIn('--password=', ' '.join(args))

    def test_successful_dump_records_counts_checksums_and_private_files(self):
        def dump(args, **kwargs):
            kwargs['stdout'].write(b'-- private fixture SQL\n')
        with patch.object(backup, 'fingerprints', return_value=self.fingerprint), \
             patch.object(backup.subprocess, 'run', side_effect=dump):
            result = backup.backup(self.database)
        directory = Path(result['backup'])
        self.assertEqual((directory / 'application.sql').stat().st_mode & 0o777, 0o600)
        self.assertEqual((directory / 'private.log').stat().st_mode & 0o777, 0o600)
        receipt = json.loads((directory / 'receipt.json').read_text())
        self.assertEqual(receipt['tableChecksums'], self.fingerprint['tableChecksums'])
        self.assertEqual(receipt['fixtureRoles'], self.fingerprint['fixtureRoles'])
        self.assertEqual(json.loads((directory.parent / 'latest.json').read_text())['current'], directory.name)

    def test_table_name_injection_and_nontransactional_engines_are_refused(self):
        for rows in ('skills\tbad`;DROP\tInnoDB', 'skills\tcourse\tMyISAM'):
            with patch.object(backup, 'query', return_value=rows) as query:
                with self.assertRaises(ValueError):
                    backup.counts('owned', None)
                self.assertEqual(query.call_count, 1)

    def test_changed_rows_with_same_count_are_detected(self):
        changed = {**self.fingerprint, 'tableChecksums': {'labracore.concrete_person': 999, 'skills.course': 456}}
        def dump(args, **kwargs):
            kwargs['stdout'].write(b'-- SQL\n')
        with patch.object(backup, 'fingerprints', side_effect=[self.fingerprint, changed]), \
             patch.object(backup.subprocess, 'run', side_effect=dump):
            with self.assertRaisesRegex(ValueError, 'changed'):
                backup.backup(self.database)
        self.assertFalse((self.env / 'backups/latest.json').exists())

    def test_restore_refuses_existing_target_before_container_creation(self):
        source = self.make_backup()
        target = self.env / 'restore-tests/existing'
        target.mkdir(parents=True)
        (target / 'keep').write_text('keep')
        with patch.object(backup, 'require_idle_restore'), patch.object(backup.subprocess, 'run') as run:
            with self.assertRaisesRegex(ValueError, 'must be new'):
                backup.restore_test(target, source, self.database)
            run.assert_not_called()
        self.assertEqual((target / 'keep').read_text(), 'keep')

    def test_restore_is_isolated_bounded_and_retains_data(self):
        source = self.make_backup()
        target = self.env / 'restore-tests/fresh'
        with patch.object(backup, 'require_idle_restore'), patch.object(backup.os, 'chown'), \
             patch.object(backup, 'query', return_value='1'), \
             patch.object(backup, 'fingerprints', return_value=self.fingerprint), \
             patch.object(backup, 'owned_restore_exists', return_value=True), \
             patch.object(backup.subprocess, 'run') as run:
            result = backup.restore_test(target, source, self.database)
        commands = [call.args[0] for call in run.call_args_list]
        launch = next(command for command in commands if command[3] == 'run')
        self.assertIn('--memory=768m', launch)
        self.assertIn('--memory-swap=768m', launch)
        self.assertIn('--cpus=1', launch)
        self.assertIn('--cap-drop=ALL', launch)
        self.assertIn(backup.IMAGE, launch)
        self.assertNotIn('--publish', launch)
        self.assertIn('--internal', commands[0])
        self.assertTrue(all(command[:3] == list(backup.DOCKER) for command in commands))
        credential = (target / 'runtime.env').read_text().partition('=')[2].strip()
        self.assertNotIn(credential, repr(commands))
        self.assertEqual((target / 'runtime.env').stat().st_mode & 0o777, 0o600)
        self.assertEqual(result['status'], 'passed')
        self.assertTrue((target / 'mysql').is_dir())
        self.assertTrue((source / 'application.sql').is_file())
        self.assertTrue(json.loads((target / 'result.json').read_text())['ownedRuntimeRemoved'])

    def test_restore_waits_past_temporary_socket_server_and_its_shutdown(self):
        source = self.make_backup()
        target = self.env / 'restore-tests/initializing'
        probes = []
        imported = []

        def startup_query(container, sql, log):
            self.assertFalse(imported, 'The dump must wait until initialization finishes')
            probes.append(sql)
            if sql == 'SELECT 1':
                return '1'  # The temporary server already accepts socket queries.
            self.assertEqual(sql, 'SELECT @@GLOBAL.skip_networking=0')
            if len(probes) == 1:
                return '0'
            if len(probes) == 2:
                raise subprocess.CalledProcessError(1, 'temporary-server-shutdown')
            return '1'

        def command(args, **_):
            if args[3:5] == ['exec', '--interactive']:
                self.assertEqual(len(probes), 3)
                imported.append(args)

        with patch.object(backup, 'require_idle_restore'), patch.object(backup.os, 'chown'), \
             patch.object(backup, 'query', side_effect=startup_query), \
             patch.object(backup.time, 'sleep') as sleep, \
             patch.object(backup, 'fingerprints', return_value=self.fingerprint), \
             patch.object(backup, 'owned_restore_exists', return_value=True), \
             patch.object(backup.subprocess, 'run', side_effect=command):
            result = backup.restore_test(target, source, self.database)
        self.assertEqual(len(imported), 1)
        self.assertEqual(sleep.call_count, 2)
        self.assertEqual(result['status'], 'passed')

    def test_timed_out_launch_stops_only_verified_owned_container(self):
        source = self.make_backup()
        target = self.env / 'restore-tests/timed-out'
        commands = []
        def command(args, **_):
            commands.append(args)
            if args[3] == 'run':
                raise subprocess.TimeoutExpired(args, 60)
        with patch.object(backup, 'require_idle_restore'), patch.object(backup.os, 'chown'), \
             patch.object(backup, 'owned_restore_exists', return_value=True), \
             patch.object(backup.subprocess, 'run', side_effect=command):
            with self.assertRaises(subprocess.TimeoutExpired):
                backup.restore_test(target, source, self.database)
        self.assertTrue(any(command[3] == 'stop' for command in commands))
        self.assertFalse(any(command[3] == 'rm' for command in commands))
        self.assertEqual(json.loads((target / 'result.json').read_text())['status'], 'failed')

    def test_cleanup_error_still_records_failure_and_retains_data(self):
        source = self.make_backup()
        target = self.env / 'restore-tests/stop-failed'
        def command(args, **_):
            if args[3] == 'stop':
                raise subprocess.CalledProcessError(1, 'stop')
        with patch.object(backup, 'require_idle_restore'), patch.object(backup.os, 'chown'), \
             patch.object(backup, 'query', return_value='1'), \
             patch.object(backup, 'fingerprints', return_value=self.fingerprint), \
             patch.object(backup, 'owned_restore_exists', return_value=True), \
             patch.object(backup.subprocess, 'run', side_effect=command):
            with self.assertRaises(subprocess.CalledProcessError):
                backup.restore_test(target, source, self.database)
        receipt = json.loads((target / 'result.json').read_text())
        self.assertEqual(receipt['status'], 'cleanup-error')
        self.assertFalse(receipt['ownedRuntimeRemoved'])
        self.assertTrue((target / 'mysql').is_dir())

    def test_restore_rejects_active_e2e_unit(self):
        with patch.object(backup, 'capture', side_effect=['', '', 'codex-skills-e2e-20261205.service loaded active running tests']):
            with self.assertRaisesRegex(ValueError, 'test/dependency'):
                backup.require_idle_restore()

    def test_cli_allows_stopped_source_restore_but_keeps_backup_health_gate(self):
        source = self.make_backup()
        target = self.env / 'restore-tests/stopped-source'
        with patch.object(backup.os, 'geteuid', return_value=0), \
             patch.object(backup.os.path, 'ismount', return_value=True), \
             patch.object(backup.os, 'umask'), \
             patch.object(backup, 'capture', return_value='codex-dev'), \
             patch.object(backup, 'operation_lock', side_effect=nullcontext), \
             patch.object(backup, 'owned_database') as owned, \
             patch.object(backup, 'restore_test', return_value={'status': 'passed'}) as restore, \
             patch.object(backup, 'backup') as dump, redirect_stdout(io.StringIO()):
            owned.return_value = {**self.database, 'status': 'exited', 'health': 'none'}
            with patch.object(sys, 'argv', ['backup.py', 'restore-test', '--directory', str(target), '--backup', str(source)]):
                backup.main()
            restore.assert_called_once_with(target, source, owned.return_value)
            with patch.object(sys, 'argv', ['backup.py', 'backup']):
                with self.assertRaisesRegex(ValueError, 'Backup requires a healthy'):
                    backup.main()
            dump.assert_not_called()
            restore.reset_mock()
            for status, health in (('created', 'none'), ('absent', 'none'), ('running', 'unhealthy')):
                owned.return_value = {**self.database, 'status': status, 'health': health}
                with self.subTest(status=status), patch.object(sys, 'argv', [
                        'backup.py', 'restore-test', '--directory', str(target), '--backup', str(source)]):
                    with self.assertRaises(ValueError):
                        backup.main()
            restore.assert_not_called()

    def test_cleanup_refuses_foreign_container_mount(self):
        rows = '\n'.join(map(json.dumps, ({'io.vm116.skill-circuits.recovery': 'true'},
                    [{'Type': 'bind', 'Source': '/foreign/data', 'Destination': '/var/lib/mysql'}],
                    '/restore-name', backup.IMAGE)))
        with patch.object(backup, 'capture', side_effect=['abc012345678', rows]):
            with self.assertRaisesRegex(ValueError, 'ownership changed'):
                backup.owned_restore_exists('restore-name', self.env / 'restore-tests/one/mysql')


class HookTests(unittest.TestCase):
    def test_unprovisioned_vm_does_not_make_fleet_backup_depend_on_it(self):
        with patch.object(hook.Path, 'is_file', return_value=False), \
             patch.object(hook.subprocess, 'check_output') as command:
            hook.main()
            command.assert_not_called()

    def test_guest_failure_and_timeout_are_not_successful_hooks(self):
        for response in ({'exited': 1, 'exitcode': 1, 'err-data': 'private'}, {'pid': 123}):
            with patch.object(hook.Path, 'is_file', return_value=True), \
                 patch.object(hook.subprocess, 'check_output', side_effect=['status: running', json.dumps(response)]):
                with self.assertRaises(RuntimeError):
                    hook.main()


if __name__ == '__main__':
    unittest.main()
