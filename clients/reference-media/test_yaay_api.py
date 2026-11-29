import unittest
from unittest.mock import Mock, patch
from inventory import SignInRequired
from yaay_api import collect, pages, request


class YaayAPITests(unittest.TestCase):
    def test_pagination_requires_terminal_page_and_rejects_repeated_cursor(self):
        def page(ids, more, cursor):
            return {'saved': {'updates': {'edges': [{'node': {'id': i}} for i in ids],
                                         'pageInfo': {'hasNextPage': more, 'endCursor': cursor}}}}
        with patch('yaay_api.request', side_effect=[page(['one'], True, 'next'), page(['two'], False, None)]):
            rows, proof = pages(Mock(), 'saved', 'updates', 'id')
        self.assertEqual(list(rows), ['one', 'two'])
        self.assertEqual(proof[1]['after'], proof[0]['next'])
        self.assertFalse(proof[-1]['more'])
        self.assertNotIn('next', str(proof[0]['next']))
        with patch('yaay_api.request', side_effect=[page(['one'], True, 'next'), page(['two'], True, 'next')]):
            with self.assertRaisesRegex(ValueError, 'pagination_loop'):
                pages(Mock(), 'saved', 'updates', 'id')

    def test_failed_auth_never_returns_an_empty_complete_inventory(self):
        with patch('yaay_api.authenticated', return_value=False), patch('yaay_api.pages') as paginate:
            with self.assertRaises(SignInRequired):
                collect(Mock())
            paginate.assert_not_called()

    def test_list_sync_disagreement_stays_partial(self):
        with patch('yaay_api.authenticated', return_value=True), patch('yaay_api.pages', side_effect=[
            ({}, []), ({}, []), ({}, []), ({'missing': {'id': 'missing'}}, [])]):
            document, media = collect(Mock())
        self.assertEqual(document['status'], 'partial')
        self.assertIn('yaay_list_sync_mismatch', document['gaps'])

    def test_rate_error_is_safe_and_disposes_response(self):
        context = Mock()
        response = context.request.post.return_value = Mock(status=429, ok=False)
        with self.assertRaisesRegex(RuntimeError, '^yaay_rate_limited$'):
            request(context, '{ fixture }', token='')
        response.dispose.assert_called_once()
