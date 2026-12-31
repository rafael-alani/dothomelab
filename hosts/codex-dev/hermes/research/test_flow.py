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

    def manual(self, args):
        self.job.update(enabled=True, state="scheduled", next_run_at="2027-01-01T04:02:00+01:00")
        self.install(patch("cron.jobs.get_job", return_value=self.job))
        self.info = dict(reset=int(time.time()) + 6 * 86400, left=80, session_left=None, session_reset=None)
        self.balance = self.install(patch.object(self.f.burn, "balance", return_value=self.info))
        self.command = self.f.demand.command
        return self.command(args)

    def test_manual_no_spend_status_start_and_bounded_run(self):
        self.assertIn("80%", self.manual(["status"]))
        self.assertFalse(self.f.demand.path().exists())
        self.assertIn("0/2", self.command(["start", "2"]))
        self.assertIn("0/2", self.command(["start", "24"]))
        for index in (1, 2):
            c = self.begin()
            self.assertIsInstance(c.grant, self.f.demand.ManualGrant)
            self.assertEqual(c.grant.slot, index)
            self.assertFalse(self.f.demand.read()["running"])
            c.before_model(self.agent)
            self.assertTrue(self.f.demand.read()["running"])
            self.info["left"] -= 10
            c.finish("Primary evidence https://arxiv.org/abs/2501.09747")
            c.close()
            self.assertFalse(self.f.demand.read()["running"])
            if index == 1:
                self.assertIsNone(self.f.burn.available())
                with self.f.demand.update() as state:
                    state["last"] -= 901
        self.assertIn("limit reached", self.command(["status"]))
        self.assertIn("On-demand research", self.db.messages.read_transcript(c.goal[0])[-1].content)
        self.usage.assert_not_called()
        self.assertFalse(list(self.root.glob("*.claim")))

    def test_manual_reset_change_or_replenishment(self):
        self.manual(["start"])
        self.info["left"] = 48
        self.assertIn("48%", self.command(["status"]))
        self.info["left"] = 75  # replenished, even though still below the initial 80%
        self.assertIsNone(self.f.burn.available())
        self.assertIn("refreshed", self.command(["status"]))
        self.command(["start"])
        self.info["reset"] += 500
        self.assertIsNone(self.f.burn.available())
        self.assertIsNone(self.f.demand.active())
        self.usage.assert_not_called()

    def test_manual_stop_during_work(self):
        self.manual(["start"])
        c = self.begin()
        c.before_model(self.agent)
        self.assertIn("in flight", self.command(["stop"]))
        c.finish("Primary evidence https://arxiv.org/abs/2501.09747")
        c.close()
        self.assertIsNone(self.f.demand.active())
        self.assertNotIn("in flight", self.command(["status"]))
        self.assertEqual(self.f.board.peek().title, "Question B")
        self.usage.assert_not_called()

    def test_manual_stops_if_reserve_or_probe_failure(self):
        self.manual(["start"])
        self.info["session_reset"] = int(time.time()) + 3600
        self.info["session_left"] = 20
        self.assertIsNone(self.f.burn.available())
        self.assertIn("20% reserve", self.command(["status"]))
        self.assertIn("Cannot start", self.command(["start"]))
        self.info["session_left"] = 50
        self.info["left"] = 20
        self.assertIn("Cannot start", self.command(["start"]))
        self.info["left"] = 70
        self.command(["start"])
        self.balance.side_effect = ValueError()
        self.assertIsNone(self.f.burn.available())
        self.assertIsNone(self.f.demand.active())
        self.usage.assert_not_called()

    def test_manual_no_implicit_renewal_or_unpause(self):
        self.manual(["status"])
        for value in ("0", "999", "-1", "abc"):
            self.assertEqual(self.command(["start", value]), self.f.demand.HELP)
        self.job["state"] = "paused"
        self.assertIn("Enable", self.command(["start"]))
        self.job["state"] = "scheduled"
        self.assertIn("0/24", self.command(["start"]))
        with self.f.demand.update() as state:
            state["expires"] = time.time() - 1
        self.assertIsNone(self.f.demand.active())
        self.assertIn("expired", self.command(["status"]))
        self.info["reset"] = int(time.time()) + 1200
        self.assertIn("too close", self.command(["start"]))

    def test_manual_stop_before_claim_and_crash(self):
        self.manual(["start"])
        grant = self.f.burn.available()
        self.command(["stop"])
        with self.assertRaises(ValueError):
            grant.write("claim")
        self.command(["start"])
        grant = self.f.burn.available()
        grant.write("claim")
        with self.f.demand.update() as state:
            state["last"] -= 1200
        self.assertIsNone(self.f.burn.available())
        self.usage.assert_not_called()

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

    def test_keep_low_priority_seed_questions_for_tested_reset_only(self):
        f = self.f
        reset = int(time.time()) + 6 * 86400
        grant = f.burn.Grant(reset, "codex", 1)
        grant.write("claim")
        grant.write("verified")
        old = time.time() - 901
        os.utime(grant.path("claim"), (old, old))
        job = dict(enabled=True, state="scheduled")
        reading = dict(reset=reset, left=82, session_left=None, session_reset=None)
        with patch("cron.jobs.get_job", return_value=job), patch.object(f.burn, "balance", return_value=reading):
            c = self.begin("A")
            self.assertFalse(c.direct)
            self.assertNotIn("Question A", c.context)
            c.finish("Goal-based comparison")
            self.assertEqual(f.board.peek().title, "Question A")
            with patch.dict(reading, reset=reset + 600):
                self.assertFalse(f.keep_for_spare(f.board.peek()))
            with patch.dict(job, state="paused"):
                self.assertFalse(f.keep_for_spare(f.board.peek()))
            with patch.dict(reading, left=20):
                self.assertFalse(f.keep_for_spare(f.board.peek()))
            with f.board._open() as (db, _):
                f.board.kb.edit_task(db, f.board.kb.list_tasks(db, status="ready")[0].id, priority=10)
            self.assertFalse(f.keep_for_spare(f.board.peek()))
            self.assertTrue(self.begin().direct)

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
