"""Reuse completed results only after a byte hash confirms mirrored MIDI files."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import os
from pathlib import Path
import sqlite3

SOURCE = "118389首出自国外大师的midi音乐/"
MIRROR = "150000个MIDI文件/"


def verify(root, row):
    identifier, relative, size, mtime, digest, result = row
    try:
        fd = os.open(root / relative, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if info.st_size != size or info.st_mtime_ns != mtime:
                return None
            observed = sha256(stream.read(size + 1)).hexdigest()
    except OSError:
        return None
    return (result, identifier) if observed == digest else None


def run(database, workers):
    with sqlite3.connect(database, timeout=60) as db, ThreadPoolExecutor(workers) as pool:
        root = Path(db.execute("SELECT value FROM metadata WHERE key='root'").fetchone()[0])
        rows = db.execute("""
            SELECT target.id,target.path,target.size,target.mtime,json_extract(source.result,'$.hash'),source.result
            FROM files target JOIN files source ON source.path = ? || substr(target.path, ?)
            WHERE target.path LIKE ? AND target.kind='midi' AND target.available=1
              AND target.result IS NULL AND target.size=source.size
              AND json_extract(source.result,'$.hash') IS NOT NULL
        """, (SOURCE, len(MIRROR) + 1, MIRROR + "%")).fetchall()
        print(f"{len(rows):,} possible mirrored paths", flush=True)
        matched = 0
        saved = 0
        for start in range(0, len(rows), 512):
            batch = [item for item in pool.map(lambda row: verify(root, row), rows[start:start + 512]) if item]
            matched += len(batch)
            cursor = db.executemany("UPDATE files SET result=? WHERE id=? AND result IS NULL", batch)
            saved += cursor.rowcount
            db.commit()
            if start % 8192 == 0:
                print(f"{matched:,} byte-confirmed aliases, {saved:,} decoder calls avoided", flush=True)
        db.execute("INSERT OR REPLACE INTO metadata VALUES ('aliases_reused', ?)", (str(saved),))
        db.commit()
        print(f"Matched {matched:,} mirrored files and avoided {saved:,} duplicate decodes", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    run(args.database, args.workers)
