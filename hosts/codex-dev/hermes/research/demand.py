"""Owner-initiated Codex research. Only the existing Hermes Routine can run a card."""
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
import fcntl
import json
import os
import sys
import tempfile
import time
from uuid import uuid4
from zoneinfo import ZoneInfo

import burn
import quota

DURATION = 6 * 3600
MAX_CARDS = DURATION // burn.INTERVAL
HELP = "Use /research-burn status, /research-burn start [1-24] or /research-burn stop."
ZONE = ZoneInfo("Europe/Amsterdam")


def path():
    return burn.STATE / "on-demand.json"


def read():
    p = path()
    if p.is_symlink():
        raise ValueError("Unexpected on-demand state")
    if not p.exists():
        return {}
    if not p.is_file() or p.stat().st_nlink != 1:
        raise ValueError("Unexpected on-demand state")
    return json.loads(p.read_text())


@contextmanager
def update():
    # Keep this lock separate from the model-run lock. Stop must be available
    # throughout inference. No provider calls while holding this lock.
    with (burn.STATE / ".on-demand.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = read()
        old = state.copy()
        yield state
        if state != old:
            with tempfile.NamedTemporaryFile(mode="w", dir=burn.STATE, delete=False) as out:
                json.dump(state, out)
                out.flush()
                os.fsync(out.fileno())
            os.replace(out.name, path())


def clock(epoch):
    return datetime.fromtimestamp(epoch, ZONE).strftime("%d %b %H:%M %Z")


def report(state):
    if not state:
        return "On-demand research is idle."
    if state["reason"]:
        message = ("Stopped. " if state["running"] else "Idle. ") + state["reason"]
    else:
        message = "On-demand research active until " + clock(state["expires"]) + "."
    progress = f" {state['started']}/{state['limit']} cards started."
    if state["running"]:
        progress += " One card is still in flight or was interrupted. Wait before resetting."
    return message + progress


def stop(reason, request=None):
    if not path().exists():
        return report({})
    with update() as state:
        if state and (request is None or request == state["id"]) and not state["reason"]:
            state["reason"] = reason
        return report(state)


def check(balance, state=None):
    if not burn.opted_in("codex"):
        return "Codex included-only consent is off."
    if state and (state["reset"] != balance["reset"] or balance["left"] > state["left"]):
        return "The weekly allowance changed or refreshed."
    if state and time.time() >= state["expires"]:
        return "The request expired."
    if balance["reset"] - time.time() <= quota.LATEST:
        return "The weekly reset is too close."
    if any(n is not None and n <= quota.RESERVE_PERCENT
           for n in (balance["left"], balance["session_left"])):
        return "The 20% reserve was reached."
    return ""


def active():
    state = read()
    if not state or state["reason"]:
        return None
    if time.time() >= state["expires"]:
        stop("The request expired.", state["id"])
        return None
    return state


def refresh(state, balance=None):
    try:
        if balance is None:
            balance = burn.balance()
        reason = check(balance, state)
    except Exception:
        reason = "The Codex quota could not be verified."
    with update() as live:
        if live["id"] != state["id"] or live["reason"]:
            return None
        if reason:
            live["reason"] = reason
            return None
        live["left"] = min(live["left"], balance["left"])
        return live


def ready(state):
    return (not state["reason"] and not state["running"] and time.time() < state["expires"]
            and state["started"] < state["limit"]
            and time.time() - state["last"] >= burn.INTERVAL)


def available(state):
    if not ready(state) or not refresh(state):
        return None
    return ManualGrant(state["id"], state["started"] + 1)


@dataclass(frozen=True)
class ManualGrant:
    request: str
    slot: int
    route = "codex"

    def matches(self, state):
        return (state and state["id"] == self.request and state["started"] + 1 == self.slot
                and ready(state))

    def recheck(self):
        state = active()
        if not self.matches(state) or not refresh(state) or not burn.capacity():
            raise ValueError("On-demand research stopped or headroom changed")

    def write(self, extension):
        with update() as state:
            if extension != "claim" or not self.matches(state) or not burn.opted_in(self.route):
                raise ValueError("On-demand claim changed")
            state.update(started=self.slot, last=time.time(), running=True)

    def complete(self, success):
        state = read()
        if not state or self.request != state["id"]:
            return
        reason = "The last research check failed."
        try:
            if success:
                reason = "Card limit reached." if self.slot >= state["limit"] else ""
                if not reason:
                    from . import board
                    if not board.peek():
                        reason = "No eligible Ready cards remain."
            refresh(state)
        finally:
            with update() as live:
                if live["id"] == self.request:
                    live["running"] = False
                    live["reason"] = live["reason"] or reason


def start(limit):
    from cron.jobs import get_job
    from . import board, direction, enroll

    job = get_job(enroll.bindings()[enroll.SPARE])
    if not job or not job.get("enabled") or job.get("state") != "scheduled" or job.get("paused_at"):
        return "Enable the Spare research Routine first."
    if not direction.read(True):
        return "Both Researcher Goals must be active."
    if not board.peek():
        return "Add a Ready question on the Research board first."
    if state := active():
        return report(state)  # Retries never extend a request.
    balance = burn.balance()
    if reason := check(balance):
        return "Cannot start. " + reason
    now = time.time()
    with update() as state:
        if state and not state["reason"]:
            return report(state)
        previous = state.get("last", 0)
        state.clear()
        state.update(id=uuid4().hex, reset=balance["reset"], left=balance["left"],
                     expires=min(now + DURATION, balance["reset"] - quota.LATEST),
                     limit=limit, started=0, last=previous, running=False, reason="")
        return (report(state) + " Codex only. Next Routine check " +
                clock(datetime.fromisoformat(job["next_run_at"]).timestamp()) +
                ". Use /research-burn stop before a saved reset.")


def command(args):
    if args == ["stop"]:
        return stop("Stopped by owner.") + " Automatic pre-reset research is independent."
    if not args or args == ["status"]:
        state = read()
        try:
            balance = burn.balance()
        except Exception:
            return report(state) + " Codex usage unavailable. Check Settings → Usage."
        text = f"Codex weekly {balance['left']:g}% left. Reset {clock(balance['reset'])}."
        if balance["session_left"] is not None:
            text += f" Five-hour {balance['session_left']:g}% left. Reset {clock(balance['session_reset'])}."
        if state and not state["reason"]:
            refresh(state, balance)
            state = read()
        text += " " + report(state)
        return text + " Check saved resets in Codex Settings → Usage."
    if args == ["start"] or (len(args) == 2 and args[0] == "start" and
                             args[1] in {str(n) for n in range(1, MAX_CARDS + 1)}):
        try:
            with burn.lock():
                return start(int(args[1]) if len(args) == 2 else MAX_CARDS)
        except BlockingIOError:
            return "A check is already running. Use /research-burn status."
    return HELP


if __name__ == "__main__":
    os.umask(0o077)
    try:
        print(command(sys.argv[1:]))
    except Exception:
        print("Control unavailable. Check the Researcher Routine and Codex login, then check status.")
