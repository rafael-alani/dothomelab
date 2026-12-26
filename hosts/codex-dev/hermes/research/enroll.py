"""One-time addition to the Researcher profile, with the gateway offline."""
import json
import os
import re

from . import board, direction, plugin
from .setup import JOBS, TOOLS

SPARE = "Spare research"
GATE = "research-quota.py"
MODEL = "gpt-6-sol"
PROVIDER = "openai-codex"
BINDINGS = "research-routines.json"
SCRIPT = """# Skip before opening an agent session, including on an older gateway.
import json
import sys
sys.path.insert(0, "/opt/homelab")
try:
    from burn import available
    wake = available() is not None
except Exception:
    wake = False
print(json.dumps({"wakeAgent": wake}))
"""


def items():
    entries = re.findall(r"^- \[ \] \*\*(.+?)\*\*[ \t]*(.*)$",
                         plugin.run("read", "backlog.md")["content"], re.M)
    if not entries:
        raise ValueError("No open research questions")
    return entries


def bindings():
    path = direction._home() / BINDINGS
    if path.is_symlink() or path.stat().st_nlink != 1:
        raise ValueError("Unexpected routine bindings")
    ids = json.loads(path.read_text())
    if (set(ids) != {name for name, *_ in JOBS} | {SPARE}
            or len(set(ids.values())) != len(ids) or not all(ids.values())):
        raise ValueError("Invalid Researcher routine bindings")
    return ids


def enroll():
    from cron.jobs import create_job, list_jobs

    home = direction._home()
    path = home / BINDINGS
    if path.exists() or path.is_symlink():
        bindings()
        with board._open(direction._bindings()["Research direction"]):
            pass
        return
    jobs = list_jobs(include_disabled=True, include_paused=True)
    ids = {}
    for name, *_ in JOBS:
        matches = [j["id"] for j in jobs if j["name"] == name]
        if len(matches) != 1:
            raise ValueError("Expected the six original Researcher routines")
        ids[name] = matches[0]
    if any(j["name"] == SPARE for j in jobs):
        raise ValueError("Unbound spare Routine")
    questions = items()
    board.ensure(direction.ensure(), questions)
    gate = home / "scripts" / GATE
    gate.parent.mkdir(mode=0o700, exist_ok=True)
    if not gate.exists():
        with gate.open("x") as f:
            f.write(SCRIPT)
    if gate.is_symlink() or gate.read_text() != SCRIPT:
        raise ValueError("Unexpected quota gate")
    spare = create_job(name=SPARE, schedule="2,17,32,47 * * * *", timezone="Europe/Amsterdam",
                       prompt="Check one open Kanban question against primary evidence. Find the "
                              "strongest competing explanation or failed replication. Give the "
                              "source, limitation and cheapest discriminating test.",
                       model=MODEL, provider=PROVIDER, script=GATE, skills=["research-cycle"],
                       enabled_toolsets=TOOLS + ["no_mcp"], deliver="local", wrap_response=False,
                       jitter_seconds=0, catch_up=False, grace_minutes=2)
    ids[SPARE] = spare["id"]
    with path.open("x") as f:
        json.dump(ids, f)
    bindings()


if __name__ == "__main__":
    os.umask(0o077)
    if os.getuid() != 10000:
        raise SystemExit("Run offline as hermes")
    enroll()
    print("Researcher enrolled")
