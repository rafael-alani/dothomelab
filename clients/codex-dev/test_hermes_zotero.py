"""Offline regression checks for the Hermes → local Zotero pull importer."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import hermes_zotero as h

CODE = '2501.09747'
TITLE = 'A specific example for testing'
HTML = f'''<meta name="citation_arxiv_id" content="{CODE}">
<meta name="citation_title" content="{TITLE}">
<meta name="citation_author" content="Last, First">
<meta name="citation_abstract" content="Test &amp; verify">
<meta name="citation_date" content="2025/01/10">'''.encode()


def paper(**fields):
    data = dict(itemType='preprint', title=TITLE, collections=['OTHER'])
    return {'key': 'TEST', 'data': {**data, **fields}}


class TestImporter(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name).resolve()
        self.z = Mock()
        self.z.everything.side_effect = lambda entries: entries

    def test_strict_queue(self):
        directory = self.directory
        (directory / f'{CODE}.json').write_text(json.dumps({'arxiv': CODE}))
        (directory / '2301.11111.json').write_text('{"arxiv":"2301.11111","url":"bad"}')
        (directory / '2301.22222.json').write_text('{"arxiv":"2301.22222","arxiv":"2301.22222"}')
        (directory / '2301.33333.json').write_text('{"arxiv":"2301.44444"}')
        (directory / '2301.44444.json').write_text(' ' * 129 + '{"arxiv":"2301.44444"}')
        (directory / '2301.55555.json').symlink_to(directory / 'missing')
        (directory / 'readme.md').write_text('ignored')
        (directory / '2301.66666v2.json').write_text('{"arxiv":"2301.66666v2"}')
        self.assertEqual(h.scan(str(directory), h.ID), ([CODE], 6))
        (directory / 'queue').symlink_to(directory)
        with self.assertRaises(OSError):
            h.scan(str(directory / 'queue'), h.ID)

    def test_no_arbitrary_url(self):
        for code in ('2500.12345', '2501.12345/../../x', CODE + '?x', 'https://other', '0703.1000'):
            with self.assertRaises(ValueError):
                h.fetch(code, 'abs')
        self.assertIsNone(h.NoRedirect().redirect_request('https://other'))

    def test_metadata(self):
        result = h.metadata(CODE, HTML)
        self.assertEqual(result['creators'][0]['lastName'], 'Last')
        self.assertEqual(result['date'], '2025-01-10')
        self.assertEqual(result['abstractNote'], 'Test & verify')
        with self.assertRaises(ValueError):
            h.metadata('2401.11111', HTML)

    def test_match(self):
        for fields in ({'url': f'https://arxiv.org/pdf/{CODE}v3.pdf'},
                       {'DOI': '10.48550/arXiv.' + CODE}, {'archiveID': CODE},
                       {'extra': f'arXiv: {CODE} [cs.AI]'}):
            item = paper(**fields)
            self.assertIs(h.match([item], CODE), item)
        self.assertIsNone(h.match([paper(archiveID=CODE+'1')], CODE))
        self.assertEqual(h.match([paper()], CODE, TITLE.upper()), paper())
        with self.assertRaises(ValueError):
            h.match([paper(), paper()], CODE, TITLE)

    def test_no_duplicates_or_edits_to_existing_item(self):
        item = paper(archiveID=CODE)
        self.z.item.return_value = paper(archiveID=CODE, collections=['OTHER', 'ROOT'])
        self.z.children.return_value = []
        self.assertEqual(h.import_one(self.z, 'ROOT', [item], CODE, True), 'reused-metadata-only')
        self.z.addto_collection.assert_called_once_with('ROOT', item)
        self.z.create_items.assert_not_called()
        self.z.upload_attachments.assert_not_called()

    @patch.object(h, 'fetch', return_value=HTML)
    def test_dry_run_never_writes(self, fetch):
        self.assertEqual(h.import_one(self.z, None, [], CODE, False), 'new')
        self.assertEqual(self.z.mock_calls, [])

    @patch.object(h, 'available', side_effect=[False, True])
    @patch.object(h, 'fetch', return_value=b'%PDF-fixture')
    def test_resume_interrupted_pdf(self, fetch, available):
        item = paper(archiveID=CODE, libraryCatalog=h.CATALOG, collections=['ROOT'])
        self.z.item.return_value = item
        self.z.children.return_value = [{'key': 'EMPTY', 'data': {
            'linkMode': 'imported_file', 'filename': f'{CODE}.pdf', 'contentType': 'application/pdf'}}]
        self.z.upload_attachments.return_value = {'success': [1], 'failure': []}
        self.assertEqual(h.import_one(self.z, 'ROOT', [item], CODE, True), 'stored')
        self.assertEqual(self.z.upload_attachments.call_args.args[0][0]['key'], 'EMPTY')
        self.z.create_items.assert_not_called()
        self.z.addto_collection.assert_not_called()

    @patch.object(h, 'pull', return_value=([CODE], 0))
    def test_receipt_skips_reimport(self, pull):
        self.z.collections_top.return_value = [{'key': 'ROOT', 'data': {'name': 'Hermes'}}]
        self.z.top.return_value = [paper(archiveID=CODE, collections=['ROOT'])]
        self.z.item.return_value = self.z.top.return_value[0]
        self.z.children.return_value = []
        with patch.object(h, 'BASE', self.directory), patch.object(h, 'client', return_value=self.z):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(h.run(True, False), 0)
                self.assertEqual(h.run(True, False), 0)
            self.z.top.assert_called_once()
            self.assertNotIn('ROOT', (self.directory / 'receipts.json').read_text())


    @patch.object(h, 'available', return_value=True)
    @patch.object(h, 'fetch', side_effect=[HTML, b'%PDF-example'])
    def test_create_and_attach(self, fetch, available):
        self.z.create_items.return_value = {'success': {'0': 'TEST'}}
        self.z.item.return_value = paper(archiveID=CODE, libraryCatalog=h.CATALOG,
                                        collections=['ROOT'])
        self.z.children.side_effect = [[], [{'key': 'NEW', 'data': {
            'linkMode': 'imported_file', 'contentType': 'application/pdf'}}]]
        self.z.upload_attachments.return_value = {'success': [1], 'failure': []}
        self.assertEqual(h.import_one(self.z, 'ROOT', [], CODE, True), 'stored')
        self.assertEqual(self.z.create_items.call_args.args[0][0]['collections'], ['ROOT'])
        self.assertEqual(self.z.upload_attachments.call_args.kwargs['parentid'], 'TEST')
        self.assertFalse(Path(self.z.upload_attachments.call_args.kwargs['basedir']).exists())

    @patch.object(h, 'pull', return_value=([CODE], 0))
    @patch.object(h, 'fetch', return_value=HTML)
    def test_verify_excludes_other_papers(self, fetch, pull):
        self.z.collections_top.return_value = [{'key': 'ROOT', 'data': {'name': 'Hermes'}}]
        self.z.collection_items_top.return_value = [paper(title='Unrelated paper')]
        (self.directory / 'receipts.json').write_text(json.dumps({CODE: {'status': 'stored'}}))
        with patch.object(h, 'BASE', self.directory), patch.object(h, 'client', return_value=self.z):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(h.run(False, True), 1)
        self.z.children.assert_not_called()

    @patch.object(h.sys, 'platform', 'darwin')
    @patch.object(h.subprocess, 'run')
    def test_launch_agent(self, run):
        base = self.directory / 'Library/Application Support/Hermes Zotero'
        base.mkdir(parents=True)
        python = self.directory / '.local/share/uv/tools/zotero-mcp-server/bin/python'
        python.parent.mkdir(parents=True)
        python.touch()
        run.return_value.returncode = 1
        with patch.object(h, 'BASE', base), patch.object(Path, 'home', return_value=self.directory):
            with redirect_stdout(io.StringIO()):
                h.install()
            agent = self.directory / 'Library/LaunchAgents' / (h.LABEL + '.plist')
            config = h.plistlib.loads(agent.read_bytes())
            self.assertEqual(config['ProgramArguments'],
                             [str(python), '-IB', str(base / 'hermes_zotero.py'), '--apply'])
            self.assertEqual(config['StartInterval'], 1800)
            self.assertIn('bootstrap', run.call_args_list[1].args[0])
            self.assertNotIn('EnvironmentVariables', config)
            agent.write_bytes(h.plistlib.dumps({'Label': 'other'}))
            with self.assertRaises(ValueError):
                h.install()


if __name__ == '__main__':
    unittest.main()
