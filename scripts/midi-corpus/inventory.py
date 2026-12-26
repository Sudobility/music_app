"""Inventory the full local corpus into a resumable SQLite database."""
import argparse
import os
from pathlib import Path
import re
import sqlite3
import stat

MIDI = {".mid", ".midi", ".kar", ".rmi", ".smf"}
ARCHIVES = {".zip", ".rar", ".7z", ".tar", ".gz", ".tgz", ".bz2", ".xz"}
PROJECTS = {".wrk", ".cwp", ".cpr", ".flp", ".bfb", ".mus", ".ptb", ".gp3", ".gp4", ".gp5"}

STYLE_TAGS = (
    ("drumAndBass", r"drum[ _&-]*(?:and|n|&)[ _-]*bass|\bd\+b\b|\bdnb\b"),
    ("speedGarage", r"speed[ _-]*garage"),
    ("breakbeatHouse", r"breakbeat[ _-]*house"),
    ("jazzWaltz", r"jazz[ _-]*waltz|jazz.*/[^/]*[ _@]3[-#]4"),
    ("jazzFunk", r"jazz[ _-]*funk"),
    ("jazzFusion", r"(?:^|[/@])(?:jazz[# _-]+fusion|fusion)(?:/|$)"),
    ("latinBolero", r"(?:^|[/@])bolero(?:/|$)"),
    ("chaChaCha", r"(?:^|[/@])cha[- _]?cha(?:[- _]?cha)?(?:/|$)"),
    ("cubanRumba", r"(?:^|[/@])rumba(?:/|$)"),
    ("newAge", r"(?:^|[/@])new[- _]?age(?:/|$)"),
    ("gospel", r"(?:^|[/@ ])(?:spirituals&)?gospel(?:[/ ]|$)"),
    ("bebop", r"bebop"),
    ("bossaNova", r"bossa"),
    ("bluegrass", r"bluegrass"),
    ("heavyMetal", r"metal"),
    ("punk", r"(?:^|[/ _@.-])punk(?:[/ _@.-]|$)"),
    ("electroSwing", r"electro[ _-]*swing"),
    ("swing", r"big[ _-]*band|(?:^|[/@])swing(?:/|$)"),
    ("trap", r"(?:^|[/@])trap(?:/|$)"),
    ("lofi", r"(?:^|[/@])lo[ _-]*fi(?:/|$)"),
    ("soul", r"(?:^|[/@])soul(?:/|$)"),
    ("trance", r"(?:^|[/@])trance(?:/|$)"),
    ("hipHop", r"hip[ _-]*hop"),
    ("blues", r"blues"),
    ("jazz", r"jazz|爵士"),
    ("funk", r"funk"),
    ("classical", r"古典|classical"),
    ("country", r"country"),
    ("rock", r"rock"),
    ("samba", r"samba"),
    ("salsa", r"salsa"),
    ("reggae", r"reggae"),
    ("house", r"house"),
    ("techno", r"techno"),
    ("disco", r"disco"),
    ("pop", r"流行|(?:^|[/ _@-])pop(?:[/ _@.-]|$)"),
)
STYLE_TAGS = tuple((style, re.compile(pattern, re.I)) for style, pattern in STYLE_TAGS)

SCHEMA = """
CREATE TABLE IF NOT EXISTS files (
    id INTEGER PRIMARY KEY, path TEXT NOT NULL UNIQUE, size INTEGER NOT NULL,
    mtime INTEGER NOT NULL, kind TEXT NOT NULL, extension TEXT NOT NULL,
    available INTEGER NOT NULL, style TEXT NOT NULL, source TEXT NOT NULL,
    role TEXT NOT NULL, result TEXT
);
CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS files_pending ON files(kind, available, id) WHERE result IS NULL;
"""


def classify(relative):
    parts = relative.split("/")
    root = parts[0]
    lower = relative.lower()
    style = next((key for key, regex in STYLE_TAGS if regex.search(lower)), "unknown")
    if root.startswith("121首blues") and len(parts) > 1 and parts[1] == "8b":
        style = "eightBarBlues"
    source, role = root, "arrangement"
    if root in ("75204个鼓软音源的节奏MIDI工程文件", "5万Loop节奏"):
        pack = next((part for part in parts[1:-1] if "@" in part), root)
        source, role = "Toontrack/" + pack.split("@", 1)[-1], "regular"
    elif "BFD" in root:
        source, role = "BFD", "regular"
    elif "Battery" in root:
        source, role = "Battery", "regular"
    elif "loop" in root.lower() or "节奏模板" in root or "鼓类" in root:
        source, role = "Rhythm templates", "regular"
    if role == "regular" and re.search(r"fill", lower):
        role = "fill"
    return style, source, role


def inventory(root, db):
    previous = db.execute("SELECT value FROM metadata WHERE key='root'").fetchone()
    if previous and previous[0] != str(root):
        raise SystemExit("The database already belongs to a different collection")
    db.execute("INSERT OR REPLACE INTO metadata VALUES ('root', ?)", (str(root),))
    db.execute("CREATE TEMP TABLE observed(path TEXT PRIMARY KEY)")
    db.commit()
    batch = []
    errors = []

    def flush():
        db.executemany("""
            INSERT INTO files (path,size,mtime,kind,extension,available,style,source,role)
            VALUES (?,?,?,?,?,?,?,?,?)
            ON CONFLICT(path) DO UPDATE SET
              result=CASE WHEN files.mtime=excluded.mtime AND files.size=excluded.size
                          AND files.available=excluded.available THEN files.result END,
              size=excluded.size, mtime=excluded.mtime, available=excluded.available,
              kind=CASE WHEN excluded.kind IN ('other','project')
                         AND files.kind IN ('midi','archive')
                         AND files.mtime=excluded.mtime AND files.size=excluded.size
                         AND files.available=excluded.available
                        THEN files.kind ELSE excluded.kind END,
              extension=excluded.extension,
              style=CASE WHEN excluded.style='' AND files.mtime=excluded.mtime
                          AND files.size=excluded.size AND files.available=excluded.available
                         THEN files.style ELSE excluded.style END,
              source=CASE WHEN excluded.source='' AND files.mtime=excluded.mtime
                           AND files.size=excluded.size AND files.available=excluded.available
                          THEN files.source ELSE excluded.source END,
              role=CASE WHEN excluded.role='' AND files.mtime=excluded.mtime
                         AND files.size=excluded.size AND files.available=excluded.available
                        THEN files.role ELSE excluded.role END
        """, batch)
        db.executemany("INSERT INTO observed VALUES (?)", ((row[0],) for row in batch))
        db.commit()
        batch.clear()

    scanned = 0
    for folder, dirs, names in os.walk(root, onerror=errors.append):
        dirs[:] = sorted(name for name in dirs if not name.startswith(".")
                         and not (Path(folder) / name).is_symlink())
        for name in sorted(names):
            if name.startswith(".") and not name.endswith(".icloud"):
                continue
            path = Path(folder) / name
            try:
                info = path.lstat()
            except OSError as error:
                errors.append(error)
                continue
            if not stat.S_ISREG(info.st_mode):
                continue
            placeholder = name.endswith(".icloud")
            extension = Path(name.removesuffix(".icloud")).suffix.lower()
            if extension in MIDI:
                kind = "midi"
            elif extension in ARCHIVES:
                kind = "archive"
            elif extension in PROJECTS:
                kind = "project"
            else:
                kind = "other"
            available = not placeholder and not info.st_flags & 0x40000000 and bool(info.st_blocks)
            relative = str(path.relative_to(root))
            style, source, role = classify(relative) if kind == "midi" else ("", "", "")
            batch.append((relative, info.st_size, info.st_mtime_ns, kind, extension, available,
                          style, source, role))
            scanned += 1
            if len(batch) >= 2000:
                flush()
            if scanned % 50000 == 0:
                print(f"Inventoried {scanned:,} files", flush=True)
    flush()
    if not errors:
        db.execute("DELETE FROM files WHERE path NOT IN (SELECT path FROM observed)")
    db.execute("INSERT OR REPLACE INTO metadata VALUES ('inventory_errors', ?)", (str(len(errors)),))
    db.commit()
    for row in db.execute("""
        SELECT kind, count(*), sum(available), sum(size) FROM files GROUP BY kind ORDER BY kind
    """):
        print(*row, sep="\t")
    print(f"Inventory errors: {len(errors)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("database", type=Path)
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    if not root.is_dir():
        parser.error("collection root must be a directory")
    with sqlite3.connect(args.database) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript(SCHEMA)
        inventory(root, db)
