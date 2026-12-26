#!/usr/bin/env python3
"""Install or verify the Hermes shortcut on CT110's private Homarr Admin board."""
import argparse
from contextlib import closing
import fcntl
import json
import os
from pathlib import Path
import sqlite3
import tempfile


DATABASE = Path("/srv/appdata/docker/homarr/db/db.sqlite")
LOCK = Path("/run/lock/dothomelab-homarr-apps.lock")
APP = "dhlhermesgatewayapp001"
ITEM = "dhlhermesgatewayitem01"
URL = "https://hermes.rafael.media"
OPTIONS = dict(appId=APP, openIn="newTab", pingEnabled=False, showTitle=True,
               layout="column", descriptionDisplayMode="tooltip")


def integrity(db):
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("Homarr SQLite integrity check failed")


def inspect(db):
    boards = db.execute("SELECT id,is_public FROM board WHERE name='Admin'").fetchall()
    if len(boards) != 1 or boards[0][1] != 0:
        raise ValueError("Expected exactly one private Admin board")
    board = boards[0][0]
    layouts = {row[0] for row in db.execute("SELECT id FROM layout WHERE board_id=?", (board,))}
    sections = {row[0] for row in db.execute("SELECT id FROM section WHERE board_id=?", (board,))}
    if not layouts or not sections:
        raise ValueError("Missing Admin layout or section")

    apps = db.execute("""SELECT id,name,href,ping_url FROM app
        WHERE id=? OR lower(rtrim(href,'/'))=? OR lower(name)='hermes'""", (APP, URL)).fetchall()
    if apps and apps != [(APP, "Hermes", URL, None)]:
        raise ValueError("Conflicting Homarr app identity, destination or ping settings")
    items = db.execute("""SELECT id,board_id,kind,options FROM item
        WHERE id=? OR json_extract(options,'$.json.appId')=?""", (ITEM, APP)).fetchall()
    if items:
        if len(items) != 1 or items[0][:3] != (ITEM, board, "app") or not apps:
            raise ValueError("Conflicting Homarr item or reference on another board")
        raw = json.loads(items[0][3])
        options = raw.get("json") if isinstance(raw, dict) else None
        if not isinstance(options, dict) or options.get("appId") != APP or options.get("pingEnabled") is not False:
            raise ValueError("Conflicting Hermes item settings")
    assigned = set()
    for layout, section in db.execute(
            "SELECT layout_id,section_id FROM item_layout WHERE item_id=?", (ITEM,)):
        if not items or layout not in layouts or section not in sections or layout in assigned:
            raise ValueError("Conflicting Hermes placement")
        assigned.add(layout)
    return board, min(sections), bool(apps), bool(items), layouts - assigned


def backup():
    # A separate reader sees the last committed state while BEGIN IMMEDIATE
    # prevents another writer changing it between this snapshot and our edit.
    fd, path = tempfile.mkstemp(prefix="db.sqlite.pre-hermes-", dir=DATABASE.parent.parent)
    os.close(fd)
    with closing(sqlite3.connect(DATABASE.as_uri() + "?mode=ro", uri=True)) as src, \
            closing(sqlite3.connect(path)) as dst:
        src.backup(dst)
        integrity(dst)
    print("Private Homarr rollback copy:", path, flush=True)


def reconcile(db, check=False):
    db.execute("PRAGMA foreign_keys=ON")
    with db:
        db.execute("BEGIN" if check else "BEGIN IMMEDIATE")
        integrity(db)
        board, section, app_exists, item_exists, missing = inspect(db)
        if not missing:
            return False
        if check:
            raise ValueError("Hermes is missing from one or more Admin layouts")
        backup()
        if not app_exists:
            db.execute("""INSERT INTO app(id,name,description,icon_url,href,ping_url)
                VALUES(?, 'Hermes', 'Private agent gateway on VM116',
                    'https://hermesagent.com/favicon.ico', ?, NULL)""", (APP, URL))
        if not item_exists:
            db.execute("""INSERT INTO item(id,board_id,kind,options,advanced_options)
                VALUES(?,?,'app',?,'{"json":{}}')""", (ITEM, board, json.dumps({"json": OPTIONS})))
        for layout in sorted(missing):
            db.execute("""INSERT INTO item_layout(item_id,section_id,layout_id,x_offset,y_offset,width,height)
                SELECT ?,?,?,0,coalesce(max(y_offset+height),0),1,1
                FROM item_layout WHERE layout_id=?""", (ITEM, section, layout, layout))
        if inspect(db)[-1]:
            raise ValueError("Incomplete Hermes placement")
        integrity(db)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify without modifying Homarr")
    args = parser.parse_args()
    if not DATABASE.is_file() or not DATABASE.stat().st_size:
        raise SystemExit("Missing Homarr database")
    os.umask(0o077)
    mode = "ro" if args.check else "rw"
    with LOCK.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with closing(sqlite3.connect(DATABASE.as_uri() + "?mode=" + mode, uri=True, timeout=10)) as db:
            changed = reconcile(db, args.check)
    print("Hermes tile", "added to" if changed else "verified on", "all private Admin layouts")


if __name__ == "__main__":
    try:
        main()
    except ValueError as exc:
        raise SystemExit(str(exc))
    except (OSError, sqlite3.Error, KeyError, TypeError) as exc:
        raise SystemExit(f"Homarr reconciliation failed ({type(exc).__name__})")
