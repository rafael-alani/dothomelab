"""Use the pinned Hermes Python environment. Only temporary profiles are touched."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


class DirectionTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve() / "profiles/researcher"
        self.home.mkdir(parents=True)
        (self.home / "config.yaml").write_text("database:\n  journal_mode: delete\n")
        env = patch.dict(os.environ, {"HERMES_HOME": str(self.home)})
        env.start()
        self.addCleanup(env.stop)
        import direction
        self.d = direction
        self.assertEqual(self.d._home(), self.home)
        self.db = self.d.open_persistence(self.d.profile_scope(home=self.home), eager=True)
        self.addCleanup(self.db.close)

    def test_seed_and_edit(self):
        sid = self.d.ensure()
        self.assertEqual(self.d.read()[0], sid)
        extra, text = self.d.read(spare=True)
        self.assertNotEqual(extra, sid)
        self.assertIn(self.d.read()[1], text)
        for title, key in self.d._bindings().items():
            row = self.db.sessions.get(key)
            self.assertEqual(row.title, title)
            self.assertTrue(row.pinned and not row.hidden and not row.archived)
            self.assertEqual(row.message_count, 1)
            self.assertEqual(self.db.messages.read_transcript(key)[0].role, "assistant")
        key = "goal:" + sid
        state = self.d.GoalState.from_json(self.db.state_meta.get(key))
        state.goal = "Test another approach"
        state.created_at -= 36 * 3600
        state.subgoals = ["A criterion"]
        self.db.state_meta.set(key, state.to_json())
        self.db.sessions.set_title(sid, "Revised direction")
        self.assertEqual(self.d.ensure(), sid)
        self.assertIn(state.goal, self.d.read()[1])
        self.assertIn(state.subgoals[0], self.d.read(True)[1])
        self.d.record(sid, "Test progress")
        self.assertEqual(self.db.messages.read_transcript(sid)[-1].content, "Test progress")
        self.assertEqual(self.db.state_meta.get(key), state.to_json())
        with self.assertRaises(ValueError):
            self.d.record("other", "No")

    def test_pause_clear_and_corruption(self):
        sid = self.d.ensure()
        extra, _ = self.d.read(True)
        for target in (extra, sid):
            key = "goal:" + target
            state = json.loads(self.db.state_meta.get(key))
            for status in ("paused", "done", "cleared"):
                self.db.state_meta.set(key, json.dumps(dict(state, status=status)))
                self.assertEqual(self.d.ensure(), sid)
                self.assertIsNone(self.d.read(True))
                self.assertEqual(self.d.read() is None, target == sid)
        self.db.state_meta.set(key, "{}")
        with self.assertRaises(RuntimeError):
            self.d.read()

    def test_collision(self):
        sid = self.d.new_session_id()
        self.db.sessions.create(self.d.NewSession(session_id=sid, source="cli"))
        self.db.sessions.set_title(sid, "Spare research")
        with self.assertRaises(RuntimeError):
            self.d.ensure()
        self.assertIsNone(self.db.sessions.get_by_title("Research direction"))
        self.assertIsNone(self.db.state_meta.get("goal:" + sid))

    def test_follow_compression_and_require_live_owner(self):
        sid = self.d.ensure()
        tip = self.d.new_session_id()
        self.db.sessions.end(sid, "compression")
        self.db.sessions.create(self.d.NewSession(session_id=tip, source="cli", parent_session_id=sid))
        raw = json.loads(self.db.state_meta.get("goal:" + sid))
        self.db.state_meta.set("goal:" + sid, json.dumps(dict(raw, status="cleared")))
        self.db.state_meta.set("goal:" + tip, json.dumps(dict(raw, goal="Rotated goal")))
        self.assertIn("Rotated goal", self.d.read()[1])
        self.d.record(sid, "Progress after rotation")
        self.assertEqual(self.db.messages.read_transcript(tip)[-1].content, "Progress after rotation")
        self.db.close()
        with self.assertRaises(RuntimeError):
            self.d.record(sid, "No writer here")


if __name__ == "__main__":
    unittest.main()
