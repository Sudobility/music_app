"""Read MIDI entries in local archives without unpacking their paths onto disk."""
import argparse
import ctypes as c
import json
from pathlib import Path
import sqlite3
import stat
import tempfile

from inventory import ARCHIVES, MIDI, classify
from run import MAX_BYTES, decode

MAX_ARCHIVE_EXPANSION = 256 * 1024 * 1024
ENTRY_LIMIT = 20_000


class ArchiveError(Exception):
    pass


def library():
    lib = c.CDLL("/usr/lib/libarchive.2.dylib")
    api = {
        "archive_read_new": (c.c_void_p, []),
        "archive_read_support_filter_all": (c.c_int, [c.c_void_p]),
        "archive_read_support_format_all": (c.c_int, [c.c_void_p]),
        "archive_read_open_filename": (c.c_int, [c.c_void_p, c.c_char_p, c.c_size_t]),
        "archive_read_next_header": (c.c_int, [c.c_void_p, c.POINTER(c.c_void_p)]),
        "archive_read_data": (c.c_ssize_t, [c.c_void_p, c.c_void_p, c.c_size_t]),
        "archive_read_free": (c.c_int, [c.c_void_p]),
        "archive_error_string": (c.c_char_p, [c.c_void_p]),
        "archive_entry_pathname": (c.c_char_p, [c.c_void_p]),
        "archive_entry_size": (c.c_longlong, [c.c_void_p]),
        "archive_entry_filetype": (c.c_uint, [c.c_void_p]),
        "archive_entry_hardlink": (c.c_char_p, [c.c_void_p]),
    }
    for name, (returns, arguments) in api.items():
        function = getattr(lib, name)
        function.restype, function.argtypes = returns, arguments
    return lib


def entries(lib, path, staging, budget, prefix="", depth=0):
    archive = lib.archive_read_new()
    if not archive:
        raise ArchiveError("archive reader allocation failed")

    def failure(label):
        detail = lib.archive_error_string(archive) or b"unknown archive error"
        return ArchiveError(f"{label}: {detail.decode(errors='replace')}")

    def materialize(destination, expected):
        buffer = c.create_string_buffer(65536)
        with destination.open("wb") as stream:
            actual = 0
            while True:
                length = lib.archive_read_data(archive, buffer, len(buffer))
                if length == 0:
                    break
                if length < 0:
                    raise failure("cannot read archive entry")
                actual += length
                budget[0] -= length
                if actual > MAX_BYTES or budget[0] < 0:
                    raise ArchiveError("archive expansion limit")
                stream.write(buffer.raw[:length])
        if actual != expected:
            raise ArchiveError("archive member size mismatch")

    try:
        lib.archive_read_support_filter_all(archive)
        lib.archive_read_support_format_all(archive)
        if lib.archive_read_open_filename(archive, bytes(path), 65536) != 0:
            raise failure("cannot open archive")
        entry = c.c_void_p()
        while True:
            status = lib.archive_read_next_header(archive, c.byref(entry))
            if status == 1:
                break
            if status < -20:
                raise failure("cannot read archive header")
            budget[1] -= 1
            if budget[1] < 0:
                raise ArchiveError("archive entry limit")
            if lib.archive_entry_filetype(entry) != stat.S_IFREG or lib.archive_entry_hardlink(entry):
                continue
            raw = lib.archive_entry_pathname(entry)
            name = prefix + (raw or b"").decode(errors="replace")
            extension = Path(name).suffix.lower()
            if extension not in MIDI and extension not in ARCHIVES:
                continue
            size = lib.archive_entry_size(entry)
            if not 0 < size <= MAX_BYTES:
                yield name, None, "empty or oversized archive entry"
                continue
            if extension in ARCHIVES and depth >= 3:
                yield name, None, "nested archive depth limit"
                continue
            # Counter-based paths avoid trusting filenames or links in an archive.
            child = staging / f"entry-{budget[1]}"
            try:
                materialize(child, size)
            except ArchiveError as error:
                yield name, None, str(error)
                continue
            if extension in ARCHIVES:
                try:
                    yield from entries(lib, child, staging, budget, name + "::", depth + 1)
                except ArchiveError as error:
                    yield name, None, str(error)
                child.unlink()
            else:
                yield name, child, None
    finally:
        lib.archive_read_free(archive)


def run(database):
    lib = library()
    with sqlite3.connect(database, timeout=60) as db:
        root = Path(db.execute("SELECT value FROM metadata WHERE key='root'").fetchone()[0])
        db.executescript("""
          CREATE TABLE IF NOT EXISTS archive_status (id INTEGER PRIMARY KEY, error TEXT);
          CREATE TABLE IF NOT EXISTS archive_members (
            archive_id INTEGER NOT NULL, ordinal INTEGER NOT NULL, path TEXT NOT NULL,
            style TEXT NOT NULL, source TEXT NOT NULL, role TEXT NOT NULL, result TEXT NOT NULL,
            PRIMARY KEY(archive_id, ordinal)
          );
        """)
        work = db.execute("""
            SELECT id,path FROM files WHERE kind='archive' AND available=1
            AND id NOT IN (SELECT id FROM archive_status) ORDER BY id
        """).fetchall()
        for position, (identifier, relative) in enumerate(work, 1):
            error = None
            with tempfile.TemporaryDirectory(prefix="moosiac-midi-archive-") as folder:
                stage = Path(folder)
                pending = []
                outputs = []

                def flush():
                    rows = [(index, file.name, file.stat().st_size, file.stat().st_mtime_ns, source)
                            for index, _, file, _, source, _ in pending]
                    results = {index: encoded for encoded, index in decode(stage, rows, 60)}
                    for index, name, file, style, source, role in pending:
                        outputs.append((identifier, index, name, style, source, role, results[index]))
                        file.unlink()
                    pending.clear()

                budget = [MAX_ARCHIVE_EXPANSION, ENTRY_LIMIT]
                try:
                    for index, (name, file, issue) in enumerate(entries(lib, root / relative, stage, budget)):
                        style, source, role = classify(relative + "/" + name)
                        if issue:
                            outputs.append((identifier, index, name, style, source, role, json.dumps({"error": issue})))
                        else:
                            pending.append((index, name, file, style, source, role))
                        if len(pending) >= 128:
                            flush()
                except (ArchiveError, OSError) as problem:
                    error = str(problem)
                if pending:
                    flush()
                if outputs:
                    db.executemany("INSERT OR REPLACE INTO archive_members VALUES (?,?,?,?,?,?,?)", outputs)
                db.execute("INSERT OR REPLACE INTO archive_status VALUES (?,?)", (identifier, error))
                db.commit()
            if position % 50 == 0 or position == len(work):
                print(f"Checked {position:,}/{len(work):,} archives", flush=True)
        print("Archive inventory and MIDI extraction finished", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    run(parser.parse_args().database)
