"""Two editable Hermes goals. Scheduled work reads them without starting chat turns."""
import json
import time

from hermes_cli.goals import GoalContract, GoalState
from hermes_constants import get_hermes_home
from persistence.conversation.messages import NewMessage
from persistence.conversation.sessions import NewSession
from persistence_assembly import live_stores, open_persistence, open_persistence_reader, profile_scope
from session_rules.session_ids import new_session_id


GOALS = {
    "Research direction": (
        "Find a falsifiable MSc-scale experiment where a reusable skill, representation or "
        "action verifier changes decisions under matched compute and latency.",
        "Use the Research board and agenda. Separate evidence from hypotheses. Identify the "
        "closest prior work, strongest counterexample and cheapest discriminating test.",
        "Pausing this goal stops all six routines and spare research.",
    ),
    "Spare research": (
        "Use spare quota for one bounded check that could change the next research decision.",
        "Follow the main direction. Check one missing control or conflicting result for an open "
        "card. Save the source, limitation and next test and flag unresolved questions.",
        "Pausing this goal stops only spare research. The main direction must also be active.",
    ),
}


def _home():
    home = get_hermes_home()
    if home.parts[-2:] != ("profiles", "researcher") or home.resolve() != home:
        raise RuntimeError("Expected the Researcher profile")
    return home


def _bindings():
    path = _home() / "research-goals.json"
    if path.is_symlink() or path.stat().st_nlink != 1:
        raise RuntimeError("Unexpected goal bindings")
    ids = json.loads(path.read_text())
    if (not isinstance(ids, dict) or set(ids) != GOALS.keys() or
            not all(isinstance(s, str) and s for s in ids.values()) or len(set(ids.values())) != 2):
        raise RuntimeError("Invalid goal bindings")
    return ids


def _goal(db, sid):
    tip = db.lineage.tip(sid)
    if not tip or not db.sessions.get(tip):
        raise RuntimeError("Missing research session")
    raw = db.state_meta.get("goal:" + tip)
    if not raw or json.loads(raw).get("status") not in {"active", "paused", "done", "cleared"}:
        raise RuntimeError("Missing or invalid research goal")
    goal = GoalState.from_json(raw)
    if not goal.goal.strip():
        raise RuntimeError("Empty research goal")
    return tip, goal


def ensure() -> str:
    """Run offline as the sole writer. Preserve edits, renames, pauses and clears."""
    home = _home()
    path = home / "research-goals.json"
    with open_persistence(profile_scope(home=home)) as db:
        if not path.exists() and not path.is_symlink():
            if any(db.sessions.get_by_title(title) for title in GOALS):
                raise RuntimeError("Existing goal session without matching bindings")
            ids = {}
            for title, (objective, constraints, scope) in GOALS.items():
                sid = new_session_id()
                db.sessions.create(NewSession(session_id=sid, source="cli"))
                if not db.sessions.set_title(sid, title):
                    raise RuntimeError("Cannot title research session")
                db.sessions.set_pinned(sid, True)
                state = GoalState(goal=objective, created_at=time.time(), max_turns=1,
                                  contract=GoalContract(constraints=constraints))
                db.state_meta.set("goal:" + sid, state.to_json())
                note = (f"{scope} Edit the goal card or use /goal add to refine the criteria. "
                        "The next run reads your changes. Use /goal show to inspect them. "
                        "Scheduled notes here do not spend goal turns. Resume starts a chat turn "
                        "immediately. A chat turn may finish or pause this goal.")
                db.messages.append(sid, NewMessage(role="assistant", content=note))
                ids[title] = sid
            with path.open("x") as f:
                json.dump(ids, f)
        bindings = _bindings()
        for sid in bindings.values():
            _goal(db, sid)
        return bindings["Research direction"]


def read(spare: bool = False) -> tuple[str, str] | None:
    """Return a stable session ID plus current instructions, or None for a stopped goal."""
    ids = _bindings()
    titles = list(GOALS) if spare else ["Research direction"]
    lines = []
    with open_persistence_reader(_home()) as db:
        for title in titles:
            _, state = _goal(db, ids[title])
            if state.status != "active":
                return None
            lines.extend([title, state.goal, state.contract.render_block(), state.render_subgoals_block()])
    return ids[titles[-1]], "\n".join(filter(None, lines))


def record(session_id: str, summary: str) -> None:
    """Borrow the gateway's live writer. No prompt, judge or continuation is submitted."""
    if session_id not in _bindings().values() or not summary.strip():
        raise ValueError("Unexpected research session or empty summary")
    with live_stores() as stores:
        db = next((s for s in stores if s.scope.profile_dir == _home()), None)
        if db is None:
            raise RuntimeError("No live Researcher writer in this process")
        tip, _ = _goal(db, session_id)
        db.messages.append(tip, NewMessage(role="assistant", content=summary.strip()[:1200]))
