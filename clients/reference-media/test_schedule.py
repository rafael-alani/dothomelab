import json
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from worker import run


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.support = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        (self.support / 'vault/.obsidian').mkdir(parents=True)
        (self.support / 'config.json').write_text(json.dumps({
            'vault': str(self.support / 'vault'), 'host': 'fixture.invalid',
            'instagram_saved_url': 'https://www.instagram.com/fixture/saved/'}))
        self.path = self.support / 'worker-state.json'
        self.path.write_text(json.dumps({'retry': {}, 'yaay_scan': 99000, 'instagram_scan': 99000}))
        self.clock = self.stack.enter_context(patch('worker.time.time', return_value=100000))
        self.transport = self.stack.enter_context(patch('worker.Transport')).return_value
        self.pending = []
        self.catalog = {}
        self.transport.request.side_effect = self.request
        self.browser = self.stack.enter_context(patch('worker.open_browser'))
        self.stack.enter_context(patch('worker.sync_playwright'))
        self.stack.enter_context(patch('worker.fresh_context'))
        self.stack.enter_context(patch('worker.publish'))
        self.stack.enter_context(patch('worker.thumbnail'))
        self.stack.enter_context(patch('builtins.print'))
        self.yaay = self.stack.enter_context(patch('worker.collect_yaay', return_value=(
            {'status': 'complete', 'gaps': []}, {})))
        self.instagram = self.stack.enter_context(patch('worker.advance', side_effect=self.scan))
        self.download = self.stack.enter_context(patch('worker.download', side_effect=self.media))

    def request(self, header):
        if header['action'] == 'catalog':
            return self.catalog
        if header['action'] == 'pending':
            return list(self.pending)
        if header['action'] == 'complete_post':
            self.pending = [i for i in self.pending if i['source_key'] != header['source_key']]
        return {}

    def scan(self, *args, **kwargs):
        args[3].write_text('{}')
        return {'status': 'complete'}

    def media(self, url, cookies, work):
        file = work / '0.mp4'
        file.write_bytes(b'fixture')
        return [{'file': file, 'ordinal': 0}]

    def state(self, **changes):
        value = json.loads(self.path.read_text())
        if changes:
            value.update(changes)
            self.path.write_text(json.dumps(value))
        return value

    def test_backfill_switches_to_daily_and_skips_all_io_until_due(self):
        run(self.support, 12)
        self.assertTrue(self.state()['daily_mode'])
        self.assertEqual(self.state()['next_fetch_after'], 186400)
        requests = self.transport.request.call_count
        self.clock.return_value = 100600
        before = self.path.read_bytes()
        run(self.support, 12)
        self.assertEqual(self.transport.request.call_count, requests)
        self.assertEqual(self.browser.call_count, 1)
        self.assertEqual(self.path.read_bytes(), before)
        # An overdue wake/login produces one session, without replaying missed days.
        self.clock.return_value = 400000
        run(self.support, 12)
        self.yaay.assert_called_once()
        self.assertIsNone(self.instagram.call_args.kwargs['page_budget'])
        self.assertEqual(self.state()['next_fetch_after'], 486400)
        run(self.support, 12)
        self.yaay.assert_called_once()

    def test_explicit_collection_acquisition_keeps_daily_schedule_and_exact_membership(self):
        self.pending = [{'source_key': 'instagram:' + key, 'url': 'https://example.invalid/' + key}
                        for key in ['grind', 'elsewhere', 'removed']]
        self.catalog = {'collections': [{'source': 'instagram', 'id': 'g', 'active': 1}],
                        'items': [{'source': 'instagram', 'id': key, 'source_key': 'instagram:' + key}
                                  for key in ['grind', 'elsewhere', 'removed']],
                        'memberships': [{'source': 'instagram', 'collection_id': 'g', 'item_id': 'grind', 'active': 1},
                                        {'source': 'instagram', 'collection_id': 'g', 'item_id': 'removed', 'active': 0},
                                        {'source': 'yaay', 'collection_id': 'g', 'item_id': 'elsewhere', 'active': 1}]}
        self.state(daily_mode=True, next_fetch_after=186400)
        run(self.support, 45, 'g')
        self.assertEqual(self.state()['completed_this_run'], 1)
        self.assertEqual(self.state()['next_fetch_after'], 186400)
        self.assertEqual([p['source_key'] for p in self.pending], ['instagram:elsewhere', 'instagram:removed'])
        self.yaay.assert_not_called()
        self.instagram.assert_not_called()

    def test_failed_original_does_not_keep_frequent_polling_alive(self):
        self.pending = [{'source_key': 'instagram:unavailable', 'url': 'https://example.invalid/p'}]
        self.state(retry={'instagram:unavailable': {'after': 200000, 'attempts': 1}})
        run(self.support, 12)
        self.assertTrue(self.state()['daily_mode'])
        self.assertEqual(self.state()['pending_posts'], 1)
        self.assertIn('instagram:unavailable', self.state()['retry'])
        self.download.assert_not_called()

    def test_interrupted_upload_retries_after_a_minute_and_old_delay_is_migrated_once(self):
        self.pending = [{'source_key': 'instagram:one', 'url': 'https://example.invalid/one'}]
        self.state(daily_mode=True, next_fetch_after=1,
            retry={'instagram:one': {'after': 107200, 'attempts': 1, 'error': 'BrokenPipeError'}})
        run(self.support, 12)
        self.assertEqual(self.state()['retry']['instagram:one']['after'], 100060)
        self.assertEqual(self.state()['next_fetch_after'], 100060)
        self.clock.return_value = 100060
        self.transport.put.side_effect = BrokenPipeError()
        run(self.support, 12)
        self.assertEqual(self.state()['retry']['instagram:one']['after'], 100180)
        self.clock.return_value = 100180
        self.transport.put.side_effect = None
        self.transport.put.return_value = {'id': 'a' * 64}
        run(self.support, 12)
        self.assertEqual(self.state()['retry'], {})
        self.assertEqual(self.pending, [])

    def test_finish_attempts_each_pending_once_and_records_safe_failure_details(self):
        from downloader import DownloadError
        self.pending = [{'source_key': 'instagram:' + key, 'url': 'https://example.invalid/' + key}
                        for key in ['missing', 'one', 'two']]
        self.state(daily_mode=True, next_fetch_after=186400, acquisition_after=200000,
                   retry={'instagram:missing': {'after': 200000, 'attempts': 1}})
        (self.support / 'instagram-scan.json').write_text('{}')
        def acquire(url, cookies, work):
            if url.endswith('/missing'):
                raise DownloadError(8, None, 0, [200, 404])
            return self.media(url, cookies, work)
        self.download.side_effect = acquire
        run(self.support, 1, finish=True)
        self.assertEqual(self.download.call_count, 3)
        self.assertEqual(self.state()['completed_this_run'], 2)
        self.assertEqual(self.state()['next_fetch_after'], 186400)
        self.assertIsNone(self.instagram.call_args.kwargs['page_budget'])
        self.yaay.assert_called_once()
        failure = self.state()['retry']['instagram:missing']
        self.assertEqual(failure['details'], {'exit': 8, 'expected': None, 'files': 0, 'http': [200, 404]})
        self.assertEqual(failure['reason'], 'source_download_incomplete')
        self.assertNotIn('url', failure)

    def test_finish_reuses_a_recent_complete_instagram_inventory(self):
        self.state(daily_mode=True, next_fetch_after=186400)
        run(self.support, 1, finish=True)
        self.instagram.assert_not_called()
        self.yaay.assert_called_once()  # Refresh ephemeral saved-media URLs.

    def test_finish_stops_on_rate_limiting(self):
        from downloader import DownloadError
        self.pending = [{'source_key': 'instagram:' + key, 'url': 'https://example.invalid/' + key}
                        for key in ['one', 'two']]
        self.download.side_effect = DownloadError(8, None, 0, [429])
        run(self.support, 45, finish=True)
        self.assertEqual(self.download.call_count, 1)
        self.assertEqual(self.state()['acquisition_after'], 103600)
        self.assertEqual(self.state()['retry']['instagram:one']['reason'], 'rate_limited')

    def test_unattempted_backlog_keeps_initial_batches(self):
        self.pending = [{'source_key': 'instagram:new', 'url': 'https://example.invalid/p'}]
        self.state(acquisition_after=200000)
        run(self.support, 12)
        self.assertFalse(self.state().get('daily_mode', False))

    def test_partial_inventory_does_not_switch_even_with_empty_queue(self):
        (self.support / 'instagram-scan.json').write_text('{}')
        self.instagram.side_effect = lambda *args, **kwargs: {'status': 'partial'}
        run(self.support, 12)
        self.assertFalse(self.state().get('daily_mode', False))
        self.assertEqual(self.instagram.call_args.kwargs['page_budget'], 8)

    def test_offline_daily_attempt_retries_after_one_hour(self):
        self.state(daily_mode=True, next_fetch_after=1)
        self.transport.request.side_effect = RuntimeError('offline fixture')
        with self.assertRaises(RuntimeError):
            run(self.support, 12)
        self.assertEqual(self.state()['next_fetch_after'], 103600)
        run(self.support, 12)
        self.transport.request.assert_called_once()
        self.browser.assert_not_called()

    def test_daily_backlog_continues_automatically_without_rescanning_instagram(self):
        self.state(daily_mode=True, next_fetch_after=1, instagram_scan=1)
        self.pending = [{'source_key': f'instagram:{i}', 'url': f'https://example.invalid/{i}'} for i in range(13)]
        self.transport.put.return_value = {'id': 'a' * 64}
        run(self.support, 12)
        self.assertEqual(self.download.call_count, 12)
        self.assertEqual(self.state()['pending_posts'], 1)
        self.assertTrue(self.state()['daily_mode'])
        self.assertEqual(self.state()['next_fetch_after'], 100060)
        run(self.support, 12)
        self.assertEqual(self.download.call_count, 12)
        self.clock.return_value = 100060
        run(self.support, 12)
        self.assertEqual(self.download.call_count, 13)
        self.assertEqual(self.instagram.call_count, 1)
        self.assertEqual(list((self.support / 'downloads').rglob('*.mp4')), [])

    def test_failed_inventory_is_not_success_even_when_queue_is_empty(self):
        self.state(daily_mode=True, next_fetch_after=1, last_success=90000)
        self.yaay.return_value = ({'status': 'needs_sign_in', 'gaps': ['authentication_not_confirmed']}, {})
        run(self.support, 12)
        self.assertEqual(self.state()['last_success'], 90000)
        self.assertIn('sign-in', self.state()['phase'])
        self.assertEqual(self.state()['next_fetch_after'], 103600)

    def test_reconnected_session_overrides_daily_due_time(self):
        self.state(daily_mode=True, next_fetch_after=186400)
        (self.support / 'session-renewed').touch()
        run(self.support, 12)
        self.yaay.assert_called_once()
        self.instagram.assert_called_once()
        self.assertFalse((self.support / 'session-renewed').exists())

    def test_initial_catchup_refreshes_ephemeral_yaay_media_each_batch(self):
        self.state(catching_up=True, daily_mode=False, next_fetch_after=1)
        run(self.support, 12)
        self.yaay.assert_called_once()

    def test_yaay_signin_failure_does_not_delay_instagram_backlog(self):
        from inventory import SignInRequired
        self.state(daily_mode=True, next_fetch_after=1, instagram_scan=1)
        self.yaay.side_effect = SignInRequired('yaay_needs_sign_in')
        self.pending = [{'source_key': f'instagram:{i}', 'url': f'https://example.invalid/{i}'} for i in range(13)]
        self.transport.put.return_value = {'id': 'a' * 64}
        run(self.support, 12)
        self.assertEqual(self.state()['next_fetch_after'], 100060)
        self.assertTrue(self.state()['catching_up'])
        self.clock.return_value = 100060
        run(self.support, 12)
        self.assertEqual(self.download.call_count, 13)
        self.assertEqual(self.instagram.call_count, 1)
        self.assertEqual(self.yaay.call_count, 1)
        self.assertIn('sign-in', self.state()['phase'])
        self.assertNotIn('last_success', self.state())

    def test_hourly_yaay_retry_does_not_repeat_a_recent_complete_instagram_scan(self):
        from inventory import SignInRequired
        self.state(daily_mode=True, next_fetch_after=1, instagram_scan=99000)
        self.yaay.side_effect = SignInRequired('yaay_needs_sign_in')
        run(self.support, 12)
        self.instagram.assert_not_called()
        self.assertEqual(self.state()['next_fetch_after'], 103600)

    def test_shared_fallback_drains_next_batch_without_claiming_full_success(self):
        from inventory import SignInRequired
        config = json.loads((self.support / 'config.json').read_text())
        config['yaay_share_url'] = 'https://yaaytravel.com/s/?sc=fixture'
        (self.support / 'config.json').write_text(json.dumps(config))
        self.state(daily_mode=True, next_fetch_after=186400, yaay_retry_after=103600)
        (self.support / 'yaay-share-updated').touch()
        self.yaay.side_effect = SignInRequired('yaay_needs_sign_in')
        self.pending = [{'source_key': f'instagram:{i}', 'url': f'https://example.invalid/{i}'} for i in range(2)]
        self.transport.put.return_value = {'id': 'a' * 64}
        partial = {'status': 'partial', 'gaps': ['private_and_unfiled_saves_not_verified']}
        with patch('worker.collect_shared', return_value=(partial, {})) as shared:
            run(self.support, 1)
            self.assertFalse((self.support / 'yaay-share-updated').exists())
            self.assertEqual(self.state()['next_fetch_after'], 100060)
            self.assertEqual(self.state()['yaay_retry_after'], 0)
            self.clock.return_value = 100060
            run(self.support, 1)
            self.assertEqual(shared.call_count, 2)
        self.assertEqual(self.download.call_count, 2)
        self.instagram.assert_not_called()
        self.assertNotIn('last_success', self.state())
        self.assertIn('private and unfiled', ' '.join(self.state()['issues']))

    def test_yaay_failure_does_not_delay_instagram_checkpoint_continuation(self):
        from inventory import SignInRequired
        self.state(daily_mode=True, next_fetch_after=1, instagram_scan=1)
        self.yaay.side_effect = SignInRequired('yaay_needs_sign_in')
        (self.support / 'instagram-scan.json').write_text('{}')
        self.instagram.side_effect = lambda *args, **kwargs: {'status': 'partial'}
        run(self.support, 12)
        self.assertEqual(self.state()['next_fetch_after'], 100060)
        self.assertNotIn('last_success', self.state())

    def test_legacy_failed_run_does_not_retain_a_false_success_timestamp(self):
        self.state(daily_mode=True, next_fetch_after=1, last_attempt=90000,
                   last_success=90100, issues=['Yaay: authentication_not_confirmed'])
        self.yaay.return_value = ({'status': 'needs_sign_in', 'gaps': ['authentication_not_confirmed']}, {})
        run(self.support, 12)
        self.assertNotIn('last_success', self.state())


class InstallerTests(unittest.TestCase):
    def test_upgrade_reuses_private_settings_and_preserves_checkpoint_without_network(self):
        import install
        import plistlib
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as folder, ExitStack() as stack:
            home = Path(folder).resolve()
            support = home / 'Library/Application Support/dothomelab-references'
            (support / 'venv/bin').mkdir(parents=True)
            (support / 'venv/bin/python').touch()
            (support / 'ingest-key').write_text('fixture only')
            (home / 'vault/.obsidian').mkdir(parents=True)
            config = {'vault': str(home / 'vault'), 'host': 'fixture.invalid',
                      'instagram_saved_url': 'https://www.instagram.com/fixture/saved/'}
            (support / 'config.json').write_text(json.dumps(config))
            (support / 'worker-state.json').write_text('{"pending_posts":626}')
            (support / 'instagram-scan.json').write_text('{"cursor":"fixture"}')
            stack.enter_context(patch('install.Path.home', return_value=home))
            stack.enter_context(patch('sys.argv', ['install.py', '--enable']))
            stack.enter_context(patch('install.subprocess.check_output', side_effect=['a' * 40, '']))
            commands = stack.enter_context(patch('install.subprocess.run', return_value=SimpleNamespace(returncode=0)))
            stack.enter_context(patch('builtins.print'))
            install.main()
            self.assertEqual(json.loads((support / 'config.json').read_text()), config)
            self.assertEqual((support / 'worker-state.json').read_text(), '{"pending_posts":626}')
            self.assertEqual((support / 'instagram-scan.json').read_text(), '{"cursor":"fixture"}')
            plist = plistlib.loads((home / 'Library/LaunchAgents/media.rafael.reference-collector.plist').read_bytes())
            self.assertIn(str(support / 'releases' / ('a' * 40) / 'worker.py'), plist['ProgramArguments'])
            self.assertTrue(any(c.args[0][:2] == ['launchctl', 'bootstrap'] for c in commands.call_args_list))
            self.assertFalse(any(c.args[0][0] == 'ssh' for c in commands.call_args_list))
