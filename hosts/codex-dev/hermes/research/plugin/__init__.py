"""Hermes tool for the Researcher's append-only Markdown library."""

import fcntl
import json
import os
import re
import stat
import subprocess
from contextlib import contextmanager
from pathlib import Path

ROOT = Path("/opt/data/work/research")
NOTES = {"agenda.md", "preferences.md", "backlog.md", "feedback.md"}
FOLDERS = {"topics", "papers", "experiments", "proposals", "contradictions", "daily", "weekly"}
MARKDOWN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,119}\.md")
ARXIV = re.compile(r"(?:(?:07(?:0[4-9]|1[0-2])|(?:0[89]|1[0-4])(?:0[1-9]|1[0-2]))\.[0-9]{4}"
                   r"|(?:1[5-9]|[2-9][0-9])(?:0[1-9]|1[0-2])\.[0-9]{5})")
LIMIT = 128 * 1024


@contextmanager
def directory(folder):
    # Pin every component, including the root's ancestors, before touching a leaf.
    flags = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY
    fd = os.open("/", flags)
    try:
        for part in ROOT.parts[1:] + ((folder,) if folder else ()):
            if part == "zotero":
                try:
                    os.mkdir(part, 0o700, dir_fd=fd)
                except FileExistsError:
                    pass
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def access(folder, name, action, content=""):
    data = content.encode()
    if action != "read" and (not content.strip() or len(data) > LIMIT or b"\0" in data):
        raise ValueError("Expected nonempty text up to 128 KiB")
    flags = {"read": os.O_RDONLY, "append": os.O_WRONLY | os.O_APPEND,
             "create": os.O_WRONLY | os.O_CREAT | os.O_EXCL}
    with directory(folder) as parent:
        fd = os.open(name, flags[action] | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=parent)
    with os.fdopen(fd, "rb" if action == "read" else "wb") as stream:
        fcntl.flock(fd, fcntl.LOCK_SH if action == "read" else fcntl.LOCK_EX)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("Expected a single, regular file")
        if info.st_size + len(data) > LIMIT:
            raise ValueError("File exceeds 128 KiB. Start another note.")
        if action == "read":
            return {"content": stream.read(LIMIT).decode()}
        stream.write(data)
        return {"status": "created" if action == "create" else "appended"}


def run(action, path="", content="", arxiv=""):
    if not all(isinstance(value, str) for value in (action, path, content, arxiv)):
        raise ValueError("Expected string arguments")
    if action == "queue":
        if path or content or not ARXIV.fullmatch(arxiv):
            raise ValueError("Supply only a bare arXiv ID, e.g. 2501.09747")
        record = {"arxiv": arxiv}
        try:
            access("zotero", arxiv + ".json", "create", json.dumps(record))
        except FileExistsError:
            if json.loads(access("zotero", arxiv + ".json", "read")["content"]) != record:
                raise ValueError("Conflicting queue entry")
            return dict(record, status="duplicate")
        return dict(record, status="queued")
    if arxiv or (action in ("list", "read") and content):
        raise ValueError("Unexpected arguments")
    if action == "list" and (not path or path in FOLDERS):
        with directory(path) as fd, os.scandir(fd) as entries:
            return {"entries": sorted(e.name for e in entries if
                    (not path and e.name in FOLDERS and e.is_dir(follow_symlinks=False)) or
                    ((MARKDOWN.fullmatch(e.name) if path else e.name in NOTES)
                     and e.is_file(follow_symlinks=False)))}
    folder, _, name = path.rpartition("/")
    if action in ("read", "create", "append") and (
            path in NOTES or (folder in FOLDERS and MARKDOWN.fullmatch(name))):
        return access(folder, name, action, content)
    raise ValueError("Use list to find permitted folders and Markdown paths")


def research_library(args, **kwargs):
    try:
        return json.dumps(run(**args), ensure_ascii=False)
    except (ValueError, TypeError) as exc:
        return json.dumps({"error": str(exc)})
    except OSError as exc:
        return json.dumps({"error": exc.strerror})


def _owner_chat(platform, source):
    if source is None:  # Standalone CLI and TUI dispatch without a gateway source.
        return platform in ("cli", "tui", "desktop", "gui", "webapp")
    if (platform != "local" or getattr(source, "profile", None) != "researcher"
            or getattr(source, "chat_type", None) != "dm"):
        return False
    from gateway.owner_identity import host_owner_subject, same_owner
    return same_owner(source.user_id, host_owner_subject())


def research_burn(raw_args, *, platform=None, source=None):
    if not _owner_chat(platform, source):
        return "Use this command in your local Researcher chat."
    args = raw_args.split()
    if not re.fullmatch(r"start(?: (?:[1-9]|1[0-9]|2[0-4]))?|status|stop", " ".join(args)):
        return "Use /research-burn start [1-24], /research-burn status or /research-burn stop."
    try:
        result = subprocess.run(
            ["/opt/hermes/.venv/bin/python", "-B", "-m", "research.demand", *args],
            cwd="/opt/hermes", timeout=65, text=True, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env={"HOME": "/opt/data", "HERMES_HOME": "/opt/data/profiles/researcher",
                 "PYTHONPATH": "/opt/hermes:/opt/homelab", "TZ": "Europe/Amsterdam",
                 "PATH": "/opt/hermes/.venv/bin:/usr/local/bin:/usr/bin:/bin"})
        if result.returncode == 0:
            return result.stdout.strip()
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        pass
    return "Could not confirm the command. Check /research-burn status."


def register(ctx):
    from .arxiv import register_paper_reader

    ctx.register_command("research-burn", research_burn, description="Control spare research",
                         args_hint="start [1-24] | status | stop", busy_policy="dispatch")
    ctx.register_tool(name="research_library", toolset="research_library", handler=research_library,
                      schema={
        "name": "research_library",
        "description": "List, read, create or append research notes. Queue a paper for Zotero import.",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["list", "read", "create", "append", "queue"]},
                "path": {"type": "string", "description": "For list omit or name a folder. For notes use a relative path such as topics/skills.md."},
                "content": {"type": "string", "description": "Exact Markdown for create or append, including newlines. File limit 128 KiB."},
                "arxiv": {"type": "string", "description": "For queue only. Bare ID without version, e.g. 2501.09747."},
            },
            "required": ["action"],
            "additionalProperties": False,
        },
    })
    register_paper_reader(ctx)
