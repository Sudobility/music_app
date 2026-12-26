"""Decode indexed MIDI files in checkpointed batches with independent workers."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import time

EXTRACT = Path(__file__).resolve().parents[1] / "midi-pattern-pilot" / "extract.ts"
MAX_BYTES = 32 * 1024 * 1024


def decode(root, rows, timeout):
    payload = [dict(path=path, size=size, mtime=mtime, source=source)
               for _, path, size, mtime, source in rows]
    try:
        with tempfile.TemporaryDirectory(prefix="moosiac-midi-batch-") as work:
            manifest = Path(work) / "batch.json"
            manifest.write_text(json.dumps(dict(root=str(root), sample=payload)))
            run = subprocess.run(
                ["bun", str(EXTRACT), str(manifest)],
                capture_output=True, text=True, timeout=timeout, check=True,
                env=os.environ | {"MOOSIAC_MIDI_MAX_BYTES": str(MAX_BYTES), "MOOSIAC_MIDI_CORPUS": "1"},
            )
        by_index = {}
        for line in run.stdout.splitlines():
            result = json.loads(line)
            by_index[result.pop("index")] = result
        if set(by_index) != set(range(len(rows))):
            raise ValueError("incomplete extractor output")
        return [(json.dumps(by_index[i], separators=(",", ":")), row[0])
                for i, row in enumerate(rows)]
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError, ValueError) as error:
        if len(rows) > 1:
            mid = len(rows) // 2
            return decode(root, rows[:mid], timeout) + decode(root, rows[mid:], timeout)
        reason = "worker time limit" if isinstance(error, subprocess.TimeoutExpired) else "worker failed"
        return [(json.dumps({"error": reason}), rows[0][0])]


def run(database, workers, chunk, timeout):
    started = time.monotonic()
    with sqlite3.connect(database, timeout=60) as db, ThreadPoolExecutor(workers) as pool:
        root = db.execute("SELECT value FROM metadata WHERE key='root'").fetchone()[0]
        version = db.execute("SELECT value FROM metadata WHERE key='result_version'").fetchone()
        expected_version = "corpus-profiles-v2" if os.environ.get("MOOSIAC_MIDI_FULL_PROFILES") == "1" else "corpus-v1"
        if version and version[0] != expected_version:
            raise SystemExit("Extractor version differs from the existing results")
        db.execute("INSERT OR IGNORE INTO metadata VALUES ('result_version',?)", (expected_version,))
        db.execute("""UPDATE files SET result='{"error":"byte limit exceeded"}'
                      WHERE kind='midi' AND available=1 AND result IS NULL AND size>?""", (MAX_BYTES,))
        db.commit()
        total = db.execute("""SELECT count(*) FROM files
                              WHERE kind='midi' AND available=1 AND result IS NULL""").fetchone()[0]
        done = 0
        next_log = 5000
        print(f"{total:,} locally available MIDI files pending", flush=True)
        futures = []
        after = -1
        while True:
            while len(futures) < workers:
                rows = db.execute("""
                    SELECT id,path,size,mtime,source FROM files
                    WHERE kind='midi' AND available=1 AND result IS NULL AND id>?
                    ORDER BY id LIMIT ?
                    """, (after, chunk)).fetchall()
                if not rows:
                    break
                after = rows[-1][0]
                futures.append(pool.submit(decode, root, rows, timeout))
            if not futures:
                break
            result = futures.pop(0).result()
            db.executemany("UPDATE files SET result=? WHERE id=?", result)
            db.commit()
            done += len(result)
            if done >= next_log:
                elapsed = time.monotonic() - started
                print(f"{done:,}/{total:,} attempted  ·  {done / elapsed:,.0f}/s", flush=True)
                next_log += 5000
        print(f"Finished {done:,} files in {time.monotonic() - started:.1f}s", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--batch", type=int, default=512)
    parser.add_argument("--timeout", type=float, default=60)
    args = parser.parse_args()
    if min(args.workers, args.batch, args.timeout) <= 0:
        parser.error("workers, batch and timeout must be positive")
    run(args.database, args.workers, args.batch, args.timeout)
