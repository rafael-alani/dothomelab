import datetime as dt
import io
import json
import os
import subprocess
import sys
import types
import unittest
from unittest.mock import patch, Mock

import quota

NOW = 1_798_000_000


def stamp(offset):
    return dt.datetime.fromtimestamp(NOW + offset, dt.timezone.utc)


def codex(plan="pro_lite", reset=3600, weekly=32, short=None):
    raw = dict(allowed=True, limit_reached=False, secondary_window=None)
    rows = []
    for key, label, duration, left, seconds in [
            ("primary_window", "Weekly", quota.WEEK, weekly, reset),
            ("secondary_window", "Session", quota.SESSION, short, 3600)]:
        if left is None:
            continue
        raw[key] = dict(limit_window_seconds=duration, reset_at=NOW + seconds,
                        used_percent=100 - left, reset_after_seconds=seconds)
        rows.append(types.SimpleNamespace(label=label, scope="account", used_percent=100 - left,
                                          reset_at=stamp(seconds)))
    return types.SimpleNamespace(provider="openai-codex", source="usage_api", fetched_at=stamp(0),
                                 unavailable_reason=None, plan=plan.replace("_", " ").title(),
                                 windows=rows, raw={"plan_type": plan, "rate_limit": raw})


def google():
    return {"groups": [{"name": "Gemini Models", "buckets": [
        {"id": "gemini-weekly", "remaining_fraction": 0.35, "reset_time": stamp(4000).isoformat()},
        {"id": "gemini-5h", "remaining_fraction": 0.21, "reset_time": stamp(8000).isoformat()}]}]}


class QuotaTest(unittest.TestCase):
    def setUp(self):
        for ctx in (patch.object(quota.time, "time", return_value=NOW), patch.dict(os.environ, {}, clear=True)):
            ctx.start()
            self.addCleanup(ctx.stop)

    def test_status_outside_work_window_and_at_reserve(self):
        for reset, weekly in ((86400, 80), (2999, 55), (3600, 20), (3600, 3.25), (3600, 0)):
            snapshot = codex(reset=reset, weekly=weekly)
            snapshot.raw.update(email="private", account_id="hidden")
            self.assertEqual(quota.codex_status(snapshot, NOW), {
                "reset": NOW + reset, "left": weekly, "session_reset": None, "session_left": None})
            self.assertIsNone(quota.codex(snapshot, NOW))

    def test_status_maps_by_duration_with_session_at_reserve(self):
        snapshot = codex("plus", reset=7200, weekly=52.5, short=20)
        raw = snapshot.raw["rate_limit"]
        raw["primary_window"], raw["secondary_window"] = raw["secondary_window"], raw["primary_window"]
        snapshot.windows.reverse()
        self.assertEqual(quota.codex_status(snapshot, NOW), {
            "reset": NOW + 7200, "left": 52.5, "session_reset": NOW + 3600, "session_left": 20})
        self.assertIsNone(quota.codex(snapshot, NOW))

    @patch.object(quota, "read_codex")
    def test_status_is_codex_only_and_silent(self, read):
        def diagnostic():
            print("private diagnostics", file=sys.stderr)
            print("private response")
            return codex(weekly=10, short=5)

        read.side_effect = diagnostic
        with patch("sys.stdout", new_callable=io.StringIO) as out, \
                patch("sys.stderr", new_callable=io.StringIO) as err, \
                patch.object(quota, "read_gemini") as gemini:
            self.assertEqual(quota.status(), dict(reset=NOW + 3600, left=10,
                                                   session_reset=NOW + 3600, session_left=5))
            read.side_effect = RuntimeError("private failure")
            with self.assertRaisesRegex(ValueError, "^unavailable quota$"):
                quota.status()
            gemini.assert_not_called()
            self.assertEqual(out.getvalue() + err.getvalue(), "")

    @patch.object(quota, "read_codex")
    def test_status_rejects_long_or_backwards_probe(self, read):
        read.return_value = codex()
        for elapsed in (-1, 46):
            with patch.object(quota.time, "time", side_effect=[NOW, NOW + elapsed]):
                with self.assertRaises(ValueError):
                    quota.status()

    def test_explicit_weekly(self):
        for plan in ("pro", "pro_lite", "ProLite"):
            for seconds in (3000, 36000):
                self.assertEqual(quota.codex(codex(plan, seconds), NOW), NOW + seconds)
        for doc in (codex(reset=2999), codex(reset=36001), codex(weekly=20), codex(weekly=19.9),
                    codex(short=20), codex(short=19.9)):
            self.assertIsNone(quota.codex(doc, NOW))
        self.assertEqual(quota.codex(codex("plus", weekly=21, short=21), NOW), NOW + 3600)

    def test_only_the_weekly_reset_opens_a_work_window(self):
        self.assertIsNone(quota.codex(codex(reset=86400, short=100), NOW))
        self.assertIsNone(quota.codex(codex(reset=604800, weekly=100), NOW))
        self.assertEqual(quota.codex(codex(reset=36000, weekly=100), NOW), NOW + 36000)

    def test_gemini_reserve_for_both_buckets(self):
        for i in (0, 1):
            doc = google()
            doc["groups"][0]["buckets"][i]["remaining_fraction"] = 0.20
            self.assertIsNone(quota.gemini(doc, NOW))

    @patch.object(quota, "read_codex")
    def test_invalid_snapshots(self, read):
        for doc in (None, codex("plus"), codex("unknown", short=30), codex(reset=-1),
                    codex(reset=700000), codex(weekly=float("nan"))):
            read.return_value = doc
            with self.assertRaises(ValueError):
                quota.usage("codex")
            with self.assertRaises(ValueError):
                quota.status()
        for field, value in (("source", "cache"), ("provider", "other"), ("fetched_at", stamp(-301)),
                             ("fetched_at", stamp(1)), ("unavailable_reason", "offline"), ("windows", [])):
            doc = codex()
            setattr(doc, field, value)
            read.return_value = doc
            with self.assertRaises(ValueError):
                quota.usage("codex")
            with self.assertRaises(ValueError):
                quota.status()

    @patch.object(quota, "read_codex")
    def test_refuse_ambiguous_raw(self, read):
        for edit in (lambda r: r.update(additional_rate_limits=[{}]),
                     lambda r: r["rate_limit"].update(allowed=False),
                     lambda r: r["rate_limit"].update(limit_reached=True),
                     lambda r: r["rate_limit"].pop("secondary_window"),
                     lambda r: r["rate_limit"].update(secondary_window={}),
                     lambda r: r["rate_limit"]["primary_window"].pop("limit_window_seconds"),
                     lambda r: r["rate_limit"]["primary_window"].update(limit_window_seconds=123),
                     lambda r: r["rate_limit"]["primary_window"].update(reset_after_seconds=4),
                     lambda r: r["rate_limit"]["primary_window"].update(used_percent=True)):
            read.return_value = codex(weekly=3)
            edit(read.return_value.raw)
            with self.assertRaises(ValueError):
                quota.usage("codex")
            with self.assertRaises(ValueError):
                quota.status()

    def test_no_refresh_or_endpoint_fallback(self):
        helper = Mock()
        helper.resolve_codex_runtime_credentials.return_value = dict(
            source="credential_pool", base_url=quota.BASE, api_key="fixture")
        helper._fetch_codex_account_usage_read_only.return_value = codex()
        with patch.dict(sys.modules, {"agent.account_usage": helper}):
            self.assertEqual(quota.usage("codex"), NOW + 3600)
            helper.resolve_codex_runtime_credentials.assert_called_once_with(read_only=True)
            helper.resolve_codex_runtime_credentials.return_value["base_url"] = "https://other.invalid"
            with self.assertRaises(ValueError):
                quota.usage("codex")
            helper._fetch_codex_account_usage_read_only.assert_called_once_with(
                base_url=quota.BASE, api_key="fixture")

    @patch.object(quota.subprocess, "run")
    def test_automated_login_prohibited(self, run):
        run.side_effect = subprocess.CalledProcessError(1, ["agy"])
        with self.assertRaises(ValueError):
            quota.usage("gemini")
        self.assertEqual(run.call_args.args[0], ["agy", "login", "--status"])
        os.environ["GOOGLE_API_KEY"] = "fixture"
        with self.assertRaises(ValueError):
            quota.usage("gemini")
        run.assert_called_once()

    @patch.object(quota.subprocess, "run")
    def test_gemini(self, run):
        doc = google()
        run.return_value.stdout = json.dumps(dict(status="SUCCESS", command=dict(name="usage", data=doc)))
        self.assertEqual(quota.usage("gemini"), NOW + 4000)
        self.assertEqual(run.call_args.args[0], ["agy", "usage", "--json"])
        doc["groups"][0]["buckets"].pop()
        run.return_value.stdout = json.dumps(doc)
        with self.assertRaises(ValueError):
            quota.usage("gemini")
        with self.assertRaises(ValueError):
            quota.usage("other")


if __name__ == "__main__":
    unittest.main()
