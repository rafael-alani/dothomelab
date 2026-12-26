"""Run standalone with the pinned Hermes Python. No live jobs, providers or model calls."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


class EnrollmentTest(unittest.TestCase):
    def test_enrollment(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        work = Path(tmp.name).resolve()
        root = work / "data"
        home = root / "profiles/researcher"
        home.mkdir(parents=True)
        for directory in (root, home):
            (directory / "config.yaml").write_text("database:\n  journal_mode: delete\n")
        # A custom Docker root, distinct from ~/.hermes. Let Hermes find the shared board.
        env = dict(HOME=str(work), HERMES_HOME=str(home), PATH=os.defpath)
        with patch.dict(os.environ, env, clear=True):
            self.exercise(work, root, home)

    def exercise(self, work, root, home):
        from research import board, direction, enroll, plugin, setup
        from cron import jobs, scheduler
        from cron.scheduler_pregate import run_pre_agent_gates
        from hermes_cli.kanban_db_dispatch import dispatch_once

        self.assertEqual(direction._home(), home)
        self.assertEqual(board.kb.kanban_home(), root)
        self.assertEqual(board._directory(), root / "kanban/boards/research")
        library = root / "work/research"
        library.mkdir(parents=True)
        (library / "agenda.md").write_text("# Fixture\n")
        (library / "backlog.md").write_text(
            "- [ ] **Latency** Compare with a matched deadline.\n"
            "- [x] **Complete** Done.\n"
            "- [ ] **Transfer** Test a second policy.\n")
        with patch.object(setup, "RESEARCH", home), patch.object(setup, "LIBRARY", library):
            setup.schedule()
        original = {j["name"]: j["id"] for j in jobs.list_jobs(include_paused=True)}
        self.assertEqual(len(original), 6)
        with patch.object(plugin, "ROOT", library):
            enroll.enroll()
            enroll.enroll()
        ids = enroll.bindings()
        self.assertEqual(len(jobs.list_jobs(include_paused=True)), 7)
        self.assertEqual({name: ids[name] for name in original}, original)
        spare = jobs.get_job(ids[enroll.SPARE])
        self.assertTrue(spare["enabled"] and spare["next_run_at"])
        self.assertEqual(spare["state"], "scheduled")
        self.assertEqual(spare["schedule"]["expr"], "2,17,32,47 * * * *")
        self.assertEqual(spare["timezone"], "Europe/Amsterdam")
        self.assertEqual((spare["script"], spare["deliver"]), (enroll.GATE, "local"))
        self.assertEqual((spare["provider"], spare["model"]), (enroll.PROVIDER, enroll.MODEL))
        self.assertEqual(spare["skills"], ["research-cycle"])
        self.assertCountEqual(spare["enabled_toolsets"], setup.TOOLS + ["no_mcp"])
        self.assertEqual((spare["catch_up"], spare["grace_minutes"]), (False, 2))
        self.assertFalse(spare["wrap_response"] or spare.get("jitter_seconds", 0))

        # Use the actual script interpreter and pre-agent scheduler gates, with an inert
        # available() in the temporary tree. Never start run_job or query live quotas.
        gate = home / "scripts" / enroll.GATE
        self.assertEqual(gate.read_text(), enroll.SCRIPT)
        self.assertEqual(enroll.SCRIPT.count("/opt/homelab"), 1)
        gate.write_text(enroll.SCRIPT.replace("/opt/homelab", str(work)))
        (work / "burn.py").write_text(
            "from pathlib import Path\ndef available():\n"
            "    Path(__file__).with_suffix('.called').touch()\n    return None\n")
        early, _, _ = run_pre_agent_gates(spare, spare["id"], spare["name"], None, None)
        self.assertTrue((work / "burn.called").is_file())
        self.assertEqual((early[0], early[2], early[3]), (True, "[SILENT]", None))
        self.assertIn("wakeAgent=false", early[1])
        saved = jobs.save_job_output(spare["id"], early[1])
        self.assertTrue(saved.is_relative_to(home))
        self.assertEqual(saved.read_text(), early[1])

        main, _ = direction.read()
        extra, _ = direction.read(True)
        self.assertNotEqual(main, extra)
        with board._open(main) as (conn, _):
            tasks = board.kb.list_tasks(conn)
            self.assertEqual([t.title for t in tasks], ["Latency", "Transfer"])
            self.assertEqual({t.session_id for t in tasks}, {main})
            dry = dispatch_once(conn, board=board.BOARD, dry_run=True)
            self.assertCountEqual(dry.skipped_nonspawnable, [t.id for t in tasks])
        run = board.start_run("Paper discovery", "Fixture", main, "fixture-1")
        self.assertTrue(board.finish(run, "Matched deadline", success=True))
        with scheduler._open_cron_session_db(jobs.get_job(ids["Paper discovery"])) as db:
            self.assertEqual(db.scope.profile_dir, home)
            for sid in (main, extra):
                direction.record(sid, "Fixture progress")
                self.assertEqual(db.messages.read_transcript(sid)[-1].content, "Fixture progress")
        with patch.dict(os.environ, {"HERMES_HOME": str(root)}):
            with board._open(main) as (conn, _):
                self.assertEqual(board.kb.latest_summary(conn, run.id), "Matched deadline")
        self.assertEqual(board.peek().title, "Latency")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    unittest.main()
