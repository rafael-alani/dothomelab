import unittest
from unittest.mock import Mock, patch
from inventory import SignInRequired
from yaay_api import collect, collect_shared, pages, request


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

    def test_shared_profile_keeps_native_identity_and_is_always_partial(self):
        saved = {'id': 'saved-one', 'item': {'id': 'saved-one', 'savedType': 'external_video',
            'externalUrl': 'https://www.instagram.com/reel/ABC/', 'videoUrl': 'https://cdn.invalid/file?secret=fixture',
            'createdAt': '2026-11-29', 'state': 'ready'}, 'additionalContent': []}
        board = {'id': 'board-one', 'item': {'id': 'board-one', 'title': 'Cooking', 'weight': 1},
            'itemCount': 1, 'groups': [{'id': 'group-one', 'title': 'Recipes', 'weight': 0,
                'items': [{'id': 'membership-one', 'savedId': 'saved-one', 'weight': 2, 'savedData': saved}]}]}
        with patch('yaay_api.request', side_effect=[
            {'share': {'expandShortLink': {'expandedUrl': 'https://yaaytravel.com/boards/public/?boardId=board-one&profileId=profile-one'}}},
            {'board': {'public': {'board': board}}, 'user': {'public': {'boards': [board]}}}]) as api:
            document, media = collect_shared(Mock(), 'https://yaaytravel.com/s/?sc=fixture')
        self.assertEqual(document['status'], 'partial')
        self.assertFalse(document['completion']['roots_complete'])
        self.assertFalse(document['completion']['authenticated'])
        self.assertEqual(document['items'][0]['source_key'], 'instagram:ABC')
        self.assertEqual(document['memberships'][0]['source_membership_id'], 'membership-one')
        self.assertEqual([c['id'] for c in document['collections']], ['b:board-one', 'g:group-one'])
        self.assertNotIn('secret=fixture', str(document))
        self.assertEqual(media['yaay:saved-one'][0]['url'], saved['item']['videoUrl'])
        self.assertTrue(all(c.kwargs['token'] == '' for c in api.call_args_list))

    def test_shared_link_never_follows_an_arbitrary_redirect(self):
        with patch('yaay_api.request') as api:
            for url in ['http://yaaytravel.com/s/?sc=x', 'https://attacker.invalid/s/?sc=x',
                        'https://yaaytravel.com/s/?sc=x&sc=y']:
                with self.assertRaisesRegex(ValueError, 'invalid_yaay_share_link'):
                    collect_shared(Mock(), url)
            api.assert_not_called()
            api.return_value = {'share': {'expandShortLink': {'expandedUrl': 'https://attacker.invalid/boards/public/?boardId=b&profileId=p'}}}
            with self.assertRaisesRegex(ValueError, 'yaay_share_is_not_a_board'):
                collect_shared(Mock(), 'https://yaaytravel.com/s/?sc=fixture')
            api.assert_called_once()
