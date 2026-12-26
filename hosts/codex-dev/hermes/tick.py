#!/usr/bin/env python3
"""PVE timer entrypoint for VM116. The guest receives only aggregate metrics."""
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys

VM_CONFIG = Path("/etc/pve/qemu-server/116.conf")
ROUTE = r"(?:unavailable|below-threshold-or-outside-window|observe-only|already-claimed|eligible)"
STATUS = re.compile(
    rf"(?:codex:{ROUTE} gemini:{ROUTE}|skip:(?:busy|locked|headroom-or-quota-recheck)"
    r"|failed:claimed-(?:codex|gemini)|report:(?:codex|gemini)-[0-9]{10}\.txt)"
)

# Fixed command passed to QGA. Nothing from the host, CLI or JSON input is
# interpolated into the command. Do not pipe any container diagnostics to QGA.
GUEST = r'''
import json
import math
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile


def coding(name, argv):
    # The persistent Codex app-server daemon and Branchline poller are idle
    # infrastructure. Check their active children, not their parent services.
    if name in {"codex", "codex.js", "codex-x86_64-un"}:
        return bool({"exec", "e", "review"} & set(argv[1:]))
    if name in {"gcc", "g++", "clang", "javac", "rustc", "cargo", "pytest",
                "gradle", "gradlew", "mvn", "make", "ninja", "vitest", "jest"}:
        return True
    if name == "java":
        return any(key in arg for arg in argv for key in
                   ("GradleWrapperMain", "GradleMain", "GradleWorkerMain", "plexus.classworlds"))
    if name in {"npm", "pnpm", "yarn", "npx", "docker", "docker-compose", "docker-buildx",
                "go", "pytest", "python3", "python", "node"}:
        if any(Path(arg).name in {"codex", "codex.js"} for arg in argv[1:3]):
            return "exec" in argv or "review" in argv
        return any(Path(arg).name in {"build", "test", "--test", "check", "ci", "pytest",
                                     "unittest", "vitest", "jest", "tsc", "buildx"}
                   for arg in argv[1:]) or any(arg.startswith(("build:", "test:")) for arg in argv)
    # Node package managers can overwrite argv with a one-string process title.
    return name.startswith(("npm run build", "npm run test", "npm test", "npm ci"))


def busy():
    if os.getloadavg()[0] >= 2.0:
        return True
    for proc in Path("/proc").glob("[0-9]*"):
        if proc.name in {str(os.getpid()), str(os.getppid())}:
            continue
        try:
            name = (proc / "comm").read_text(errors="replace").strip()
            with (proc / "cmdline").open("rb") as stream:
                argv = stream.read(4096).decode(errors="replace").split("\0")
            if coding(name, argv):
                return True
        except (FileNotFoundError, ProcessLookupError):
            continue  # process already finished
    return False


def main():
    data = json.load(sys.stdin)
    if set(data) != {"host_free_gib", "ssd_free_gib"} or not all(
            type(n) in (float, int) and math.isfinite(n) and n >= 0 for n in data.values()):
        raise ValueError()
    line = next(s for s in Path("/proc/meminfo").read_text().splitlines() if s.startswith("MemAvailable:"))
    data["vm_free_gib"] = int(line.split()[1]) * 100 // 1048576 / 100
    data["busy"] = busy()
    runtime = Path("/run/hermes116")
    info = runtime.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
        raise ValueError()
    with tempfile.NamedTemporaryFile(mode="w", dir=runtime, prefix=".capacity-", delete=False) as f:
        try:
            json.dump(data, f)
            f.flush()
            os.fchmod(f.fileno(), 0o644)
            os.replace(f.name, runtime / "headroom.json")
        finally:
            Path(f.name).unlink(missing_ok=True)
    if data["busy"]:
        print("skip:busy")
        return
    result = subprocess.run(
        ["/usr/bin/docker", "exec", "-u", "hermes", "-e", "HOME=/opt/data", "-e",
         "HERMES_HOME=/opt/data", "-e", "PYTHONPATH=/opt/hermes", "hermes116",
         "timeout", "-k", "5s", "260s", "/opt/hermes/.venv/bin/python",
         "/opt/homelab/burn.py", "--run"],
        stdin=subprocess.DEVNULL, capture_output=True, timeout=285, check=True)
    status = result.stdout.decode("ascii").strip()
    if not STATUS.fullmatch(status):
        raise ValueError()
    print(status)


try:
    main()
except Exception:
    sys.exit(1)
'''


def host_metrics():
    line = next(s for s in Path("/proc/meminfo").read_text().splitlines()
                if s.startswith("MemAvailable:"))
    available = subprocess.run(["zfs", "get", "-Hp", "-o", "value", "available", "rpool"],
                               check=True, capture_output=True, timeout=10)
    return {"host_free_gib": int(line.split()[1]) * 100 // 2**20 / 100,
            "ssd_free_gib": int(available.stdout) * 100 // 2**30 / 100}


def run():
    if not re.search(r"^name:[ \t]*codex-dev[ \t]*$", VM_CONFIG.read_text(), re.MULTILINE):
        raise ValueError()
    script = "import re\nSTATUS = re.compile(" + repr(STATUS.pattern) + ")\n" + GUEST
    guest_command = "exec /usr/bin/python3 -I -c " + shlex.quote(script)
    result = subprocess.run(
        ["qm", "guest", "exec", "116", "--pass-stdin", "1", "--timeout", "305",
         "--", "/bin/bash", "-c", guest_command],
        input=json.dumps(host_metrics()).encode(), capture_output=True, timeout=330, check=True)
    reply = json.loads(result.stdout)
    if (reply.get("exited") != 1 or reply.get("exitcode") != 0 or reply.get("signal")
            or reply.get("out-truncated") or reply.get("err-truncated")):
        raise RuntimeError()
    status = reply["out-data"].strip()
    if not STATUS.fullmatch(status):
        raise ValueError()
    return status


if __name__ == "__main__":
    try:
        outcome = run()
    except Exception:
        sys.exit("Hermes usage check unavailable")
    print(outcome)
    sys.exit(1 if outcome.startswith("failed:") else 0)
