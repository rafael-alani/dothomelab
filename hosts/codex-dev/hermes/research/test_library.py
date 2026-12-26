import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import plugin


class BurnCommandTest(unittest.TestCase):
    def setUp(self):
        ctx = Mock()
        plugin.register(ctx)
        ctx.register_command.assert_called_once()
        name, self.command = ctx.register_command.call_args.args
        self.assertEqual(name, "research-burn")
        self.assertEqual([call.kwargs["name"] for call in ctx.register_tool.call_args_list],
                         ["research_library", "read_arxiv"])
        runner = patch("plugin.subprocess.run", return_value=Mock(returncode=0, stdout="OK\n"))
        self.run_command = runner.start()
        self.addCleanup(runner.stop)

    def test_owner_webapp_and_local_terminal(self):
        identity = SimpleNamespace(host_owner_subject=lambda: "owner", same_owner=lambda a, b: a == b)
        source = SimpleNamespace(profile="researcher", user_id="owner", chat_type="dm")
        with patch.dict("sys.modules", {"gateway.owner_identity": identity}):
            self.assertEqual(self.command("start 24", platform="local", source=source), "OK")
            source.user_id = "other"
            self.assertIn("local Researcher", self.command("stop", platform="local", source=source))
        self.run_command.assert_called_once()
        call = self.run_command.call_args
        self.assertEqual(call.args[0], ["/opt/hermes/.venv/bin/python", "-B", "-m",
                                        "research.demand", "start", "24"])
        self.assertEqual(call.kwargs["env"], {
            "HOME": "/opt/data", "HERMES_HOME": "/opt/data/profiles/researcher",
            "PYTHONPATH": "/opt/hermes:/opt/homelab", "TZ": "Europe/Amsterdam",
            "PATH": "/opt/hermes/.venv/bin:/usr/local/bin:/usr/bin:/bin"})
        self.assertEqual(call.kwargs["cwd"], "/opt/hermes")
        self.assertEqual(call.kwargs["timeout"], 65)
        self.assertEqual(call.kwargs["stderr"], subprocess.DEVNULL)
        for platform, args in (("tui", "start"), ("desktop", "start 1"), ("cli", "status"), ("cli", "stop")):
            self.assertEqual(self.command(args, platform=platform), "OK")
            self.assertEqual(self.run_command.call_args.args[0][4:], args.split())

    def test_rejects_non_owner_and_extra_arguments(self):
        for platform in (None, "telegram", "discord", "api_server", "cron", "local", "webhook"):
            self.assertIn("local Researcher", self.command("start", platform=platform))
        for platform, profile, kind in (("telegram", "researcher", "dm"), ("local", "other", "dm"),
                                        ("local", "researcher", "group"), ("cli", "researcher", "dm")):
            source = SimpleNamespace(profile=profile, chat_type=kind)
            self.assertIn("local Researcher", self.command("start", platform=platform, source=source))
        for args in ("", "start 0", "start 25", "start -1", "start ９", "start 24 x",
                     "start 1; touch x", "stop 2", "status -v", "resume", "start --help"):
            self.assertIn("Use /research-burn", self.command(args, platform="cli"))
        self.run_command.assert_not_called()

    def test_never_echoes_failed_output(self):
        self.run_command.side_effect = [Mock(returncode=1, stdout="private"),
                                        subprocess.TimeoutExpired("private", 65), OSError("private")]
        for _ in range(3):
            output = self.command("status", platform="cli")
            self.assertIn("Could not confirm", output)
            self.assertNotIn("private", output)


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
