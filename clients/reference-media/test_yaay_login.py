import unittest
from unittest.mock import Mock, patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from yaay_login import Login
from yaay_api import save_session


class LoginTests(unittest.TestCase):
    def test_only_a_validated_session_replaces_keychain_and_never_enters_html(self):
        with patch('yaay_login.authenticated', return_value=False) as auth, patch('yaay_login.save_session') as save:
            server = Login(Mock())
            try:
                server.email = 'fixture@example.invalid'
                result = {'authentication': {'email': {'magicCode': {'__typename': 'MagicCodeValid', 'token': 'fixture-token-not-real'}}}}
                with patch('yaay_login.request', return_value=result):
                    server.process_form({'action': ['verify'], 'code': ['123456']})
                    save.assert_not_called()
                    auth.return_value = True
                    server.process_form({'action': ['verify'], 'code': ['123456']})
                    save.assert_called_once_with('fixture-token-not-real')
                body = urlopen(server.origin, timeout=5).read().decode()
                self.assertIn('Yaay is connected', body)
                self.assertNotIn('fixture-token', body)
                self.assertNotIn('fixture@example', body)
                self.assertNotIn('123456', body)
            finally:
                server.shutdown()
                server.server_close()

    def test_foreign_origin_cannot_trigger_a_sign_in_or_remove_a_session(self):
        with patch('yaay_login.authenticated', return_value=False), patch('yaay_login.request') as api:
            server = Login(Mock())
            try:
                request = Request(server.origin, data=b'action=forget', headers={'Origin': 'https://attacker.invalid'})
                with self.assertRaises(HTTPError) as error:
                    urlopen(request, timeout=5)
                self.assertEqual(error.exception.code, 403)
                error.exception.close()
                self.assertTrue(server.jobs.empty())
                api.assert_not_called()
            finally:
                server.shutdown()
                server.server_close()

    def test_keychain_secret_is_sent_on_stdin_not_process_arguments(self):
        with patch('yaay_api.subprocess.run', return_value=Mock(returncode=0)) as run, patch('yaay_api.session_token', return_value='fixture-token'):
            save_session('fixture-token')
        self.assertNotIn('fixture-token', str(run.call_args.args))
        self.assertIn('fixture-token', run.call_args.kwargs['input'])

    def test_keychain_rejects_multiline_or_command_like_tokens(self):
        with patch('yaay_api.subprocess.run') as run:
            with self.assertRaisesRegex(ValueError, 'invalid_yaay_token'):
                save_session('fixture\ndelete-generic-password')
            run.assert_not_called()
