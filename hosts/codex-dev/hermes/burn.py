#!/usr/bin/env python3
"""Spare research admission. Only a native Routine can dispatch work."""
from dataclasses import dataclass
import fcntl
import json
import math
import os
from pathlib import Path
import stat
import subprocess
import sys
import time

import quota

INTERVAL = 15 * 60
# Even repeated manual triggers cannot start more jobs than fit in the window.
MAX_STARTS = 1 + (quota.EARLIEST - quota.LATEST) // INTERVAL

HEADROOM = Path("/run/hermes/headroom.json")
STATE = Path("/opt/data/burn")
ROUTES = ("codex", "gemini")
WINDOW_OWNER = 0


def record(decision, route=None, reading=None):
    """Keep a bounded history of gate decisions. Never log provider diagnostics."""
    event = dict(at=int(time.time()), decision=decision, route=route)
    if reading:
        event.update({k: reading[k] for k in ("reset", "left", "session_left")})
    path = STATE / "automatic.jsonl"
    try:
        if path.is_symlink():
            return
        if path.is_file() and path.stat().st_size >= 256 * 1024:
            path.replace(STATE / "automatic.previous.jsonl")
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK
        with os.fdopen(os.open(path, flags, 0o600), "a") as out:
            info = os.fstat(out.fileno())
            if stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                out.write(json.dumps(event, allow_nan=False) + "\n")
    except OSError:
        pass  # Diagnostics cannot change admission or verification.


def first_window(reset, now):
    """VM root may move just slot 1 earlier for one scheduled acceptance check."""
    path = HEADROOM.with_name("codex-first-window")
    try:
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
            info = os.fstat(f.fileno())
            return (stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= 32
                    and info.st_uid == WINDOW_OWNER and not info.st_mode & 0o022
                    and 0 <= now - info.st_mtime < INTERVAL
                    and f.read(32).strip() == str(reset).encode()
                    and next_grant("codex", reset) == Grant(reset, "codex", 1))
    except OSError:
        return False


def capacity():
    with HEADROOM.open() as stream:
        if not 0 <= time.time() - os.fstat(stream.fileno()).st_mtime <= 300:
            return False
        metrics = json.load(stream)
    floors = dict(host_free_gib=16, ssd_free_gib=90, vm_free_gib=2)
    return metrics["busy"] is False and all(
        type(metrics[k]) in (int, float) and math.isfinite(metrics[k]) and metrics[k] >= v
        for k, v in floors.items())


def opted_in(route):
    flag = STATE / f"{route}.included"
    return flag.is_file() and not flag.is_symlink() and flag.read_text().strip() == "included-only"


def _probe(*args):
    # Isolate the root subscription store, CLI diagnostics and output redirections
    # from the gateway's concurrent named-profile threads.
    return subprocess.run([sys.executable, "-B", __file__, *args],
                       env=dict(os.environ, HOME="/opt/data", HERMES_HOME="/opt/data",
                                PYTHONPATH="/opt/hermes"), stdin=subprocess.DEVNULL,
                       capture_output=True, timeout=50, check=True)


def balance():
    reading = json.loads(_probe("--balance").stdout)
    quota.require(isinstance(reading, dict)
                  and set(reading) == {"reset", "left", "session_reset", "session_left"}
                  and type(reading["reset"]) is int and 0 < reading["reset"] - time.time() <= quota.WEEK)
    quota.number(reading["left"], 100)
    if reading["session_left"] is not None:
        quota.number(reading["session_left"], 100)
        quota.require(type(reading["session_reset"]) is int
                      and 0 < reading["session_reset"] - time.time() <= quota.SESSION)
    else:
        quota.require(reading["session_reset"] is None)
    return reading


def usage(route, *, verify=False):
    if route == "codex":
        reading = balance()  # The isolated probe already validated the raw API windows.
        now = time.time()
        reset = reading["reset"]
        if verify:
            record("postcheck", route, reading)
            return reset  # Compare even when out of window or below the reserve.
        reason = quota.decision(reading, now)
        if reason == "too_early" and first_window(reset, now):
            reason = "first_window"
        record(reason, route, reading)
        return reset if reason in ("eligible", "first_window") else None
    reset = int(_probe("--probe", route).stdout)
    if reset == 0:  # Valid reading, currently outside the time or reserve limits.
        return None
    if not quota.LATEST <= reset - time.time() <= quota.EARLIEST:
        raise ValueError("Invalid or expired reset")
    return reset


@dataclass(frozen=True, order=True)
class Grant:
    reset: int
    route: str
    slot: int

    def path(self, extension):
        return STATE / f"{self.route}-{self.reset}-{self.slot}.{extension}"

    def write(self, extension):
        with self.path(extension).open("x") as stream:
            stream.write(str(int(time.time())))
            stream.flush()
            os.fsync(stream.fileno())

    def recheck(self):
        if not opted_in(self.route) or usage(self.route) != self.reset or not capacity():
            raise ValueError("Spare capacity changed")

    def complete(self, success):
        # A valid reading below the reserve pauses work until a later fresh
        # reading passes (e.g. after a five-hour reset). An unknown reading
        # or interrupted job leaves the claim unverified, blocking this reset.
        try:
            reset = usage(self.route, verify=True)
            same = reset == self.reset or (self.route == "gemini" and reset is None)
            if success and same and opted_in(self.route):
                self.write("verified")
                record("verified", self.route)
                return
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
        record("unverified", self.route)


def next_grant(route, reset):
    # Existing numbered claims and legacy capacity-report claims survive upgrades.
    legacy = STATE / f"{route}-{reset}.claim"
    if legacy.exists() or legacy.is_symlink():
        return None
    for slot in range(1, MAX_STARTS + 1):
        grant = Grant(reset, route, slot)
        claim = grant.path("claim")
        if claim.is_symlink():
            return None
        verified = grant.path("verified")
        if not claim.exists():
            return None if verified.exists() or verified.is_symlink() else grant
        if (not claim.is_file() or not verified.is_file() or verified.is_symlink()
                or not verified.read_text().strip().isdigit()
                or time.time() - claim.stat().st_mtime < INTERVAL):
            return None
    return None


def available():
    try:
        if not capacity():
            record("capacity")
            return None
    except (OSError, KeyError, TypeError, ValueError, OverflowError):
        record("capacity")
        return None
    from research import demand
    if request := demand.active():
        return demand.available(request)  # Explicit requests never route to Gemini.
    grants = []
    for route in ROUTES:
        try:
            if not opted_in(route):
                continue
            reset = usage(route)
            if reset:
                grant = next_grant(route, reset)
                if grant:
                    grants.append(grant)
                else:
                    record("ledger_blocked", route)
        except (OSError, ValueError, subprocess.SubprocessError):
            record("unavailable", route)
            continue
    return min(grants, default=None)


def lock():
    handle = (STATE / ".lock").open("a")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        raise
    return handle


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--probe" and sys.argv[2] in ROUTES:
        try:
            print(quota.usage(sys.argv[2]) or 0)
        except ValueError:
            sys.exit(1)
    elif sys.argv[1:] == ["--balance"]:
        try:
            print(json.dumps(quota.status(), allow_nan=False))
        except ValueError:
            sys.exit(1)
    elif len(sys.argv) == 1:
        print("eligible" if available() else "skip")
    else:
        sys.exit("Work runs only through the Spare research Routine")
