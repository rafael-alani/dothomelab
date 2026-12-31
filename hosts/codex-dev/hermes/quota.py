"""Read-only quota gates for VM116. Never refresh, consume credits, or try a fallback."""
import contextlib
import datetime as dt
import json
import math
import os
import re
import subprocess
import time

BASE = "https://chatgpt.com/backend-api/codex"
WEEK = 7 * 86400
SESSION = 5 * 3600
EARLIEST = 10 * 3600  # seconds remaining before the weekly reset
LATEST = 50 * 60
RESERVE_PERCENT = 20


def require(condition):
    if not condition:
        raise ValueError("unavailable quota")


def seconds(date):
    if isinstance(date, str):
        date = dt.datetime.fromisoformat(date.replace("Z", "+00:00"))
    require(isinstance(date, dt.datetime) and date.utcoffset() is not None)
    return date.timestamp()


def number(value, maximum):
    require(type(value) in (float, int) and math.isfinite(value) and 0 <= value <= maximum)
    return value


def _readings(windows, now, weekly_only=False):
    limits = {}
    for duration, remaining, reset in windows:
        require(duration in (WEEK, SESSION) and duration not in limits)
        require(0 < reset - now <= duration)
        limits[duration] = (remaining, reset)
    require(set(limits) == {WEEK, SESSION} or (weekly_only and set(limits) == {WEEK}))
    left, reset = limits[WEEK]
    session_left, session_reset = limits.get(SESSION, (None, None))
    return dict(reset=reset, left=left, session_reset=session_reset, session_left=session_left)


def decision(readings, now):
    short = readings["session_left"]
    if readings["left"] <= RESERVE_PERCENT or (short is not None and short <= RESERVE_PERCENT):
        return "reserve"
    remaining = readings["reset"] - now
    if remaining < LATEST:
        return "too_late"
    return "too_early" if remaining > EARLIEST else "eligible"


def _eligible(readings, now):
    return int(readings["reset"]) if decision(readings, now) == "eligible" else None


def gate(windows, now, weekly_only=False):
    return _eligible(_readings(windows, now, weekly_only), now)


def plan(value):
    require(isinstance(value, str))
    return re.sub(r"[ _-]", "", value.lower())


def codex_status(snapshot, now):
    """Validated weekly and optional session readings, independent of work eligibility."""
    require(snapshot.provider == "openai-codex" and snapshot.source == "usage_api"
            and not snapshot.unavailable_reason and 0 <= now - seconds(snapshot.fetched_at) <= 300)
    raw = snapshot.raw
    name = plan(raw["plan_type"])
    require(name == plan(snapshot.plan) and name in {
        "prolite", "pro", "plus", "team", "business", "enterprise", "edu", "go", "free"})
    require(raw.get("additional_rate_limits") in (None, [])
            and raw.get("code_review_rate_limit") is None
            and raw.get("rate_limit_reached_type") is None)
    if raw.get("spend_control") is not None:
        require(raw["spend_control"]["reached"] is False)
    limit = raw["rate_limit"]
    require(limit["allowed"] is True and limit["limit_reached"] is False)
    require(set(limit) == {"allowed", "limit_reached", "primary_window", "secondary_window"})
    windows = []
    for field in ("primary_window", "secondary_window"):
        window = limit[field]
        if field == "secondary_window" and window is None:
            continue
        duration = window["limit_window_seconds"]
        reset = window["reset_at"]
        require(type(duration) is int and type(reset) is int and duration in (WEEK, SESSION))
        after = window["reset_after_seconds"]
        require(type(after) is int and 0 <= after <= duration
                and abs(reset - seconds(snapshot.fetched_at) - after) <= 60)
        used = number(window["used_percent"], 100)
        windows.append((duration, 100 - used, reset))
    # Refuse positional labels synthesized from absent or unknown window lengths.
    require(len(windows) == len(snapshot.windows))
    for (duration, left, reset), normalized in zip(windows, snapshot.windows):
        require(normalized.label == ("Weekly" if duration == WEEK else "Session")
                and normalized.scope == "account" and seconds(normalized.reset_at) == reset
                and 100 - number(normalized.used_percent, 100) == left)
    return _readings(windows, now, name in {"prolite", "pro"})


def codex(snapshot, now):
    return _eligible(codex_status(snapshot, now), now)


def gemini(doc, now):
    if "command" in doc or "status" in doc:
        require(doc["status"] == "SUCCESS" and doc["command"]["name"] == "usage")
        doc = doc["command"]["data"]
    if "fetched_at" in doc:
        require(0 <= now - seconds(doc["fetched_at"]) <= 300)
    groups = [g for g in doc["groups"] if "gemini" in g["name"].lower()]
    require(len(groups) == 1 and groups[0]["name"].lower() == "gemini models"
            and groups[0].get("disabled", False) is False)
    windows = []
    for bucket in groups[0]["buckets"]:
        require(bucket.get("disabled", False) is False)
        duration = {"gemini-weekly": WEEK, "gemini-5h": SESSION}[bucket["id"]]
        windows.append((duration, number(bucket["remaining_fraction"], 1) * 100,
                        seconds(bucket["reset_time"])))
    return gate(windows, now)


def read_codex():
    from agent.account_usage import (_fetch_codex_account_usage_read_only,
                                     resolve_codex_runtime_credentials)

    # The helper's implicit credential resolver can refresh even in read-only mode.
    creds = resolve_codex_runtime_credentials(read_only=True)
    require(creds["base_url"].rstrip("/") == BASE
            and creds["source"] in ("hermes-auth-store", "credential_pool")
            and isinstance(creds["api_key"], str) and creds["api_key"].strip())
    return _fetch_codex_account_usage_read_only(base_url=BASE, api_key=creds["api_key"])


def read_gemini():
    require(not any(os.environ.get(key) for key in ("GEMINI_API_KEY", "GOOGLE_API_KEY",
                                                    "GOOGLE_APPLICATION_CREDENTIALS")))
    options = dict(stdin=subprocess.DEVNULL, capture_output=True, check=True,
                   env={**os.environ, "AGY_CLI_DISABLE_AUTO_UPDATE": "true", "BROWSER": "/bin/false"})
    # This pinned CLI defines exit code zero as signed in. No login or model request.
    subprocess.run(["agy", "login", "--status"], timeout=10, **options)
    result = subprocess.run(["agy", "usage", "--json"], timeout=30, **options)
    return json.loads(result.stdout)


def _probe(read, evaluate, max_age):
    try:
        start = time.time()
        with open(os.devnull, "w") as sink:
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                snapshot = read()
        now = time.time()
        require(0 <= now - start <= max_age)
        return evaluate(snapshot, now)
    except Exception:
        # Never pass provider diagnostics, response bodies or authentication errors upstream.
        raise ValueError("unavailable quota") from None


def status():
    """Only for the isolated CLI probe. Its caller also bounds the subprocess lifetime."""
    return _probe(read_codex, codex_status, 45)


def usage(route):
    """Eligible weekly reset epoch, None for valid but ineligible, ValueError otherwise."""
    require(route in ("codex", "gemini"))
    if route == "codex":
        return _probe(read_codex, codex, 300)
    return _probe(read_gemini, gemini, 300)
