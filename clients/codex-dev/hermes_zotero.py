#!/usr/bin/env python3
"""Pull arXiv IDs from Hermes and file papers in Zotero on this Mac.

Run with ~/.local/share/uv/tools/zotero-mcp-server/bin/python -IB.
Default is read-only. --apply imports, --install schedules --apply, and
--verify checks collection membership and stored PDFs without importing.
"""
import argparse
import collections
import fcntl
import inspect
import json
import os
import plistlib
import re
import stat
import subprocess
import sys
import tempfile
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

QUEUE = '/srv/appdata/docker/codex-dev/workspace/hermes116/work/research/zotero'
ID = (r'(?:(?:07(?:0[4-9]|1[0-2])|(?:0[89]|1[0-4])(?:0[1-9]|1[0-2]))\.[0-9]{4}'
      r'|(?:1[5-9]|[2-9][0-9])(?:0[1-9]|1[0-2])\.[0-9]{5})')
BASE = Path.home() / 'Library/Application Support/Hermes Zotero'
LABEL = 'media.rafael.hermes-zotero'
CATALOG = 'arXiv via Hermes'
BATCH = 10


def scan(directory, pattern):
    """Runs on PVE via stdin. Never traverse links, shell out, or return file contents."""
    import os
    import stat
    import re
    import json
    from pathlib import Path

    root = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
    ids = []
    rejected = 0
    try:
        for part in Path(directory).parts[1:]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root)
            os.close(root)
            root = child
        with os.scandir(root) as entries:
            for index, entry in enumerate(entries):
                if index >= 4096:
                    raise ValueError('oversized queue')
                name = entry.name
                if not name.endswith('.json'):
                    continue
                try:
                    code = name[:-5]
                    if not re.fullmatch(pattern, code) or not entry.is_file(follow_symlinks=False):
                        raise ValueError
                    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=root)
                    with os.fdopen(fd, 'rb') as stream:
                        info = os.fstat(fd)
                        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 128:
                            raise ValueError
                        pairs = json.loads(stream.read(129).decode('utf-8'), object_pairs_hook=list)
                        if pairs != [('arxiv', code)]:
                            raise ValueError
                    ids.append(code)
                except (ValueError, OSError):
                    rejected += 1
        return sorted(ids), rejected
    finally:
        os.close(root)


def pull():
    script = inspect.getsource(scan) + f'\nimport json\nprint(json.dumps(scan({QUEUE!r}, {ID!r})))\n'
    result = subprocess.run(
        ['/usr/bin/ssh', '-T', '-a', '-x', '-oBatchMode=yes', '-oStrictHostKeyChecking=yes',
         '-oClearAllForwardings=yes', '-oConnectTimeout=8', 'root@192.168.0.250',
         '/usr/bin/python3 -IB -'], input=script, text=True, capture_output=True,
        check=True, timeout=30)
    ids, rejected = json.loads(result.stdout)
    if (not isinstance(ids, list) or len(ids) > 4096 or not isinstance(rejected, int)
            or any(not re.fullmatch(ID, code) for code in ids)):
        raise ValueError('invalid queue')
    return ids, rejected


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Citation(HTMLParser):
    def __init__(self):
        super().__init__()
        self.fields = collections.defaultdict(list)

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == 'meta' and (values.get('name') or '').startswith('citation_'):
            self.fields[values['name'][9:]].append(' '.join(values['content'].split()))


def metadata(code, raw):
    parser = Citation()
    parser.feed(raw.decode('utf-8'))
    fields = parser.fields
    if (fields['arxiv_id'] != [code] or not fields['title'] or not fields['title'][0]
            or not fields['author'] or len(fields['author']) > 500):
        raise ValueError('incomplete citation')
    authors = []
    for name in fields['author']:
        last, _, first = name.partition(', ')
        authors.append(dict(creatorType='author', lastName=last, firstName=first))
    doi = f'10.48550/arXiv.{code}'
    return dict(itemType='preprint', title=fields['title'][0], creators=authors,
                abstractNote=fields['abstract'][0], date=fields['date'][0].replace('/', '-'),
                archiveID=code, repository='arXiv', libraryCatalog=CATALOG,
                url=f'https://arxiv.org/abs/{code}', DOI=doi if doi.encode() in raw else '')


last_request = 0.0


def fetch(code, kind):
    global last_request
    if not re.fullmatch(ID, code) or kind not in ('abs', 'pdf'):
        raise ValueError('invalid request')
    limit = 80 * 1024**2 if kind == 'pdf' else 1024**2
    request = Request(f'https://arxiv.org/{kind}/{code}', headers={'User-Agent': 'Hermes-Zotero/1.0'})
    time.sleep(max(0, last_request + 3.1 - time.monotonic()))
    last_request = time.monotonic()
    with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=40) as response:
        raw = response.read(limit + 1)
        if len(raw) > limit or response.status != 200:
            raise ValueError('invalid response')
        if kind == 'pdf' and (response.headers.get_content_type() != 'application/pdf'
                             or not raw.startswith(b'%PDF-') or b'%%EOF' not in raw[-4096:]):
            raise ValueError('invalid PDF')
        return raw


def collection(z, create=False):
    found = [c['key'] for c in z.everything(z.collections_top())
             if c['data']['name'].casefold() == 'hermes' and not c['data'].get('parentCollection')]
    if len(found) > 1:
        raise ValueError('ambiguous collection')
    if found:
        return found[0]
    if create:
        key = z.create_collections([{'name': 'Hermes'}])['success']['0']
        if key != collection(z):
            raise ValueError('collection readback')
        return key


def match(items, code, title=''):
    exact, similar = [], []
    def normalize(s):
        return re.sub(r'[\W_]+', '', s.casefold())

    for item in items:
        data = item['data']
        if data['itemType'] in ('note', 'attachment', 'annotation'):
            continue
        identifiers = '\n'.join(data.get(k) or '' for k in ('url', 'DOI', 'extra', 'archiveID'))
        if re.search(r'(?:arxiv[:. ]\s*|arxiv\.org/(?:abs|pdf)/|^)' + re.escape(code)
                     + r'(?:v[0-9]+)?(?:\.pdf)?(?=$|[\s?#])', identifiers, re.I | re.M):
            exact.append(item)
        elif len(normalize(title)) >= 15 and normalize(data.get('title', '')) == normalize(title):
            similar.append(item)
    candidates = exact or similar
    if len(candidates) > 1:
        raise ValueError('ambiguous item')
    return candidates[0] if candidates else None


def pdfs(z, key):
    return [child for child in z.everything(z.children(key))
            if child['data'].get('contentType') == 'application/pdf'
            and child['data'].get('linkMode') in ('imported_file', 'imported_url')]


def available(child):
    # Local read-only endpoint for stored attachments. Never follow a returned URL.
    key = child['key']
    if not re.fullmatch('[A-Z0-9]{8}', key):
        return False
    url = f'http://127.0.0.1:23119/api/users/0/items/{key}/file/view/url'
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(url, timeout=5) as response:
            location = urlsplit(response.read(4096).decode())
        return (location.scheme == 'file' and not location.netloc
                and Path(unquote(location.path)).is_file())
    except OSError:
        return False


def import_one(z, root, items, code, apply):
    existing = match(items, code)
    if not existing:
        record = metadata(code, fetch(code, 'abs'))
        existing = match(items, code, record['title'])
    if not apply:
        return 'reuse' if existing else 'new'
    if existing:
        key = existing['key']
        if root not in existing['data']['collections']:
            z.addto_collection(root, existing)
    else:
        key = z.create_items([{**record, 'collections': [root]}])['success']['0']
    item = z.item(key)
    if root not in item['data']['collections']:
        raise ValueError('membership readback')
    if not existing:
        items.append(item)
    children = pdfs(z, key)
    if item['data'].get('libraryCatalog') != CATALOG or item['data'].get('archiveID') != code:
        return 'reused-pdf' if children else 'reused-metadata-only'
    if any(c['data'].get('md5') or available(c) for c in children):
        return 'stored'
    # Resume an interrupted upload into our own empty attachment only.
    filename = f'{code}.pdf'
    payload = dict(itemType='attachment', linkMode='imported_file', title='Full Text PDF',
                   contentType='application/pdf', filename=filename)
    if children:
        if len(children) != 1 or children[0]['data'].get('filename') != filename:
            raise ValueError('unrecognized attachment')
        payload['key'] = children[0]['key']
    raw = fetch(code, 'pdf')
    with tempfile.TemporaryDirectory() as directory:
        (Path(directory) / filename).write_bytes(raw)
        result = z.upload_attachments([payload], parentid=key, basedir=directory)
        if result['failure'] or not (result['success'] or result['unchanged']):
            raise RuntimeError('upload')
    if not any(available(c) for c in pdfs(z, key)):
        raise RuntimeError('PDF readback')
    return 'stored'


def client():
    os.environ['ZOTERO_LOCAL'] = 'true'
    from zotero_mcp.client import get_local_write_client
    z = get_local_write_client()
    if not z or not z.local or str(z.library_id) != '0' or z.library_type != 'users':
        raise RuntimeError('local user library unavailable')
    return z


def atomic(path, content):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        out.write(content)
    os.replace(out.name, path)


def run(apply, verify):
    z = client()
    root = collection(z)
    ids, rejected = pull()
    path = BASE / 'receipts.json'
    receipts = json.loads(path.read_bytes()) if path.exists() else {}
    pending = [code for code in ids if receipts.get(code, {}).get('status') not in
               {'stored', 'reused-pdf', 'reused-metadata-only'}]
    print(f'queue={len(ids)} rejected={rejected} pending={len(pending)} collection={bool(root)}')
    if verify:
        rows = z.everything(z.collection_items_top(root)) if root else []
        members = set()
        for code in ids:
            row = match(rows, code)
            if not row and code not in pending:
                row = match(rows, code, metadata(code, fetch(code, 'abs'))['title'])
            if row:
                members.add(row['key'])
        records = [pdfs(z, key) for key in members]
        attached = sum(bool(group) for group in records)
        local = sum(any(available(child) for child in group) for group in records)
        print(f'Hermes items={len(rows)} matched={len(members)} PDF records={attached} on disk={local}')
        print(dict(collections.Counter(v['status'] for v in receipts.values())))
        return int(not root or bool(rejected or pending) or attached < len(ids))
    if not pending:
        return int(bool(rejected))
    if apply and not root:
        root = collection(z, create=True)
    items = z.everything(z.top())
    # Retry failures after fresh entries, so one bad paper cannot block the queue.
    pending.sort(key=lambda code: receipts.get(code, {}).get('time', 0))
    failed = 0
    for code in pending[:BATCH]:
        try:
            status = import_one(z, root, items, code, apply)
        except Exception as exc:
            status = 'retry-' + type(exc).__name__
            failed += 1
        print(code, status, flush=True)
        if apply:
            receipts[code] = {'status': status, 'time': int(time.time())}
            atomic(path, json.dumps(receipts, indent=2, sort_keys=True).encode())
    return int(bool(failed or rejected))


def install():
    python = Path.home() / '.local/share/uv/tools/zotero-mcp-server/bin/python'
    if not python.is_file() or sys.platform != 'darwin':
        raise RuntimeError('requires Zotero MCP on macOS')
    script = BASE / 'hermes_zotero.py'
    agent = Path.home() / 'Library/LaunchAgents' / (LABEL + '.plist')
    config = {'Label': LABEL, 'ProgramArguments': [str(python), '-IB', str(script), '--apply'],
              'StartInterval': 1800, 'RunAtLoad': True, 'ProcessType': 'Background'}
    if agent.is_symlink() or (agent.exists() and plistlib.loads(agent.read_bytes()) != config):
        raise ValueError('existing LaunchAgent differs')
    agent.parent.mkdir(exist_ok=True)
    atomic(script, Path(__file__).read_bytes())
    atomic(agent, plistlib.dumps(config))
    domain = f'gui/{os.getuid()}'
    active = subprocess.run(['/bin/launchctl', 'print', f'{domain}/{LABEL}'], capture_output=True)
    if active.returncode:
        subprocess.run(['/bin/launchctl', 'bootstrap', domain, str(agent)], check=True)
    subprocess.run(['/bin/launchctl', 'print', f'{domain}/{LABEL}'], capture_output=True, check=True)
    print('Hermes Zotero LaunchAgent loaded. Rechecks every 30 minutes while logged in.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    for flag in ('apply', 'install', 'verify', 'dry-run'):
        modes.add_argument('--' + flag, action='store_true')
    args = parser.parse_args()
    if not args.apply and not args.install:
        return run(False, args.verify)
    os.umask(0o077)
    BASE.mkdir(mode=0o700, exist_ok=True)
    if BASE.is_symlink() or BASE.stat().st_uid != os.getuid() or stat.S_IMODE(BASE.stat().st_mode) != 0o700:
        raise PermissionError('unsafe local directory')
    with (BASE / 'lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print('Another Hermes Zotero task is active.')
            return 1
        if args.install:
            install()
            return 0
        return run(True, False)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as error:
        # Never log HTTP exceptions, response bodies, SSH errors or user-library data.
        print('Hermes Zotero unavailable:', type(error).__name__, file=sys.stderr)
        sys.exit(1)
