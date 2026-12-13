"""Copy validated SQLite history to a new file, never overwrite a database."""

import argparse
import sqlite3
from contextlib import closing
from pathlib import Path

from app import DB


def copy(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    with closing(
        sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)
    ) as src:
        src.execute("SELECT id,ts,code,ms,cpu,ram FROM probes LIMIT 1")
        target.touch(exist_ok=False)
        try:
            with closing(sqlite3.connect(target)) as dst:
                src.backup(dst)
                if dst.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise ValueError("Database integrity check failed")
        except BaseException:
            target.unlink(missing_ok=True)
            raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["backup", "restore"])
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    copy(DB, args.file) if args.action == "backup" else copy(args.file, DB)
