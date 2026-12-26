"""One-time VM116 research enrollment. Run as hermes, with private files on stdin."""
import json
import os
from pathlib import Path
import sys

import yaml

ROOT = Path("/opt/data")
RESEARCH = ROOT / "profiles/researcher"
LIBRARY = ROOT / "work/research"
TITLES = {"default": "Personal Assistant", "developer": "Developer", "researcher": "Researcher"}
SKILLS = {"default": ["travel-brief"], "developer": ["engineering-check"],
          "researcher": ["research-cycle", "research-critic"]}
TOOLS = ["web", "memory", "skills", "research_library"]
JOBS = [
    ("Paper discovery", "0 6 * * *",
     "Find and rank up to three new papers that change a backlog experiment. Check for duplicate versions. Save daily/YYYY-MM-DD-discovery.md."),
    ("Deep research", "0 10 * * *",
     "Advance one open comparison. Read the primary evidence, look for overlap and a negative result, then design a matched-budget falsification. Save daily/YYYY-MM-DD-deep.md and an experiment note."),
    ("Technology radar", "0 14 * * 1,3,5",
     "Identify one verifiable change to a repository, dataset, checkpoint or simulator that unblocks a backlog experiment. Cite its release or commit and state what would become testable. Save daily/YYYY-MM-DD-radar.md."),
    ("Research synthesis", "0 16 * * 0",
     "Synthesize the last seven days of notes. Connect two mechanisms, revise one hypothesis and choose a control for next week. Save weekly/YYYY-MM-DD-synthesis.md."),
    ("Research critic", "0 19 * * 0",
     "Follow research-critic. Challenge today's synthesis via one temporary independent reviewer, verify the objection and save contradictions/YYYY-MM-DD-critic.md."),
    ("Learning review", "0 18 * * 3,0",
     "Invite Rafael to review a specific result in chat. Show its paper link, one ranking tradeoff, and ONE question with two concrete choices. Wait for a real reply before recording preferences or changing priorities. Do not invent an answer."),
]


def new(path, content):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.open("x", encoding="utf-8") as f:
        f.write(content)


def seed(payload):
    from hermes_cli.default_soul import DEFAULT_SOUL_MD
    from hermes_cli.profiles import get_profile_dir
    from plugin import FOLDERS, run

    if LIBRARY.exists() or LIBRARY.is_symlink() or LIBRARY.parent.resolve() != LIBRARY.parent:
        raise ValueError("Existing library or unexpected mount. Restore appdata instead.")
    homes = {name: get_profile_dir(name) for name in TITLES}
    configs = {}
    for name, home in homes.items():
        if home.resolve() != home or home != (ROOT if name == "default" else ROOT / "profiles" / name):
            raise ValueError("Unexpected profile")
        if (home / "SOUL.md").read_text().strip() != DEFAULT_SOUL_MD.strip():
            raise ValueError("Non-default persona")
        for file, limit in (("USER.md", 1375), ("MEMORY.md", 2200)):
            if (home / "memories" / file).exists() or not 0 < len(payload[name]["memories/" + file]) < limit:
                raise ValueError("Memory already present or outside limits")
        if name != "default":
            cfg = yaml.safe_load((home / "config.yaml").read_text()) or {}
            if set(cfg) - {"_config_version", "plugins", "_default_plugins_installed", "telemetry"}:
                raise ValueError("Expected a fresh profile")
            configs[name] = cfg
    for folder in FOLDERS:
        (LIBRARY / folder).mkdir(parents=True, mode=0o700)
    for path, content in payload["library"].items():
        run("create", path, content)
        if run("read", path)["content"] != content:
            raise ValueError("Library readback failed")
    for identifier in payload["queue"]:
        run("queue", arxiv=identifier)
    model = yaml.safe_load((ROOT / "config.yaml").read_text())["model"]
    for name, home in homes.items():
        profile = home / "profile.yaml"
        meta = yaml.safe_load(profile.read_text()) if profile.exists() else {}
        meta.setdefault("ui_meta", {}).setdefault("hermes-bots", {}).setdefault("title", TITLES[name])
        profile.write_text(yaml.safe_dump(meta))
        for file in ("memories/USER.md", "memories/MEMORY.md"):
            new(home / file, payload[name][file])
        (home / "SOUL.md").write_text(payload[name]["SOUL.md"])
        for skill in SKILLS[name] + ["profile-review"]:
            new(home / "skills" / skill / "SKILL.md", (Path("skills") / (skill + ".md")).read_text())
        if name == "default":
            continue
        cfg = configs[name]
        cfg.update(model={key: model[key] for key in ("provider", "default")},
                   fallback_providers=[], database={"journal_mode": "delete"},
                   terminal={"cwd": str(LIBRARY if name == "researcher" else ROOT / "work/development")})
        if name == "researcher":
            for file in ("__init__.py", "arxiv.py", "plugin.yaml"):
                new(home / "plugins/research-library" / file, (Path("plugin") / file).read_text())
            cfg["plugins"]["enabled"].append("research-library")
            cfg["tools"] = {"tool_search": {"enabled": "off"}}
            cfg["platform_toolsets"] = {p: TOOLS + ["no_mcp"] for p in ("cron", "cli", "tui", "web", "webapp", "api_server", "mobile")}
            cfg["agent"] = {"disabled_toolsets": ["terminal", "file", "browser", "code_execution",
                                                  "computer_use", "messaging", "cronjob", "mobile_device"]}
            cfg["delegation"] = {"max_spawn_depth": 1, "max_concurrent_children": 1, "max_tasks_per_call": 1}
            cfg["auxiliary"] = {"background_review": {"enabled": True, "extra_tools": []}}
        else:
            (ROOT / "work/development").mkdir(mode=0o700, exist_ok=True)
        (home / "config.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    print("Private profiles and notes seeded")


def schedule():
    from cron.jobs import create_job, list_jobs
    from hermes_constants import get_hermes_home
    if get_hermes_home() != RESEARCH or not (LIBRARY / "agenda.md").is_file():
        raise ValueError("Wrong profile or missing agenda")
    existing = {j["name"] for j in list_jobs(include_disabled=True, include_paused=True)}
    for name, when, prompt in JOBS:
        if name in existing:
            continue
        critic = name == "Research critic"
        create_job(name=name, schedule=when, timezone="Europe/Amsterdam", prompt=prompt,
                   skills=["research-cycle"] + (["research-critic"] if critic else []),
                   enabled_toolsets=TOOLS + (["delegation"] if critic else []) + ["no_mcp"],
                   deliver="bot-chat", wrap_response=False, jitter_seconds=0, paused=True,
                   paused_reason="Awaiting Researcher acceptance")
        print("Created paused", name)


if __name__ == "__main__":
    os.umask(0o077)
    if os.getuid() != 10000:
        sys.exit("Run in Hermes as hermes")
    if sys.argv[1:] == ["seed"]:
        seed(json.load(sys.stdin))
    elif sys.argv[1:] == ["schedule"]:
        schedule()
    else:
        sys.exit("Choose seed or schedule")
