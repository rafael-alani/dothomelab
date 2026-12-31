"""Offline admission, consent and reset accounting. Provider parsing lives in test_quota."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import burn

NOW = 1_798_000_000
RESET = NOW + 7200
FIRST = burn.Grant(RESET, "codex", 1)


def snapshot(reset=RESET, left=80, short=None):
    return json.dumps(dict(reset=reset, left=left, session_left=short,
                           session_reset=NOW + 100 if short is not None else None)).encode()


class BurnTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        for ctx in (patch.object(burn, "STATE", home),
                    patch.object(burn, "HEADROOM", home / "headroom.json"),
                    patch.object(burn.time, "time", return_value=NOW),
                    patch.dict(os.environ, {}, clear=True)):
            ctx.start()
            self.addCleanup(ctx.stop)
        # Exercise the actual probe boundary without running any providers.
        command = patch.object(burn.subprocess, "run")
        self.probe = command.start()
        self.addCleanup(command.stop)
        self.probe.return_value.stdout = snapshot()
        self.metrics = dict(host_free_gib=16, vm_free_gib=2, ssd_free_gib=90, busy=False)
        self.headroom()

    def headroom(self, age=0, **changes):
        burn.HEADROOM.write_text(json.dumps({**self.metrics, **changes}))
        os.utime(burn.HEADROOM, (NOW - age, NOW - age))

    def consent(self, route="codex", value="included-only"):
        (burn.STATE / f"{route}.included").write_text(value + "\n")

    def test_scheduled_first_slot_uses_real_limits_and_existing_ledger(self):
        self.consent()
        reset = NOW + 6 * 86400
        marker = burn.HEADROOM.with_name("codex-first-window")
        status = dict(reset=reset, left=96, session_left=None, session_reset=None)
        with patch.object(burn, "balance", return_value=status):
            self.assertIsNone(burn.available())
            marker.write_text(str(reset))
            marker.chmod(0o644)
            os.utime(marker, (NOW, NOW))
            with patch.object(burn, "WINDOW_OWNER", marker.stat().st_uid):
                grant = burn.available()
                self.assertEqual(grant, burn.Grant(reset, "codex", 1))
                self.assertFalse(grant.path("claim").exists())
                for key in ("left", "session_left"):
                    with patch.dict(status, {key: 20}), self.assertRaises(ValueError):
                        grant.recheck()
                with patch.dict(status, reset=reset + 60), self.assertRaises(ValueError):
                    grant.recheck()
                grant.recheck()
                grant.write("claim")
                os.utime(grant.path("claim"), (NOW - 901, NOW - 901))
                grant.complete(True)
                self.assertTrue(grant.path("verified").is_file())
                self.assertIsNone(burn.available())
                later = reset - 36000
                with patch.object(burn.time, "time", return_value=later):
                    os.utime(burn.HEADROOM, (later, later))
                    self.assertEqual(burn.available(), burn.Grant(reset, "codex", 2))
        self.assertFalse((burn.STATE / "on-demand.json").exists())

    def test_first_window_is_short_lived_and_trusted(self):
        self.consent()
        reset = NOW + 6 * 86400
        marker = burn.HEADROOM.with_name("codex-first-window")
        marker.write_text(str(reset))
        uid = marker.stat().st_uid
        status = dict(reset=reset, left=96, session_left=None, session_reset=None)
        with patch.object(burn, "balance", return_value=status):
            for mode, owner, age in ((0o666, uid, 0), (0o644, uid + 1, 0),
                                     (0o644, uid, -1), (0o644, uid, 901)):
                marker.chmod(mode)
                os.utime(marker, (NOW - age, NOW - age))
                with patch.object(burn, "WINDOW_OWNER", owner):
                    self.assertIsNone(burn.available())
            target = marker.rename(marker.with_suffix(".other"))
            os.utime(target, (NOW, NOW))
            marker.symlink_to(target)
            with patch.object(burn, "WINDOW_OWNER", uid):
                self.assertIsNone(burn.available())
                marker.unlink()
                marker.write_text(str(reset).ljust(32) + "trailing")
                os.utime(marker, (NOW, NOW))
                self.assertIsNone(burn.available())

    def test_orphan_verification_cannot_authorize_work(self):
        self.consent()
        receipt = FIRST.path("verified")
        FIRST.write("verified")
        self.assertIsNone(burn.available())
        receipt.unlink()
        receipt.symlink_to(FIRST.path("claim"))
        self.assertIsNone(burn.available())

    def test_ineligible_new_reset_never_verifies_previous_work(self):
        self.consent()
        FIRST.write("claim")
        self.probe.return_value.stdout = snapshot(RESET + 6 * 86400, left=10)
        FIRST.complete(True)
        self.assertFalse(FIRST.path("verified").exists())

    def test_gate_records_timing_reserve_probe_and_capacity_skips(self):
        self.consent()
        with patch.object(burn, "balance", return_value=dict(
                reset=NOW + 86400, left=80, session_left=None, session_reset=None)):
            self.assertIsNone(burn.available())
        with patch.object(burn, "balance", return_value=dict(
                reset=RESET, left=20, session_left=None, session_reset=None)):
            self.assertIsNone(burn.available())
        with patch.object(burn, "balance", side_effect=ValueError("private diagnostic")):
            self.assertIsNone(burn.available())
        self.headroom(age=301)
        self.assertIsNone(burn.available())
        history = (burn.STATE / "automatic.jsonl").read_text()
        self.assertNotIn("private diagnostic", history)
        self.assertEqual([json.loads(line)["decision"] for line in history.splitlines()],
                         ["too_early", "reserve", "unavailable", "capacity"])

    def test_capacity_fails_closed(self):
        self.consent()
        for key, value in (("busy", True), ("busy", 0), ("host_free_gib", 15),
                           ("ssd_free_gib", 89), ("vm_free_gib", 1), ("vm_free_gib", "invalid"),
                           ("host_free_gib", None), ("ssd_free_gib", float("inf")),
                           ("host_free_gib", 10 ** 400),
                           ("vm_free_gib", float("nan")), ("vm_free_gib", True)):
            with self.subTest(key=key, value=value):
                self.headroom(**{key: value})
                self.assertIsNone(burn.available())
        for data in ("", "not-json", "null", "[]", '{"busy": false}'):
            burn.HEADROOM.write_text(data)
            os.utime(burn.HEADROOM, (NOW, NOW))
            self.assertIsNone(burn.available())
        with patch.object(burn, "HEADROOM", burn.STATE / "missing"):
            self.assertIsNone(burn.available())
        self.probe.assert_not_called()

    def test_capacity_age_and_floors(self):
        self.consent()
        for age in (-1, 301):
            self.headroom(age)
            self.assertIsNone(burn.available())
        self.probe.assert_not_called()
        self.headroom(300)
        self.assertEqual(burn.available(), FIRST)

    def test_terminal_consent_is_per_provider(self):
        os.environ["HERMES_BURN_CODEX_INCLUDED_ONLY"] = "1"
        self.assertIsNone(burn.available())
        self.consent(value="off")
        self.consent("gemini", "yes")
        self.assertIsNone(burn.available())
        self.probe.assert_not_called()
        self.consent("gemini")
        self.probe.return_value.stdout = str(RESET).encode()
        self.assertEqual(burn.available(), burn.Grant(RESET, "gemini", 1))
        self.probe.assert_called_once()
        self.assertEqual(self.probe.call_args.args[0][-2:], ["--probe", "gemini"])
        self.assertEqual(list(burn.STATE.glob("*.claim")), [])

    def test_symlink_cannot_grant_consent(self):
        other = burn.STATE / "other"
        other.write_text("included-only")
        (burn.STATE / "codex.included").symlink_to(other)
        self.assertIsNone(burn.available())
        self.probe.assert_not_called()

    def test_probe_isolation(self):
        os.environ.update(HOME="/other", HERMES_HOME="/other", PYTHONPATH="/other")
        self.assertEqual(burn.usage("codex"), RESET)
        command = self.probe.call_args.args[0]
        self.assertEqual(command[-1], "--balance")
        options = self.probe.call_args.kwargs
        self.assertEqual(options["env"]["HERMES_HOME"], "/opt/data")
        self.assertEqual(options["env"]["HOME"], "/opt/data")
        self.assertEqual(options["env"]["PYTHONPATH"], "/opt/hermes")
        self.assertEqual(options["stdin"], subprocess.DEVNULL)
        self.assertTrue(options["check"] and options["capture_output"])
        self.assertEqual(os.environ["HOME"], "/other")
        for value in (NOW + 2999, NOW + 36001):
            self.probe.return_value.stdout = snapshot(value)
            self.assertIsNone(burn.usage("codex"))
        for value in (-1, NOW + burn.quota.WEEK + 1):
            self.probe.return_value.stdout = snapshot(value)
            with self.assertRaises(ValueError):
                burn.usage("codex")
        for value in (NOW + 3000, NOW + 36000):
            self.probe.return_value.stdout = snapshot(value)
            self.assertEqual(burn.usage("codex"), value)

    def test_cli_cannot_dispatch_or_probe_other_routes(self):
        for args in (["--run"], ["--probe", "other"]):
            with patch("sys.argv", ["burn.py", *args]), self.assertRaises(SystemExit) as stopped:
                runpy.run_path(burn.__file__, run_name="__main__")
            self.assertTrue(stopped.exception.code)
        self.probe.assert_not_called()

    def test_unavailable_route_does_not_block_another(self):
        self.consent()
        self.consent("gemini")
        for first in (ValueError(), OSError(), subprocess.TimeoutExpired("probe", 50),
                      subprocess.CalledProcessError(1, ["probe"]), None, RESET + 100):
            with patch.object(burn, "usage", side_effect=[first, RESET]):
                self.assertEqual(burn.available(), burn.Grant(RESET, "gemini", 1))
        self.probe.return_value.stdout = b"unexpected quota output"
        self.assertIsNone(burn.available())

    def test_previous_single_slot_claim_blocks_this_reset(self):
        self.consent()
        (burn.STATE / f"codex-{RESET}.claim").touch()
        self.assertIsNone(burn.available())
        self.probe.return_value.stdout = snapshot(RESET + 100)
        self.assertEqual(burn.available(), burn.Grant(RESET + 100, "codex", 1))

    def test_all_starts_require_postcheck_and_fifteen_minutes(self):
        self.consent()
        self.assertEqual(burn.available(), FIRST)
        FIRST.write("claim")
        self.assertEqual(FIRST.path("claim").read_text(), str(NOW))
        with self.assertRaises(FileExistsError):
            FIRST.write("claim")
        claim = FIRST.path("claim")
        os.utime(claim, (NOW - 900, NOW - 900))
        self.assertIsNone(burn.available())  # interrupted before post-check
        FIRST.complete(True)
        self.assertTrue(FIRST.path("verified").is_file())
        os.utime(claim, (NOW - 899, NOW - 899))
        self.assertIsNone(burn.available())
        os.utime(claim, (NOW - 900, NOW - 900))
        second = burn.Grant(RESET, "codex", 2)
        self.assertEqual(burn.available(), second)
        second.write("claim")
        second.complete(True)
        self.assertIsNone(burn.available())
        os.utime(second.path("claim"), (NOW - 900, NOW - 900))
        self.assertEqual(burn.available(), burn.Grant(RESET, "codex", 3))

    def test_full_window_and_next_week(self):
        self.consent()
        # Constant surplus can advance the whole queue. A new weekly period
        # gets a fresh sequence even with last week's claims still on disk.
        reset = NOW + 36000
        self.probe.return_value.stdout = snapshot(reset)
        for slot in range(1, 38):
            now = NOW + (slot - 1) * 900
            with patch.object(burn.time, "time", return_value=now):
                os.utime(burn.HEADROOM, (now, now))
                grant = burn.available()
                self.assertEqual(grant, burn.Grant(reset, "codex", slot))
                grant.recheck()
                grant.write("claim")
                os.utime(grant.path("claim"), (now, now))
                grant.complete(True)
                self.assertIsNone(burn.available())
        self.assertIsNone(burn.next_grant("codex", reset))
        next_week = NOW + 7 * 86400
        self.probe.return_value.stdout = snapshot(reset + 7 * 86400)
        with patch.object(burn.time, "time", return_value=next_week):
            os.utime(burn.HEADROOM, (next_week, next_week))
            self.assertEqual(burn.available(), burn.Grant(reset + 7 * 86400, "codex", 1))

    def test_consume_until_weekly_reserve(self):
        self.consent()
        # A simulated ten-point cost per completed card should allow eight
        # starts from a full weekly allowance. No more once we hit 20%.
        left = 100
        reset = NOW + 18000

        def read_limits(*args, **kwargs):
            return subprocess.CompletedProcess([], 0, stdout=snapshot(reset, left))

        self.probe.side_effect = read_limits
        for slot in range(1, 10):
            now = NOW + (slot - 1) * 900
            with patch.object(burn.time, "time", return_value=now):
                os.utime(burn.HEADROOM, (now, now))
                grant = burn.available()
                if slot == 9:
                    self.assertEqual(left, 20)
                    self.assertIsNone(grant)
                    break
                self.assertEqual(grant.slot, slot)
                grant.recheck()
                grant.write("claim")
                os.utime(grant.path("claim"), (now, now))
                left -= 10
                grant.complete(True)

    def test_short_limit_recovers_only_after_fresh_eligible_read(self):
        self.consent()
        FIRST.write("claim")
        os.utime(FIRST.path("claim"), (NOW - 900, NOW - 900))
        self.probe.return_value.stdout = snapshot(short=20)
        FIRST.complete(True)
        self.assertIsNone(burn.available())
        self.probe.return_value.stdout = snapshot()
        self.assertEqual(burn.available(), burn.Grant(RESET, "codex", 2))

    def test_require_complete_regular_verification(self):
        self.consent()
        FIRST.write("claim")
        os.utime(FIRST.path("claim"), (NOW - 900, NOW - 900))
        target = FIRST.path("verified")
        target.symlink_to(FIRST.path("claim"))
        self.assertIsNone(burn.available())
        target.unlink()
        for value in ("", "  ", "not a verified timestamp", "1.5"):
            target.write_text(value)
            self.assertIsNone(burn.available())

    def test_failed_or_unknown_postcheck_closes_reset(self):
        self.consent()
        FIRST.write("claim")
        os.utime(FIRST.path("claim"), (NOW - 1000, NOW - 1000))
        for success, result in ((False, RESET), (True, RESET + 1),
                                (True, ValueError()), (True, OSError()),
                                (True, subprocess.TimeoutExpired("probe", 50))):
            with self.subTest(success=success, result=result):
                with patch.object(burn, "usage", side_effect=[result]):
                    FIRST.complete(success)
                self.assertFalse(FIRST.path("verified").exists())
                self.assertIsNone(burn.available())
        self.consent(value="off")
        FIRST.complete(True)
        self.consent()
        self.assertIsNone(burn.available())

    def test_recheck(self):
        self.consent()
        FIRST.recheck()
        for response in (None, RESET + 1):
            with patch.object(burn, "usage", return_value=response), self.assertRaises(ValueError):
                FIRST.recheck()
        self.headroom(busy=True)
        with self.assertRaises(ValueError):
            FIRST.recheck()
        self.headroom()
        self.consent(value="off")
        self.probe.reset_mock()
        with self.assertRaises(ValueError):
            FIRST.recheck()
        self.probe.assert_not_called()

    def test_exclusion(self):
        with burn.lock():
            with self.assertRaises(BlockingIOError):
                burn.lock()
        with burn.lock() as handle:
            self.assertFalse(handle.closed)


if __name__ == "__main__":
    unittest.main()
