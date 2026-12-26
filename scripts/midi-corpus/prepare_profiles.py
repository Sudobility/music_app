"""Prepare a second-pass checkpoint, one representative per exact file."""
import argparse
from pathlib import Path
import sqlite3

from inventory import SCHEMA


def prepare(source, target):
    with sqlite3.connect(target) as db:
        db.executescript(SCHEMA)
        db.execute("ATTACH DATABASE ? AS baseline", (str(source),))
        root = db.execute("SELECT value FROM baseline.metadata WHERE key='root'").fetchone()[0]
        prior = db.execute("SELECT value FROM metadata WHERE key='root'").fetchone()
        if prior and prior[0] != root:
            raise SystemExit("The profile database belongs to a different corpus")
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("INSERT OR IGNORE INTO metadata VALUES ('root',?)", (root,))
        db.execute("INSERT OR IGNORE INTO metadata VALUES ('result_version','corpus-profiles-v2')")
        db.execute("""
            INSERT OR IGNORE INTO files (id,path,size,mtime,kind,extension,available,style,source,role)
            SELECT id,path,size,mtime,kind,extension,available,style,source,role
            FROM baseline.files WHERE kind='archive' AND available=1
            UNION ALL
            SELECT id,path,size,mtime,kind,extension,available,style,source,role
            FROM baseline.files WHERE id IN (
              SELECT min(id) FROM baseline.files
              WHERE kind='midi' AND json_extract(result,'$.hash') IS NOT NULL
              GROUP BY json_extract(result,'$.hash')
            )
        """)
        db.commit()
        for kind, count in db.execute("SELECT kind,count(*) FROM files GROUP BY kind"):
            print(f"{kind}: {count:,} paths")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("profiles", type=Path)
    args = parser.parse_args()
    if args.baseline.resolve() == args.profiles.resolve():
        parser.error("use a separate database for the second pass")
    prepare(args.baseline, args.profiles)
