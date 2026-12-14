"""Opt-in private notes for a single local user. Plain text, Python 3.9+."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("read", "save", "delete"))
    cli.add_argument("scope", help="voice, persona, or person:<alias>")
    cli.add_argument("--confirmed", action="store_true")
    cli.add_argument("--revision", help="Use 0 for new records, otherwise last read token.")
    args = cli.parse_args()
    if not args.confirmed:
        cli.error("Explicit consent for this action and scope is required.")
    if not re.fullmatch(r"voice|persona|person:[\w-]{1,24}", args.scope):
        cli.error("Invalid scope. Use an alias, never a real name.")
    if args.action != "read" and not args.revision:
        cli.error("Read first and supply --revision.")
    if args.action == "save":
        note = sys.stdin.read(601).strip()
        if not 1 <= len(note) <= 500 or "\n" in note or "\x00" in note:
            cli.error("Use one short summary (1–500 characters).")
        if args.scope == "persona" and note not in {"A", "B", "C", "D"}:
            cli.error("Choose A, B, C, or D.")
    base = Path.home() / ".junshizaima"
    path = base / "notes.sqlite3"
    if base.is_symlink() or path.is_symlink():
        cli.error("Refusing symbolic links.")
    if args.action != "save" and not path.exists():
        print('{"revision":"0","note":null}')
        return
    os.umask(0o077)
    base.mkdir(mode=0o700, exist_ok=True)
    if os.name == "posix" and (base.stat().st_mode & 0o077 or
                               (path.exists() and path.stat().st_mode & 0o077)):
        cli.error("Notes directory or file permissions are too broad.")
    key = hashlib.sha256(args.scope.encode()).hexdigest()
    db = sqlite3.connect(path)
    try:
        with db:
            db.execute("PRAGMA secure_delete = ON")
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS notes (scope TEXT PRIMARY KEY, rev TEXT, note TEXT)")
            record = db.execute("SELECT rev, note FROM notes WHERE scope=?", (key,)).fetchone()
            revision, old = record or ("0", None)
            if args.action == "read":
                result = {"note": old, "revision": revision}
            elif args.revision != revision:
                cli.error("Record changed. Read again before modifying.")
            elif args.action == "delete":
                db.execute("DELETE FROM notes WHERE scope=?", (key,))
                result = {"deleted": bool(record)}
            else:
                revision = os.urandom(12).hex()
                db.execute("INSERT OR REPLACE INTO notes VALUES (?, ?, ?)", (key, revision, note))
                result = {"revision": revision, "saved": True}
    finally:
        db.close()
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
