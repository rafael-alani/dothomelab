"""Yaay's authenticated sync API, retained after the web UI became app-only.

Cookies stay in the existing Chrome context. Transport URLs stay in memory.
The public schema was checked against the live endpoint on 2026-11-29.
"""
import hashlib
import json
import shlex
import subprocess
import re
from urllib.parse import parse_qs, urlsplit
from inventory import SignInRequired, yaay_document

ENDPOINT = 'https://yaaytravel.com/graphql'
KEYCHAIN_SERVICE = 'media.rafael.reference-collector.yaay'


def session_token():
    result = subprocess.run(['/usr/bin/security', 'find-generic-password', '-s', KEYCHAIN_SERVICE,
                             '-a', 'collector', '-w'], capture_output=True, text=True)
    if result.returncode == 44:
        return None
    if result.returncode:
        raise RuntimeError('yaay_keychain_unavailable')
    return result.stdout.strip()


def save_session(token):
    # Interactive stdin keeps the credential out of process arguments. Never
    # print security's output: it may echo the submitted command.
    if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9._~+/=\-]{1,8192}', token):
        raise ValueError('invalid_yaay_token')
    command = 'add-generic-password -U -s ' + shlex.quote(KEYCHAIN_SERVICE) + ' -a collector -w ' + shlex.quote(token) + '\n'
    result = subprocess.run(['/usr/bin/security', '-i'], input=command, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError('yaay_keychain_unavailable')
    if session_token() != token:
        raise RuntimeError('yaay_keychain_write_failed')


def forget_session():
    result = subprocess.run(['/usr/bin/security', 'delete-generic-password', '-s', KEYCHAIN_SERVICE,
                             '-a', 'collector'], capture_output=True)
    if result.returncode not in (0, 44):
        raise RuntimeError('yaay_keychain_unavailable')
BOARD = '''id deleted itemCount
item { id title weight createdAt deletedAt }
groups { id title weight isDefault deletedAt
  items { id savedId weight note url attachmentUrl deletedAt } }'''
SAVED = '''id deleted
item { id savedType title description state createdAt externalUrl videoUrl thumbnailUrl }
additionalContent { id index contentType videoUrl thumbnailUrl deletedAt }
externalInfo { authorName authorNickname originalTitle originalDescription }
matches { id matchId title description country city address latitude longitude
  segmentTimestamp sourceType sourcePlatform sourceUrl googleMapsLink }'''


def request(context, query, variables=None, token=None):
    token = session_token() if token is None else token
    headers = {'Authorization': 'Bearer ' + token} if token else {}
    response = context.request.post(ENDPOINT, data={'query': query, 'variables': variables or {}}, headers=headers, timeout=60000)
    try:
        if response.status in (401, 403):
            raise SignInRequired('yaay_needs_sign_in')
        if not response.ok:
            raise RuntimeError('yaay_rate_limited' if response.status == 429 else 'yaay_http_error')
        result = response.json()
        if result.get('errors') or not isinstance(result.get('data'), dict):
            raise RuntimeError('yaay_api_error')
        return result['data']
    finally:
        response.dispose()


def authenticated(context, token=None):
    return request(context, '{ me { me { authenticated } } }', token=token)['me']['me']['authenticated'] is True


def pages(context, feed, operation, fields):
    after, seen, nodes, proof = None, set(), {}, []
    query = f'''query ArchiveInventory($after:String) {{ {feed} {{ {operation}(first:100, after:$after, filter:{{include:active}}) {{
        pageInfo {{ hasNextPage endCursor }} edges {{ node {{ {fields} }} }}
    }} }} }}'''
    for _ in range(1000):
        page = request(context, query, {'after': after})[feed][operation]
        info = page['pageInfo']
        if not isinstance(info['hasNextPage'], bool):
            raise ValueError('yaay_pagination_schema')
        rows = [edge['node'] for edge in page['edges']]
        if any(row['id'] in nodes for row in rows) or len({r['id'] for r in rows}) != len(rows):
            raise ValueError('yaay_duplicate_page_items')
        nodes.update((row['id'], row) for row in rows)
        digest = lambda value: hashlib.sha256(str(value).encode()).hexdigest() if value is not None else None
        proof.append({'after': digest(after), 'next': digest(info.get('endCursor')), 'more': info['hasNextPage'],
                      'count': len(rows), 'ids': hashlib.sha256(json.dumps([r['id'] for r in rows]).encode()).hexdigest()})
        if not info['hasNextPage']:
            return nodes, proof
        cursor = info.get('endCursor')
        if not cursor or cursor in seen or not rows:
            raise ValueError('yaay_pagination_loop')
        seen.add(cursor)
        after = cursor
    raise ValueError('yaay_pagination_limit')


def collect(context):
    if not authenticated(context):
        raise SignInRequired('yaay_needs_sign_in')
    boards, board_pages = pages(context, 'board', 'updates', BOARD)
    saved, saved_pages = pages(context, 'saved', 'updates', SAVED)
    # Independent list enumeration catches missing sync-feed identities. No
    # fabricated UI parity: Yaay removed its authenticated browser interface.
    board_ids, board_list = pages(context, 'board', 'list', 'id')
    saved_ids, saved_list = pages(context, 'saved', 'list', 'id')
    document, media = yaay_document(boards, saved)
    if set(boards) != set(board_ids) or set(saved) != set(saved_ids):
        document['gaps'].append('yaay_list_sync_mismatch')
    document['completion'] = {'authenticated': True, 'pagination_complete': True, 'roots_complete': True,
        'visited_collections': len(document['collections']), 'method': 'authenticated-api-sync-and-list-parity',
        'pages': {'board': len(board_pages), 'saved': len(saved_pages)},
        'pagination': {'board': board_pages, 'saved': saved_pages, 'board_list': board_list, 'saved_list': saved_list},
        'source_counts': {'boards': len(boards), 'saved': len(saved)}}
    if not document['gaps']:
        document['status'] = 'complete'
    return document, media


def collect_shared(context, share_url):
    """Read the user's shared board/profile without certifying their private library."""
    link = urlsplit(share_url)
    codes = parse_qs(link.query).get('sc', [])
    if (link.scheme != 'https' or link.netloc != 'yaaytravel.com' or link.path != '/s/'
            or len(codes) != 1 or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', codes[0])):
        raise ValueError('invalid_yaay_share_link')
    expanded = request(context, '''query($code:String!){share{
        expandShortLink(shortCode:$code){expandedUrl}}}''', {'code': codes[0]}, token='')
    target = urlsplit(expanded['share']['expandShortLink']['expandedUrl'])
    parameters = parse_qs(target.query)
    if (target.scheme != 'https' or target.netloc != 'yaaytravel.com' or target.path != '/boards/public/'
            or len(parameters.get('boardId', [])) != 1 or len(parameters.get('profileId', [])) != 1):
        raise ValueError('yaay_share_is_not_a_board')
    fields = BOARD.replace('items { id savedId weight note url attachmentUrl deletedAt }',
                           'items { id savedId weight note url attachmentUrl deletedAt savedData { ' + SAVED + ' } }')
    query = '''query($board:BoardId!,$profile:PublicUserId!){
        board{public{board(boardId:$board,viaProfileId:$profile){%s}}}
        user{public(by:{id:$profile}){boards{%s}}}}''' % (fields, fields)
    result = request(context, query, {'board': parameters['boardId'][0],
                                     'profile': parameters['profileId'][0]}, token='')
    boards = {b['id']: b for b in result['user']['public']['boards']}
    shared = result['board']['public']['board']
    boards[shared['id']] = shared
    saved = {i['savedData']['id']: i['savedData'] for b in boards.values()
             for g in b['groups'] if not g.get('deletedAt')
             for i in g['items'] if not i.get('deletedAt')}
    document, media = yaay_document(boards, saved)
    # Public visibility cannot determine global ordering, unfiled saves or removals.
    document['collections'] = [c for c in document['collections'] if c['id'] not in {'all', 'unfiled'}]
    document['memberships'] = [m for m in document['memberships'] if m['collection_id'] not in {'all', 'unfiled'}]
    document['gaps'].append('private_and_unfiled_saves_not_verified')
    document['completion'] = {'authenticated': False, 'roots_complete': False,
        'method': 'shared-profile', 'source_counts': {'boards': len(boards), 'saved': len(saved)},
        'visited_collections': len(document['collections'])}
    return document, media
