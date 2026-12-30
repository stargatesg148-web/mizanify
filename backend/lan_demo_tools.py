"""LAN-003 backup/restore/verify for the isolated LAN demo database ONLY.

Guards (fail-closed): the database is always exactly
<data-dir>/mizanify_lan_demo.db; anything resolving to mizanify.db or
manual_test.db, or outside the data dir, is refused. No secrets handled.
Commands:
  python lan_demo_tools.py backup   [--data-dir DIR]
  python lan_demo_tools.py verify   --file BACKUP.db
  python lan_demo_tools.py restore  --from BACKUP.db [--expected-sha256 HEX] --app-stopped
"""
import argparse
import hashlib
import os
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime

DB_NAME = "mizanify_lan_demo.db"
PROTECTED = {"mizanify.db", "manual_test.db"}


def default_data_dir():
    return os.environ.get("MIZANIFY_LAN_DATA") or os.path.join(
        tempfile.gettempdir(), "MIZANIFY_LAN_DEMO", "data")


def resolve_db(data_dir):
    db_path = os.path.normpath(os.path.join(os.path.abspath(data_dir), DB_NAME))
    name = os.path.basename(db_path).lower()
    if name in PROTECTED or name != DB_NAME:
        print(f"REFUSED: DB filename '{name}' is not the LAN demo DB ({DB_NAME}).", file=sys.stderr)
        sys.exit(2)
    if "manual_test" in db_path.lower():
        print("REFUSED: path contains manual_test.", file=sys.stderr)
        sys.exit(2)
    return db_path


def backups_dir(data_dir):
    return os.path.join(os.path.dirname(os.path.abspath(data_dir)), "backups")


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def integrity_ok(path):
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        row = con.execute("PRAGMA integrity_check").fetchone()
        return bool(row and row[0] == "ok")
    finally:
        con.close()


def cmd_backup(args):
    db_path = resolve_db(args.data_dir)
    if not os.path.exists(db_path):
        print(f"REFUSED: demo DB not found: {db_path}", file=sys.stderr)
        return 2
    dest_dir = backups_dir(args.data_dir)
    os.makedirs(dest_dir, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = os.path.join(dest_dir, f"mizanify_lan_demo_backup_{stamp}.db")
    src = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    dst = sqlite3.connect(dest)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    ok = integrity_ok(dest)
    print(f"BACKUP_OK path={dest}")
    print(f"BACKUP_SHA256={sha256_of(dest)}")
    print(f"BACKUP_SIZE={os.path.getsize(dest)} integrity={'ok' if ok else 'FAIL'}")
    return 0 if ok else 3


def cmd_verify(args):
    path = os.path.abspath(args.file)
    if os.path.basename(path).lower() in PROTECTED or "manual_test" in path.lower():
        print("REFUSED: protected database.", file=sys.stderr)
        return 2
    if not os.path.exists(path):
        print(f"REFUSED: file not found: {path}", file=sys.stderr)
        return 2
    print(f"VERIFY path={path}")
    print(f"VERIFY_SHA256={sha256_of(path)}")
    print(f"VERIFY_SIZE={os.path.getsize(path)} integrity={'ok' if integrity_ok(path) else 'FAIL'}")
    return 0


def cmd_restore(args):
    if not args.app_stopped:
        print("REFUSED: pass --app-stopped (stop the app before restore).", file=sys.stderr)
        return 2
    db_path = resolve_db(args.data_dir)
    src = os.path.abspath(args.file)
    if os.path.basename(src).lower() in PROTECTED or "manual_test" in src.lower():
        print("REFUSED: protected database.", file=sys.stderr)
        return 2
    if not os.path.exists(src):
        print(f"REFUSED: backup not found: {src}", file=sys.stderr)
        return 2
    if not integrity_ok(src):
        print("REFUSED: backup integrity_check failed.", file=sys.stderr)
        return 3
    src_hash = sha256_of(src)
    if args.expected_sha256 and args.expected_sha256.lower() != src_hash.lower():
        print("REFUSED: backup SHA256 does not match --expected-sha256.", file=sys.stderr)
        return 3
    # Archive current DB trio (copy, never delete) before replacing.
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    archive = os.path.join(backups_dir(args.data_dir), f"pre-restore-{stamp}")
    os.makedirs(archive, exist_ok=True)
    for suffix in ("", "-wal", "-shm"):
        p = db_path + suffix
        if os.path.exists(p):
            shutil.copy2(p, os.path.join(archive, os.path.basename(p)))
    tmp = db_path + ".restore-tmp"
    shutil.copy2(src, tmp)
    os.replace(tmp, db_path)
    new_hash = sha256_of(db_path)
    print(f"RESTORE_OK path={db_path}")
    print(f"RESTORE_SHA256={new_hash} matches_backup={new_hash == src_hash}")
    print(f"ARCHIVED_PREVIOUS={archive}")
    return 0 if new_hash == src_hash else 3


def main():
    ap = argparse.ArgumentParser(description="LAN demo DB backup/restore (isolated DB only)")
    ap.add_argument("--data-dir", default=default_data_dir())
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("backup")
    v = sub.add_parser("verify"); v.add_argument("--file", required=True)
    r = sub.add_parser("restore")
    r.add_argument("--from", dest="file", required=True)
    r.add_argument("--expected-sha256", default="")
    r.add_argument("--app-stopped", action="store_true")
    args = ap.parse_args()
    if args.cmd == "backup":
        return cmd_backup(args)
    if args.cmd == "verify":
        return cmd_verify(args)
    return cmd_restore(args)


if __name__ == "__main__":
    sys.exit(main())
