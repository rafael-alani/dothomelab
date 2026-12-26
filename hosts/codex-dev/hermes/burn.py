#!/usr/bin/env python3
"""One private capacity report per eligible reset. Without --run only observe.

Call every 15 minutes with the Hermes Python interpreter. An external operator
must confirm one subscription login and disabled credit overages per route.
The prompt only receives validated aggregate numbers, never arbitrary text.
"""
import argparse
import contextlib
import datetime as dt
import fcntl
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

HEADROOM = Path("/run/hermes/headroom.json")
STATE = Path(os.environ.get("HERMES_HOME", "/opt/data")) / "burn"
USAGE = {"codex": ["hermes", "usage", "--provider", "openai-codex", "--json"],
         "gemini": ["agy", "usage", "--json"]}
ERRORS = (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError, StopIteration,
          subprocess.SubprocessError)


def require(ok):
    if not ok:
        raise ValueError("unavailable or unsafe")


def number(value):
    require(type(value) in (float, int) and math.isfinite(value) and value >= 0)
    return value


def epoch(value):
    date = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(date.tzinfo is not None)
    return date.timestamp()


def capacity():
    with HEADROOM.open() as stream:
        require(0 <= time.time() - os.fstat(stream.fileno()).st_mtime <= 300)
        metrics = json.load(stream)
    require(metrics["busy"] is False)
    fields = ("host_free_gib", "ssd_free_gib", "vm_free_gib", "workspace_gib",
              "previews", "staging_free_gib")
    data = {k: round(number(metrics[k]), 2) for k in fields if k in metrics}
    require(data["host_free_gib"] >= 16 and data["ssd_free_gib"] >= 90)
    if "vm_free_gib" not in data:
        line = next(s for s in Path("/proc/meminfo").read_text().splitlines()
                    if s.startswith("MemAvailable:"))
        data["vm_free_gib"] = round(int(line.split()[1]) / 1048576, 2)
    require(data["vm_free_gib"] >= 2)
    return data


def windows(route, doc, now):
    if route == "codex":
        require(doc["provider"] == "openai-codex" and doc["source"] == "usage_api"
                and not doc.get("unavailable_reason")
                and 0 <= now - epoch(doc["fetched_at"]) <= 300)
        for w in doc["windows"]:
            yield w["label"], 100 - number(w["used_percent"]), epoch(w["resets_at"])
    else:
        # agy usage --json returns a command envelope or a direct groups document.
        if "command" in doc:
            require(doc["status"] == "SUCCESS" and doc["command"]["name"] == "usage")
            doc = doc["command"]["data"]
        groups = [g for g in doc["groups"] if "gemini" in g["name"].lower()]
        require(len(groups) == 1 and groups[0]["name"].lower() == "gemini models")
        for w in groups[0]["buckets"]:
            require(not w.get("disabled"))
            name = {"gemini-weekly": "Weekly", "gemini-5h": "Session"}[w["id"]]
            yield name, number(w["remaining_fraction"]) * 100, epoch(w["reset_time"])


def eligible(route, doc, now):
    seen = {}
    for kind, left, reset in windows(route, doc, now):
        require(kind not in seen and 0 <= left <= 100 and reset > now)
        if left < (35 if kind == "Weekly" else 20):
            return None
        seen[kind] = reset
    require(set(seen) == {"Weekly", "Session"})
    reset = seen["Weekly"]
    return int(reset) if 50 * 60 <= reset - now <= 10 * 3600 else None


def usage(route):
    if route == "gemini":
        subprocess.run(["agy", "login", "--status"], stdin=subprocess.DEVNULL,
                       capture_output=True, check=True, timeout=10)
    result = subprocess.run(USAGE[route], stdin=subprocess.DEVNULL, capture_output=True,
                            check=True, timeout=30)
    return eligible(route, json.loads(result.stdout), time.time())


def codex_report(model, prompt):
    # Direct Hermes v1.1.1 provider client. No agent, tools or fallback chain.
    from agent.auxiliary_client import CodexAuxiliaryClient, resolve_provider_client
    client, selected = resolve_provider_client("openai-codex", model=model)
    require(isinstance(client, CodexAuxiliaryClient) and selected == model)
    with contextlib.closing(client):
        require(str(client.base_url).rstrip("/") == "https://chatgpt.com/backend-api/codex")
        response = client.chat.completions.create(
            model=model, messages=[{"role": "user", "content": prompt}], timeout=90)
        return response.choices[0].message.content


def report(route, model, metrics):
    prompt = ("Write a private development capacity review under 180 words. Use only "
              "this snapshot. Give headroom above the 16 GiB host RAM, 90 GiB free "
              "SSD and 2 GiB VM RAM floors. Discuss one additional 2 GiB test run "
              "and flag uncertainty about peaks. No commands, tools or actions. "
              + json.dumps(metrics, sort_keys=True))
    if route == "codex":
        with open(os.devnull, "w") as sink:
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                return codex_report(model, prompt)
    require(not any(os.environ.get(k) for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY")))
    settings = {"useG1Credits": False, "agentMode": "", "toolPermission": "request-review",
                "permissions": {"allow": [], "deny": [
                    "read_file(*)", "write_file(*)", "command(*)", "unsandboxed(*)",
                    "mcp(*)", "read_url(*)", "execute_url(*)"]}}
    with tempfile.TemporaryDirectory() as work:
        result = subprocess.run(["agy", "-p", prompt, "--model", model, "--settings",
                                 json.dumps(settings), "--disable-slash-commands",
                                 "--sandbox", "--print-timeout", "90s", "--output-format", "json"],
                                cwd=work, stdin=subprocess.DEVNULL, capture_output=True,
                                timeout=120, check=True)
    data = json.loads(result.stdout)
    require(data["status"] == "SUCCESS")
    return data["response"]


def check(run):
    candidates = []
    statuses = []
    for route in USAGE:
        prefix = "HERMES_BURN_" + route.upper()
        model = os.environ.get(prefix + "_MODEL", "gpt-6-sol" if route == "codex" else "gemini-4-hydrogen-medium")
        flag = STATE / f"{route}.included"
        enabled = os.environ.get(prefix + "_INCLUDED_ONLY") == "1"
        if flag.is_file():
            enabled = flag.read_text().strip() == "included-only"
        try:
            reset = usage(route)
        except ERRORS:
            statuses.append(route + ":unavailable")
            continue
        if not reset:
            statuses.append(route + ":below-threshold-or-outside-window")
        elif not enabled or not re.fullmatch(
                ("gpt-" if route == "codex" else "gemini-") + r"[a-z0-9.-]+", model):
            statuses.append(route + ":observe-only")
        elif (STATE / f"{route}-{reset}.claim").exists():
            statuses.append(route + ":already-claimed")
        else:
            statuses.append(route + ":eligible")
            candidates.append((reset, route, model))
    if not candidates or not run:
        return " ".join(statuses)
    reset, route, model = min(candidates)
    try:
        capacity()
        require(usage(route) == reset)
        metrics = capacity()
    except ERRORS:
        return "skip:headroom-or-quota-recheck"
    # O_EXCL before dispatch. Never retry a failed or interrupted claim.
    name = f"{route}-{reset}"
    with (STATE / (name + ".claim")).open("x") as stream:
        json.dump({"model": model, "time": int(time.time())}, stream)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        answer = report(route, model, metrics)
        require(isinstance(answer, str) and 0 < len(answer.strip()) <= 8192)
        with (STATE / (name + ".txt")).open("x") as stream:
            stream.write(answer.strip() + "\n")
    except Exception:
        return "failed:claimed-" + route
    return "report:" + name + ".txt"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    os.environ["AGY_CLI_DISABLE_AUTO_UPDATE"] = "true"
    os.environ["BROWSER"] = "/bin/false"
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (STATE / ".lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return "skip:locked"
        return check(args.run)


if __name__ == "__main__":
    try:
        print(main())
    except ERRORS:
        print("skip:state-or-runtime-unavailable")
        sys.exit(1)
