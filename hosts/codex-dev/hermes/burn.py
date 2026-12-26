#!/usr/bin/env python3
"""Spare research admission. Only a native Routine can dispatch work."""
from dataclasses import dataclass
import fcntl
import json
import math
import os
from pathlib import Path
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
    return json.loads(_probe("--balance").stdout)


def usage(route):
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
            reset = usage(self.route)
            if success and reset in (None, self.reset) and opted_in(self.route):
                self.write("verified")
        except (OSError, ValueError, subprocess.SubprocessError):
            pass


def next_grant(route, reset):
    # Existing numbered claims and legacy capacity-report claims survive upgrades.
    if (STATE / f"{route}-{reset}.claim").exists():
        return None
    for slot in range(1, MAX_STARTS + 1):
        grant = Grant(reset, route, slot)
        claim = grant.path("claim")
        if claim.is_symlink():
            return None
        if not claim.exists():
            return grant
        verified = grant.path("verified")
        if (not claim.is_file() or not verified.is_file() or verified.is_symlink()
                or not verified.read_text().strip().isdigit()
                or time.time() - claim.stat().st_mtime < INTERVAL):
            return None
    return None


def available():
    try:
        if not capacity():
            return None
    except (OSError, KeyError, TypeError, ValueError, OverflowError):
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
            if reset and (grant := next_grant(route, reset)):
                grants.append(grant)
        except (OSError, ValueError, subprocess.SubprocessError):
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
