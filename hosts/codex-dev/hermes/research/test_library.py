import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import plugin


class LibraryTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "research"
        self.root.mkdir()
        for folder in plugin.FOLDERS:
            (self.root / folder).mkdir()
        root = patch.object(plugin, "ROOT", self.root)
        root.start()
        self.addCleanup(root.stop)
        ctx = Mock()
        plugin.register(ctx)
        spec, reader = (call.kwargs for call in ctx.register_tool.call_args_list)
        self.reader = reader["handler"]
        self.assertEqual((spec["name"], spec["toolset"]), ("research_library", "research_library"))
        self.handler = spec["handler"]

    def call(self, action, **args):
        return json.loads(self.handler(dict(action=action, **args), session_id="test"))

    def test_notes(self):
        for path in ("agenda.md", "topics/new-topic.md", "daily/2026-12-26.md", "papers/index.md"):
            self.assertEqual(self.call("create", path=path, content="α")["status"], "created")
            self.assertIn("error", self.call("create", path=path, content="lost"))
            self.assertEqual(self.call("append", path=path, content="\nβ")["status"], "appended")
            self.assertEqual(self.call("read", path=path)["content"], "α\nβ")
        self.assertIn("agenda.md", self.call("list")["entries"])
        self.assertEqual(self.call("list", path="topics")["entries"], ["new-topic.md"])
        self.assertIn("error", self.call("append", path="feedback.md", content="missing"))

    def test_invalid_requests(self):
        for path in ("../memo.md", "topics/../feedback.md", "papers//test.md", "/agenda.md",
                     "foo/test.md", "zotero/test.md", "topics/.secret.md", "topics/abc.py",
                     "topics/a/b.md", "topics/a.md\0", "", None):
            self.assertIn("error", self.call("create", path=path, content="test"))
        self.assertIn("error", self.call("list", path=".."))
        self.assertIn("error", self.call("delete", path="agenda.md"))
        self.assertIn("error", self.call("create", path="agenda.md", content="β" * plugin.LIMIT))
        (self.root / "agenda.md").write_bytes(b"x" * plugin.LIMIT)
        self.assertIn("error", self.call("append", path="agenda.md", content="x"))

    def test_queue(self):
        for value in ("2501.09747v1", "25/../01.09747", "2513.1234", "2501.09747\n", "https://arxiv.org/abs/2501.09747"):
            self.assertIn("error", self.call("queue", arxiv=value))
        self.assertEqual(self.call("queue", arxiv="2501.09747")["status"], "queued")
        self.assertEqual(self.call("queue", arxiv="2501.09747")["status"], "duplicate")
        self.assertEqual(json.loads((self.root / "zotero/2501.09747.json").read_text()), {"arxiv": "2501.09747"})

    def test_arxiv(self):
        with patch("plugin.arxiv.subprocess.check_output", return_value='{"source":"arXiv"}') as fetch:
            for args in ({"arxiv": "2405.01234/../../etc"}, {"arxiv": "2501.09747", "page": -1},
                         {"arxiv": "file:///etc/hosts"}, {"arxiv": "2501.09747", "page": 501}):
                self.assertIn("error", json.loads(self.reader(args)))
            fetch.assert_not_called()
            self.assertIn("source", json.loads(self.reader({"arxiv": "2501.09747", "page": 2})))
            self.assertEqual(fetch.call_args.args[0][-2:], ["2501.09747", "2"])
            self.assertEqual(fetch.call_args.kwargs["env"], {})

    def test_links(self):
        outside = self.root.parent / "secret.md"
        outside.write_text("unchanged")
        (self.root / "agenda.md").symlink_to(outside)
        os.link(outside, self.root / "feedback.md")
        (self.root / "papers").rmdir()
        (self.root / "papers").symlink_to(outside.parent)
        (self.root / "zotero").symlink_to(outside.parent)
        for path in ("agenda.md", "feedback.md", "papers/secret.md"):
            self.assertIn("error", self.call("read", path=path))
            self.assertIn("error", self.call("append", path=path, content="oops"))
        self.assertIn("error", self.call("queue", arxiv="2501.09747"))
        self.assertFalse((outside.parent / "2501.09747.json").exists())
        self.assertEqual(outside.read_text(), "unchanged")
        alias = self.root.parent / "alias"
        alias.symlink_to(self.root.parent)
        with patch.object(plugin, "ROOT", alias / "research"):
            self.assertIn("error", self.call("list"))


if __name__ == "__main__":
    unittest.main()
