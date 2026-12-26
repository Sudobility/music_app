"""Retry archive failures with 7-Zip or The Unarchiver and merge recovered MIDI entries."""
import argparse
from collections import Counter
import json
from pathlib import Path
import resource
import shutil
import sqlite3
import subprocess
import tempfile
import zipfile
import zlib

from inventory import MIDI, classify
from run import MAX_BYTES, decode


def archive_listing(command, path):
    result = subprocess.run(
        [command, "l", "-slt", "-ba", "-sccUTF-8", "-p-", "--", str(path)],
        capture_output=True, text=True, errors="replace", timeout=45, check=True,
    )
    for block in result.stdout.strip().split("\n\n"):
        fields = dict(line.split(" = ", 1) for line in block.splitlines() if " = " in line)
        member = fields.get("Path", "")
        if (Path(member).suffix.lower() in MIDI and fields.get("Folder") != "+"
                and fields.get("Symbolic Link") is None and fields.get("Hard Link") is None):
            yield member, int(fields.get("Size", "0")), member


def unar_listing(path):
    result = subprocess.run(
        ["lsar", "-j", "-jss", "-nr", str(path)], capture_output=True, text=True, errors="replace",
        timeout=45, check=True,
    )
    for entry in json.loads(result.stdout).get("lsarContents", []):
        member = entry.get("XADFileName", "")
        if (Path(member).suffix.lower() in MIDI and not entry.get("XADIsDirectory")
                and not entry.get("XADIsEncrypted") and not entry.get("XADIsLink")):
            yield member, int(entry.get("XADFileSize", 0)), str(entry["XADIndex"])


def write_limit():
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_BYTES, MAX_BYTES))


def get_member(command, archive, member, stage, expected, use_unar):
    if not 0 < expected <= MAX_BYTES:
        return "empty or oversized archive entry"
    try:
        with stage.open("wb") as target:
            cmd = ([command, "-q", "-o", "-", "-k", "skip", "-nr", "-i", str(archive), member]
                   if use_unar else
                   [command, "x", "-so", "-spd", "-bd", "-p-", "--", str(archive), member])
            call = subprocess.run(cmd, stdout=target, stderr=subprocess.DEVNULL, timeout=30,
                                  preexec_fn=write_limit)
        if call.returncode or stage.stat().st_size != expected:
            return "archive fallback could not read member"
    except subprocess.TimeoutExpired:
        return "archive fallback member time limit"
    return None


def run(database, use_unar, retry_id=None):
    command = shutil.which("unar") if use_unar else (shutil.which("7zz") or shutil.which("7z"))
    if command is None:
        raise SystemExit("The selected archive fallback CLI is unavailable")
    table = "archive_unar_retry" if use_unar else "archive_retry"
    with sqlite3.connect(database, timeout=60) as db:
        root = Path(db.execute("SELECT value FROM metadata WHERE key='root'").fetchone()[0])
        db.execute(f"""CREATE TABLE IF NOT EXISTS {table} (
            id INTEGER PRIMARY KEY, recovered INTEGER NOT NULL, outcome TEXT NOT NULL
        )""")
        work = db.execute(f"""
            SELECT a.id,f.path,a.error FROM archive_status a JOIN files f USING(id)
            WHERE (a.error IS NOT NULL OR EXISTS (SELECT 1 FROM archive_members m
                WHERE m.archive_id=a.id AND json_extract(m.result,'$.error')
                LIKE 'cannot read archive entry%'))
            AND ((? IS NULL AND a.id NOT IN (SELECT id FROM {table})) OR a.id=?)
            ORDER BY a.id
        """, (retry_id, retry_id)).fetchall()
        counts = Counter()
        for identifier, relative, _ in work:
            try:
                members = list(unar_listing(root / relative) if use_unar
                               else archive_listing(command, root / relative))
            except (subprocess.SubprocessError, ValueError):
                db.execute(f"INSERT OR REPLACE INTO {table} VALUES (?,?,?)", (identifier, 0, "listing failed"))
                db.commit()
                counts["listing failed"] += 1
                continue
            existing = {
                name.replace("\\", "/"): (ordinal, result)
                for ordinal, name, result in db.execute(
                    "SELECT ordinal,path,result FROM archive_members WHERE archive_id=?", (identifier,)
                )
            }
            next_ordinal = max((ordinal for ordinal, _ in existing.values()), default=-1) + 1
            pending = []
            recovered = 0
            failed = 0
            with tempfile.TemporaryDirectory(prefix="moosiac-midi-7zip-") as work_dir:
                stage = Path(work_dir)
                for member, size, selector in members:
                    normalized = member.replace("\\", "/")
                    prior = existing.get(normalized)
                    if prior and "error" not in json.loads(prior[1]):
                        continue
                    ordinal = prior[0] if prior else next_ordinal
                    next_ordinal = max(next_ordinal, ordinal + 1)
                    dest = stage / f"entry-{ordinal}"
                    failure = get_member(
                        command, root / relative, selector, dest, size, use_unar
                    )
                    if failure:
                        failed += 1
                        if not prior:
                            style, source, role = classify(relative + "/" + member)
                            db.execute("INSERT OR IGNORE INTO archive_members VALUES (?,?,?,?,?,?,?)",
                                       (identifier, ordinal, member, style, source, role,
                                        json.dumps(dict(error=failure))))
                        continue
                    style, source, role = classify(relative + "/" + member)
                    st = dest.stat()
                    pending.append((ordinal, member, style, source, role, dest.name, st.st_size, st.st_mtime_ns))
                if pending:
                    rows = [(ordinal, file, size, mtime, source)
                            for ordinal, _, _, source, _, file, size, mtime in pending]
                    results = {index: value for value, index in decode(stage, rows, 60)}
                    for ordinal, name, style, source, role, *_ in pending:
                        encoded = results[ordinal]
                        recovered += "error" not in json.loads(encoded)
                        db.execute("INSERT OR REPLACE INTO archive_members VALUES (?,?,?,?,?,?,?)",
                                   (identifier, ordinal, name, style, source, role, encoded))
            outcome = "member reads remain" if failed else "completed listing"
            if not failed and not any("::" in name for name in existing):
                db.execute("UPDATE archive_status SET error=NULL WHERE id=?", (identifier,))
            db.execute(f"INSERT OR REPLACE INTO {table} VALUES (?,?,?)", (identifier, recovered, outcome))
            db.commit()
            counts[outcome] += 1
            counts["recovered MIDI"] += recovered
        print(dict(counts), flush=True)


def repair_zip_containers(database):
    """Salvage intact members from damaged ZIP copies without changing originals."""
    with sqlite3.connect(database, timeout=60) as db:
        root = Path(db.execute("SELECT value FROM metadata WHERE key='root'").fetchone()[0])
        db.execute("""CREATE TABLE IF NOT EXISTS archive_zip_repair (
            id INTEGER PRIMARY KEY, recovered INTEGER NOT NULL, outcome TEXT NOT NULL
        )""")
        work = db.execute("""SELECT f.id,f.path FROM archive_status a JOIN files f USING(id)
            WHERE a.error IS NOT NULL AND f.extension='.zip'
            AND f.id NOT IN (SELECT id FROM archive_zip_repair)""").fetchall()
        for identifier, relative in work:
            source_path = root / relative
            with source_path.open("rb") as stream:
                if stream.read(4) != b"PK\x03\x04":
                    db.execute("INSERT INTO archive_zip_repair VALUES (?,0,'non-ZIP header')", (identifier,))
                    db.commit()
                    continue
            with tempfile.TemporaryDirectory(prefix="moosiac-midi-zip-repair-") as directory:
                stage = Path(directory)
                local = stage / "original.zip"
                repaired = stage / "repaired.zip"
                shutil.copyfile(source_path, local)
                try:
                    subprocess.run(
                        ["zip", "-FF", str(local), "--out", str(repaired)], cwd=stage,
                        input=b"y\nq\n", capture_output=True, timeout=15,
                    )
                    container = zipfile.ZipFile(repaired)
                except (OSError, subprocess.TimeoutExpired, zipfile.BadZipFile):
                    db.execute("INSERT INTO archive_zip_repair VALUES (?,0,'recovery unsuccessful')",
                               (identifier,))
                    db.commit()
                    continue
                existing = {name: (ordinal, result) for ordinal, name, result in db.execute(
                    "SELECT ordinal,path,result FROM archive_members WHERE archive_id=?", (identifier,)
                )}
                next_ordinal = max((ordinal for ordinal, _ in existing.values()), default=-1) + 1
                rows = []
                files = {}
                seen = set()
                with container:
                    for member in container.infolist():
                        name = member.filename
                        if member.is_dir() or Path(name).suffix.lower() not in MIDI or name in seen:
                            continue
                        seen.add(name)
                        prior = existing.get(name)
                        if prior and "error" not in json.loads(prior[1]):
                            continue
                        if not 0 < member.file_size <= MAX_BYTES:
                            continue
                        try:
                            with container.open(member) as stream:
                                data = stream.read(member.file_size + 1)
                            if len(data) != member.file_size:
                                continue
                        except (RuntimeError, OSError, EOFError, zipfile.BadZipFile, zlib.error):
                            continue
                        ordinal = prior[0] if prior else next_ordinal
                        next_ordinal = max(next_ordinal, ordinal + 1)
                        file = stage / f"entry-{ordinal}"
                        file.write_bytes(data)
                        style, pack, role = classify(relative + "/" + name)
                        rows.append((ordinal, file.name, len(data), file.stat().st_mtime_ns, pack))
                        files[ordinal] = (name, style, pack, role)
                recovered = 0
                if rows:
                    for encoded, ordinal in decode(stage, rows, 60):
                        db.execute("INSERT OR REPLACE INTO archive_members VALUES (?,?,?,?,?,?,?)",
                                   (identifier, ordinal, *files[ordinal], encoded))
                        recovered += "error" not in json.loads(encoded)
                db.execute("INSERT INTO archive_zip_repair VALUES (?,?,?)",
                           (identifier, recovered, "readable members recovered" if recovered else "no new members"))
                db.commit()
        print(dict(db.execute("SELECT outcome,sum(recovered) FROM archive_zip_repair GROUP BY outcome")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--unar", action="store_true")
    parser.add_argument("--retry-id", type=int)
    parser.add_argument("--repair-zip", action="store_true")
    args = parser.parse_args()
    if args.repair_zip:
        repair_zip_containers(args.database)
    else:
        run(args.database, args.unar, args.retry_id)
