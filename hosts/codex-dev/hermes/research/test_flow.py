"""Integration with disposable Hermes databases, stubbed quota and no inference."""
import os
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch


class CycleTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = root = Path(tmp.name).resolve()
        profile = root / "profiles/researcher"
        profile.mkdir(parents=True)
        for home in (profile, root):
            (home / "config.yaml").write_text("database:\n  journal_mode: delete\n")
        self.install(patch.dict(os.environ, HOME=str(root), HERMES_HOME=str(profile),
                                HERMES_KANBAN_HOME=str(root)))
        from research import flow as f
        self.f = f
        self.install(patch.object(f.plugin, "ROOT", root))
        (root / "daily").mkdir()
        self.install(patch.object(f.burn, "STATE", root))
        self.install(patch.object(f.burn, "capacity", return_value=True))
        self.usage = self.install(patch.object(f.burn, "usage", return_value=int(time.time()) + 6000))
        (root / "codex.included").write_text("included-only")
        self.install(patch.object(f.enroll, "bindings", return_value={
            "Deep research": "A", "Learning review": "B", "Spare research": "C"}))
        self.sid = f.direction.ensure()
        db = f.direction.open_persistence(f.direction.profile_scope(home=profile), eager=True)
        self.addCleanup(db.close)
        self.db = db
        f.board.ensure(self.sid, [("Question A", "Check A"), ("Question B", "Check B")])
        self.assertTrue(str(f.board._directory()).startswith(str(root)))
        self.job = dict(id="C", name="Renamed", model="gpt-6-sol", provider="openai-codex",
                        script=f.enroll.GATE, deliver="local", enabled_toolsets=f.enroll.TOOLS + ["no_mcp"])
        self.runtime = SimpleNamespace(model="gpt-6-sol", max_iterations=80, fallback_model=None,
            fallback_notice=None, runtime=dict(base_url=f.quota.BASE, provider="openai-codex", api_key="fixture"))
        self.install(patch("agent.account_usage.resolve_codex_runtime_credentials",
                           return_value={"api_key": "fixture"}))
        self.agent = SimpleNamespace(valid_tool_names=[], interrupt=lambda **kw: None)

    def install(self, mock):
        result = mock.start()
        self.addCleanup(mock.stop)
        return result

    def begin(self, name="C"):
        cycle = self.f.Cycle(dict(self.job, id=name), "turn-1")
        self.addCleanup(cycle.close)
        self.assertTrue(cycle.begin(self.runtime, {}))
        return cycle

    def test_spare(self):
        f = self.f
        c = self.begin()
        self.assertEqual(self.runtime.max_iterations, 12)
        self.assertIn("Question A", c.context)
        c.before_model(self.agent)
        self.assertTrue(c.grant.path("claim").exists())
        c.finish("A limitation and test https://arxiv.org/abs/2501.09747")
        c.close()
        self.assertTrue(c.grant.path("verified").exists())
        self.assertEqual(self.usage.call_count, 3)
        self.assertEqual(f.board.peek().title, "Question B")
        self.assertEqual(len(list((self.root / "daily").iterdir())), 1)
        self.assertIn("Done", self.db.messages.read_transcript(c.goal[0])[-1].content)

    def test_partial_progress_moves_to_next_card_then_stops_when_empty(self):
        c = self.begin()
        c.before_model(self.agent)
        c.finish("[OPEN] Evidence gap https://arxiv.org/abs/2501.09747")
        c.close()
        with self.f.board._open() as (db, _):
            self.assertEqual(self.f.board.kb.get_task(db, c.task.id).status, "blocked")
        self.assertTrue(c.grant.path("verified").exists())
        old = time.time() - 901
        os.utime(c.grant.path("claim"), (old, old))
        other = self.begin()
        self.assertEqual(other.grant.slot, 2)
        self.assertIn("Question B", other.context)
        other.before_model(self.agent)
        other.finish("Second finding https://arxiv.org/abs/2501.09747")
        other.close()
        self.assertIsNone(self.f.board.peek())
        self.usage.reset_mock()
        self.assertFalse(self.f.Cycle(self.job, "empty").begin(self.runtime, {}))
        self.usage.assert_not_called()

    def test_routine_independent(self):
        c = self.begin("B")
        self.assertIn("Check A", c.context)
        c.before_model(self.agent)
        c.finish("Discuss the baseline?")
        self.assertEqual(self.f.board.peek().title, "Question A")
        self.usage.assert_not_called()
        self.assertIn("Discuss the baseline?", self.db.messages.read_transcript(self.sid)[-1].content)

    def test_unresolved(self):
        c = self.begin("A")
        c.finish("[OPEN] Missing control. https://arxiv.org/abs/2501.09747")
        with self.f.board._open() as (db, _):
            self.assertEqual(self.f.board.kb.get_task(db, c.task.id).status, "blocked")
        self.usage.assert_not_called()

    def test_no_source(self):
        c = self.begin()
        c.before_model(self.agent)
        with self.assertRaises(ValueError):
            c.finish("Nothing here")
        c.close()
        self.assertFalse(c.grant.path("verified").exists())

    def test_stop_and_pause(self):
        f = self.f
        c = self.begin()
        key = "goal:" + c.goal[0]
        goal = f.direction.GoalState.from_json(self.db.state_meta.get(key))
        goal.status = "paused"
        self.db.state_meta.set(key, goal.to_json())
        with self.assertRaises(ValueError):
            c.before_model(self.agent)
        self.assertFalse(c.grant.path("claim").exists())
        c.close()
        self.assertFalse(f.Cycle(self.job, "other").begin(self.runtime, {}))
        self.assertIn("Check B", self.begin("B").context)

    def test_pins(self):
        for key, value in (("model","other"), ("provider", "paid"), ("deliver", "bot-chat"),
                           ("script", None), ("enabled_toolsets", ["delegation"])):
            with self.assertRaises(ValueError):
                self.f.Cycle(dict(self.job, **{key: value}), "bad").begin(self.runtime, {})
        self.runtime.fallback_model = ["paid"]
        with self.assertRaises(ValueError):
            self.begin()
        self.usage.assert_not_called()


if __name__ == "__main__":
    unittest.main()
