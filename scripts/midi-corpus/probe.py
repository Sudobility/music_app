"""Check the headers of files whose suffix does not identify them as MIDI."""
import argparse
import os
from pathlib import Path
import sqlite3

from inventory import classify


def header(source, row):
    identifier, relative, kind = row
    path = source / relative
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            data = os.read(fd, 14)
        finally:
            os.close(fd)
    except OSError:
        return identifier, "unreadable", None
    if data[:4] == b"MThd" or (data[:4] == b"RIFF" and data[8:12] == b"RMID"):
        return identifier, "MIDI header", "midi"
    if data[:4] == b"MMMD":
        return identifier, "SMAF ringtone", None
    if data[:4] == b"PK\x03\x04" or data[:6] == b"Rar!\x1a\x07":
        return identifier, "archive header", "archive"
    return identifier, f"{kind} header", None


def run(database):
    with sqlite3.connect(database, timeout=60) as db:
        source = Path(db.execute("SELECT value FROM metadata WHERE key='root'").fetchone()[0])
        db.execute("CREATE TABLE IF NOT EXISTS header_probe (id INTEGER PRIMARY KEY, result TEXT NOT NULL)")
        rows = db.execute("""
            SELECT id,path,kind FROM files
            WHERE kind IN ('other','project') AND available=1
            AND id NOT IN (SELECT id FROM header_probe)
        """).fetchall()
        for start in range(0, len(rows), 512):
            batch = rows[start:start + 512]
            found = [header(source, row) for row in batch]
            db.executemany("INSERT INTO header_probe VALUES (?,?)",
                           ((identifier, result) for identifier, result, _ in found))
            for row, (_, _, new_kind) in zip(batch, found):
                if new_kind:
                    style, pack, role = classify(row[1]) if new_kind == "midi" else ("", "", "")
                    db.execute("UPDATE files SET kind=?,style=?,source=?,role=? WHERE id=?",
                               (new_kind, style, pack, role, row[0]))
            db.commit()
        for result, count in db.execute("SELECT result,count(*) FROM header_probe GROUP BY result"):
            print(f"{result}\t{count}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    run(parser.parse_args().database)
