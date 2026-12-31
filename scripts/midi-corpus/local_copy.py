"""Extract the files a pass needs from a local archive of the collection.

Each file is checked against the SHA-256 recorded in the profile database and
given its recorded modification time, so the extractor accepts it as unchanged.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile

import family_supplement
import style_cells
import vendor_supplement


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profiles", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("--vendor", action="store_true", help="the vendor_supplement.py candidates")
    parser.add_argument("--family", nargs=2, type=Path, metavar=("FILENAME_INDEX", "INVENTORY"),
                        help="the family_supplement.py clips")
    args = parser.parse_args()
    if args.family:
        # These rows carry their content hash in place of a row id.
        rows = family_supplement.selection(*args.family)[1]
        hashes = {row[0]: row[0] for row in rows}
    else:
        with sqlite3.connect(args.profiles, timeout=60) as db:
            rows = [row for row, _ in (vendor_supplement if args.vendor else style_cells).candidates(db)]
            hashes = {row_id: json.loads(raw)["hash"] for row_id, raw in db.execute(
                "SELECT id,result FROM files WHERE kind='midi' AND result IS NOT NULL")}
    wanted = [row for row in rows if not (args.root / row[1]).exists()]
    args.root.mkdir(parents=True, exist_ok=True)
    if wanted:
        with tempfile.NamedTemporaryFile("w", suffix=".txt") as listing:
            # The list holds patterns, so literal brackets and wildcards are escaped.
            listing.write("".join(
                "".join("\\" + c if c in "[]*?\\" else c for c in row[1]) + "\n" for row in wanted))
            listing.flush()
            subprocess.run(["bsdtar", "-x", "-f", str(args.archive), "-C", str(args.root), "-T", listing.name],
                           capture_output=True, check=False)
    verified = 0
    for row_id, path, size, mtime, _ in rows:
        target = args.root / path
        if not target.exists():
            continue
        if target.stat().st_size == size and hashlib.sha256(target.read_bytes()).hexdigest() == hashes[row_id]:
            os.utime(target, ns=(mtime, mtime))
            verified += 1
        else:
            target.unlink()
    print(json.dumps(dict(candidates=len(rows), verified=verified)))


if __name__ == "__main__":
    main()
