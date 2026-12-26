import datetime as dt
import fcntl
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import burn

NOW = 1_798_000_000


def stamp(seconds):
    return dt.datetime.fromtimestamp(NOW + seconds, dt.timezone.utc).isoformat()


def codex(hours=9, left=35, session=20, fetched=-5):
    return {"provider": "openai-codex", "source": "usage_api", "fetched_at": stamp(fetched),
            "windows": [{"label": "Weekly", "used_percent": 100 - left,
                         "resets_at": stamp(hours * 3600)},
                        {"label": "Session", "used_percent": 100 - session,
                         "resets_at": stamp(7200)}]}


def google():
    return {"status": "SUCCESS", "command": {"name": "usage", "data": {"groups": [
        {"name": "Claude", "buckets": []},
        {"name": "Gemini Models", "buckets": [
            {"id": "gemini-weekly", "remaining_fraction": 0.6, "reset_time": stamp(3700)},
            {"id": "gemini-5h", "remaining_fraction": 0.8, "reset_time": stamp(7300)}]}]}}}


class BurnTest(unittest.TestCase):
    def test_codex_limits(self):
        for hours in (1, 8, 10):
            self.assertEqual(burn.eligible("codex", codex(hours), NOW), NOW + hours * 3600)
        for doc in (codex(0.5), codex(10.01), codex(left=34.9), codex(session=19.9)):
            self.assertIsNone(burn.eligible("codex", doc, NOW))

    def test_unknown_data(self):
        no_short = codex()
        no_short["windows"].pop()
        for doc in (codex(fetched=-301), codex(fetched=1), codex(left=float("nan")),
                    no_short, dict(codex(), provider="other"), dict(codex(), unavailable_reason="busy")):
            with self.assertRaises(ValueError):
                burn.eligible("codex", doc, NOW)

    def test_google_group(self):
        data = google()
        self.assertEqual(burn.eligible("gemini", data, NOW), NOW + 3700)
        groups = data["command"]["data"]["groups"]
        self.assertEqual(burn.eligible("gemini", {"groups": groups}, NOW), NOW + 3700)
        groups.append({"name": "Gemini other", "buckets": []})
        with self.assertRaises(ValueError):
            burn.eligible("gemini", data, NOW)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        flags = {"HERMES_BURN_CODEX_MODEL": "gpt-6-sol",
                 "HERMES_BURN_GEMINI_MODEL": "gemini-4-example"}
        for ctx in (patch.object(burn, "STATE", home),
                    patch.object(burn, "HEADROOM", home / "headroom.json"),
                    patch.dict(os.environ, flags, clear=True)):
            ctx.start()
            self.addCleanup(ctx.stop)
        self.metrics = dict(host_free_gib=24, vm_free_gib=3, ssd_free_gib=200, busy=False)
        burn.HEADROOM.write_text(json.dumps(self.metrics))

    def test_capacity_fails_closed(self):
        for k, v in (("busy", True), ("host_free_gib", 15), ("ssd_free_gib", 89),
                     ("vm_free_gib", 1), ("vm_free_gib", "invalid")):
            burn.HEADROOM.write_text(json.dumps(dict(self.metrics, **{k: v})))
            with self.assertRaises(ValueError):
                burn.capacity()
        burn.HEADROOM.write_text(json.dumps(self.metrics))
        os.utime(burn.HEADROOM, (NOW, NOW))
        with patch.object(burn.time, "time", return_value=NOW + 301), self.assertRaises(ValueError):
            burn.capacity()

    @patch.object(burn, "report", return_value="Capacity review")
    @patch.object(burn, "usage", return_value=NOW + 7200)
    def test_terminal_consent_is_per_provider(self, usage, report):
        os.environ.clear()
        (burn.STATE / "codex.included").write_text("off\n")
        (burn.STATE / "gemini.included").write_text("included-only\n")
        self.assertIn("codex:observe-only gemini:eligible", burn.check(False))
        report.assert_not_called()
        self.assertIn("report:gemini", burn.check(True))
        self.assertEqual(report.call_args.args[:2], ("gemini", "gemini-4-hydrogen-medium"))
        (burn.STATE / "gemini.included").write_text("off\n")
        self.assertEqual(burn.check(True), "codex:observe-only gemini:observe-only")
        self.assertEqual(report.call_count, 1)

    @patch.object(burn, "report", return_value="Safe answer")
    @patch.object(burn, "usage", side_effect=lambda route: NOW + (9000 if route == "codex" else 3700))
    def test_dry_run_and_claims(self, usage, report):
        self.assertIn("observe-only", burn.check(True))
        os.environ.update(HERMES_BURN_CODEX_INCLUDED_ONLY="1", HERMES_BURN_GEMINI_INCLUDED_ONLY="1")
        self.assertIn("eligible", burn.check(False))
        report.assert_not_called()
        self.assertIn("report:gemini", burn.check(True))
        report.assert_called_once_with("gemini", "gemini-4-example",
                                       {k: v for k, v in self.metrics.items() if k != "busy"})
        report.side_effect = ValueError()
        self.assertEqual(burn.check(True), "failed:claimed-codex")
        self.assertIn("already-claimed", burn.check(True))
        self.assertEqual(report.call_count, 2)
        self.assertEqual(len(list(burn.STATE.glob("*.txt"))), 1)

    @patch.object(burn, "report")
    @patch.object(burn, "usage", side_effect=[NOW + 7200, None, None])
    def test_recheck(self, usage, report):
        os.environ["HERMES_BURN_CODEX_INCLUDED_ONLY"] = "1"
        self.assertIn("recheck", burn.check(True))
        report.assert_not_called()

    def test_exclusion(self):
        with (burn.STATE / ".lock").open("a") as f, patch("sys.argv", ["burn.py", "--run"]), \
                patch.object(os, "umask"):
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.assertEqual(burn.main(), "skip:locked")

    @patch.object(burn.subprocess, "run")
    def test_google_settings(self, run):
        run.return_value.stdout = b'{"status":"SUCCESS","response":"capacity report"}'
        self.assertEqual(burn.report("gemini", "gemini-4-example", {}), "capacity report")
        command = run.call_args.args[0]
        policy = json.loads(command[command.index("--settings") + 1])
        self.assertFalse(policy["useG1Credits"])
        self.assertIn("command(*)", policy["permissions"]["deny"])
        self.assertIn("mcp(*)", policy["permissions"]["deny"])


if __name__ == "__main__":
    unittest.main()
