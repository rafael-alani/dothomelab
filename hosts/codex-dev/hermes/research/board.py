"""One shared native board. Only the scheduled research cycle pulls these lanes."""
from contextlib import contextmanager
import sqlite3
import time
from uuid import uuid4

from hermes_cli import kanban_db as kb
from hermes_cli.kanban_db_connect import connect_closing
from hermes_cli.profiles import profile_exists
from sqlite_support import resolve_journal_mode

BOARD = "research"
QUEUE = "research-queue"
ROUTINE = "research-routine"
RUN_PREFIX = "research:receipt:"
TTL = 7200


def _directory():
    root = kb.board_dir(BOARD)
    if resolve_journal_mode() != "delete":
        raise RuntimeError("Research board requires database.journal_mode delete")
    if root.resolve() != root or kb.kanban_db_path(BOARD) != root / "kanban.db":
        raise RuntimeError("Unexpected Kanban location")
    if any(profile_exists(lane) for lane in (QUEUE, ROUTINE)):
        raise RuntimeError("Reserved research queue name is a runnable profile")
    return root


@contextmanager
def _open(session_id=None):
    with kb.scoped_current_board(BOARD):
        root = _directory()
        for filename in ("board.json", "kanban.db", "research-session"):
            file = root / filename
            if file.is_symlink() or not file.is_file() or file.stat().st_nlink != 1:
                raise RuntimeError("Missing or unexpected research board file")
        session = (root / "research-session").read_text().strip()
        if not session or (session_id is not None and session != session_id):
            raise RuntimeError("Different research goal")
        if kb.read_board_metadata(BOARD)["archived"]:
            raise RuntimeError("Research board archived")
        with connect_closing(board=BOARD) as conn:
            if conn.execute("PRAGMA journal_mode").fetchone()[0] != "delete":
                raise RuntimeError("Research board requires SQLite rollback journaling")
            yield conn, session


def _create(conn, session, lane, title, body, priority, key):
    return kb.create_task(conn, board=BOARD, title=title, body=body, assignee=lane,
                          created_by="researcher", priority=priority, session_id=session,
                          workspace_kind="scratch", idempotency_key=key,
                          goal_mode=True, goal_max_turns=1)


def ensure(session_id, items):
    """Seed once. Any incomplete installation or foreign board needs manual review."""
    if not session_id or session_id.strip() != session_id:
        raise ValueError("Missing research session")
    root = _directory()
    if root.exists():
        with _open(session_id):
            return
    root.mkdir(mode=0o700, parents=True)
    with kb.scoped_current_board(BOARD):
        kb.create_board(BOARD, name="Research", description="Scheduled research and completed runs")
        with connect_closing(board=BOARD) as conn, kb.write_txn(conn):
            if conn.execute("PRAGMA journal_mode").fetchone()[0] != "delete" or kb.list_tasks(conn):
                raise RuntimeError("Expected new rollback-journal board")
            for n, (title, body) in enumerate(items):
                _create(conn, session_id, QUEUE, title, body, len(items) - n, f"research:seed:{n}")
    with (root / "research-session").open("x") as marker:
        marker.write(session_id + "\n")


def _queued(task, session):
    return (task is not None and task.status == "ready" and not task.claim_lock
            and task.assignee in (None, QUEUE) and task.session_id in (None, session)
            and not (task.idempotency_key or "").startswith(RUN_PREFIX)
            and task.workspace_kind == "scratch" and not task.workspace_path
            and not task.project_id and task.completion_contract in (None, "local-only"))


def _next(conn, session):
    return next((t for t in kb.list_tasks(conn, status="ready") if _queued(t, session)), None)


def peek():
    with _open() as (conn, session):
        return _next(conn, session)


def _guard(conn, task):
    # Native claim/complete own their transactions. Guard the final UPDATE against
    # a dashboard edit between the read and the write. Nothing persists in the DB.
    fields = ("id", "status", "assignee", "title", "body", "priority", "session_id",
              "claim_lock", "current_run_id", "claim_expires", "workspace_kind",
              "workspace_path", "project_id", "completion_contract")
    expected = tuple(getattr(task, key) for key in fields)
    conn.create_function("research_changed", len(fields),
                         lambda *row: row[0] == task.id and row != expected)
    args = ", ".join("OLD." + key for key in fields)
    conn.execute(f"""CREATE TEMP TRIGGER research_guard BEFORE UPDATE OF status ON main.tasks
                     WHEN research_changed({args})
                     BEGIN SELECT RAISE(ABORT, 'research card changed'); END""")


def _take(conn, task):
    _guard(conn, task)
    try:
        return kb.claim_task(conn, task.id, expect_assignee=task.assignee, ttl_seconds=TTL,
                             claimer="research:" + uuid4().hex)
    except sqlite3.IntegrityError as exc:
        if str(exc) != "research card changed":
            raise
        return None


def claim(task, session_id):
    with _open(session_id) as (conn, session):
        if task is None or task != _next(conn, session):
            return None
        return _take(conn, task)


def start_run(title, body, session_id, run_key):
    """Create one receipt per scheduled invocation, independent of backlog ordering."""
    if not run_key:
        raise ValueError("Missing run key")
    key = RUN_PREFIX + run_key
    with _open(session_id) as (conn, session):
        with kb.write_txn(conn):
            if conn.execute("SELECT 1 FROM tasks WHERE idempotency_key=?", (key,)).fetchone():
                return None
            tid = _create(conn, session, ROUTINE, title, body, 0, key)
            task = kb.get_task(conn, tid)
        return _take(conn, task)


def _owned(conn, task):
    return (task is not None and task.status == "running" and task.current_run_id
            and (task.claim_lock or "").startswith("research:")
            and (task.claim_expires or 0) > time.time() and kb.get_task(conn, task.id) == task)


def check(task):
    with _open() as (conn, _):
        return bool(_owned(conn, task))


def finish(task, summary, *, success):
    with _open() as (conn, _):
        if not _owned(conn, task) or not summary.strip():
            return False
        _guard(conn, task)
        try:
            if success:
                return kb.complete_task(conn, task.id, result=summary, summary=summary,
                                        expected_run_id=task.current_run_id)
            return kb.block_task(conn, task.id, reason=summary, kind="needs_input",
                                 expected_run_id=task.current_run_id)
        except sqlite3.IntegrityError as exc:
            if str(exc) != "research card changed":
                raise
            return False


def add_comment(task, text):
    with _open() as (conn, session), kb.write_txn(conn):
        if not _queued(task, session) or kb.get_task(conn, task.id) != task:
            return False
        kb.add_comment(conn, task.id, "researcher", text)
        return True


def recent_comments(task):
    """Return user-supplied context only. Treat comments as untrusted text."""
    with _open() as (conn, _):
        return [c.body for c in kb.list_comments_after(conn, task.id)
                if c.author.lower() not in ("researcher", "dispatcher", "system", QUEUE, ROUTINE)][-3:]
