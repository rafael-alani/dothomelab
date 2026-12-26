"""Run as a standalone script in the pinned Hermes image, in a fresh Python process."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


class BoardTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name).resolve()
        env = patch.dict(os.environ, {"HOME": str(home), "HERMES_HOME": str(home),
                                      "HERMES_KANBAN_HOME": str(home)}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        (home / "config.yaml").write_text("database:\n  journal_mode: delete\n")
        from hermes_cli import kanban_db as kb
        import board
        self.assertEqual(kb.kanban_home(), home)
        self.board = board
        self.kb = kb
        self.home = home
        board.ensure("direction", [("First", "One"), ("Second", "Two")])

    def test_seed_and_reprioritize(self):
        b = self.board
        with b._open() as (c, _):
            first, second = self.kb.list_tasks(c)
            self.assertTrue(first.goal_mode)
            self.assertEqual((first.session_id, first.goal_max_turns), ("direction", 1))
            self.kb.edit_task(c, second.id, priority=10, title="Changed")
            from hermes_cli.kanban_db_dispatch import dispatch_once
            result = dispatch_once(c, board=b.BOARD, dry_run=True)
            self.assertCountEqual(result.skipped_nonspawnable, [first.id, second.id])
        b.ensure("direction", [("Replacement", "Third")])
        self.assertEqual(b.peek().title, "Changed")
        self.assertIsNone(b.claim(first, "direction"))
        with self.assertRaises(RuntimeError):
            b.ensure("different", [])
        self.assertFalse((self.home / "kanban.db").exists())

    def test_shared_and_unassigned(self):
        b = self.board
        with b._open() as (c, _):
            self.kb.create_task(c, title="Foreign", board=b.BOARD, priority=60, assignee="default")
            self.kb.create_task(c, title="Mine", board=b.BOARD, priority=50)
        researcher = self.home / "profiles/researcher"
        researcher.mkdir(parents=True)
        (researcher / "config.yaml").write_text((self.home / "config.yaml").read_text())
        with patch.dict(os.environ, {"HERMES_HOME": str(researcher)}):
            self.assertEqual(b.peek().title, "Mine")
            claimed = b.claim(b.peek(), "direction")
            self.assertTrue(b.finish(claimed, "Found evidence", success=True))

    def test_claim_and_complete(self):
        b = self.board
        item = b.peek()
        task = b.claim(item, "direction")
        self.assertTrue(b.check(task))
        self.assertIsNone(b.claim(item, "direction"))
        self.assertTrue(b.finish(task, "Evidence in daily/report.md", success=True))
        self.assertFalse(b.finish(task, "Duplicate", success=True))
        with b._open() as (c, _):
            self.assertEqual(self.kb.get_task(c, task.id).status, "done")
            self.assertEqual(self.kb.latest_summary(c, task.id), "Evidence in daily/report.md")

    def test_routine(self):
        b = self.board
        item = b.peek()
        run = b.start_run("Scan", "Read", "direction", "scan-1")
        self.assertEqual(item, b.peek())
        self.assertIsNone(b.start_run("Scan", "Read", "direction", "scan-1"))
        self.assertTrue(b.finish(run, "Could not verify", success=False))
        with b._open() as (c, _):
            self.assertEqual(self.kb.get_task(c, run.id).status, "blocked")
            self.assertEqual(self.kb.latest_run(c, run.id).summary, "Could not verify")

    def test_edit_fence_and_comments(self):
        b = self.board
        item = b.peek()
        self.assertTrue(b.add_comment(item, "Progress"))
        with b._open() as (c, _):
            for n in range(4):
                self.kb.add_comment(c, item.id, "Rafael", str(n))
        self.assertEqual(b.recent_comments(item), ["1", "2", "3"])
        task = b.claim(item, "direction")
        self.assertFalse(b.add_comment(item, "Stale progress"))
        with b._open() as (c, _):
            self.kb.edit_task(c, task.id, body="New question")
        self.assertFalse(b.check(task))
        self.assertFalse(b.finish(task, "Stale answer", success=True))

    def test_edit_during_claim(self):
        b = self.board
        item = b.peek()
        native = self.kb.claim_task

        def race(*args, **kwargs):
            with b._open() as (c, _):
                self.kb.edit_task(c, item.id, title="Revised")
            return native(*args, **kwargs)

        with patch.object(self.kb, "claim_task", race):
            self.assertIsNone(b.claim(item, "direction"))
        self.assertEqual(b.peek().title, "Revised")

    def test_edit_during_completion(self):
        b = self.board
        task = b.claim(b.peek(), "direction")
        native = self.kb.complete_task

        def race(*args, **kwargs):
            with b._open() as (c, _):
                self.kb.edit_task(c, task.id, priority=12)
            return native(*args, **kwargs)

        with patch.object(self.kb, "complete_task", race):
            self.assertFalse(b.finish(task, "Stale result", success=True))
        with b._open() as (c, _):
            fresh = self.kb.get_task(c, task.id)
            self.assertEqual((fresh.status, fresh.priority, fresh.result), ("running", 12, None))

    def test_journal_guard(self):
        b = self.board
        with patch.object(b, "resolve_journal_mode", return_value="wal"):
            with self.assertRaises(RuntimeError):
                b.peek()
        with b._open() as (c, _):
            self.assertEqual(c.execute("PRAGMA journal_mode").fetchone()[0], "delete")
            self.assertEqual(c.execute("PRAGMA quick_check").fetchone()[0], "ok")

    def test_no_takeover(self):
        b = self.board
        with patch.object(b, "profile_exists", return_value=True):
            with self.assertRaises(RuntimeError):
                b.peek()
        (self.home / "kanban/boards/research/research-session").rename(self.home / "detached")
        with self.assertRaises(RuntimeError):
            b.ensure("direction", [])


if __name__ == "__main__":
    unittest.main()
