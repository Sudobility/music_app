"""Measure drum libraries that use Toontrack's extended General MIDI layout again.

Their clips sit on one track outside channel 10, with hi-hat articulations
outside the General MIDI kit notes. The extractor aliases those notes when
MOOSIAC_MIDI_VENDOR_MAPS is set. Outputs groove observations keyed by event stream.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import sqlite3

from run import decode

# Libraries where the layout leaves under 10% of attacks on notes it does not
# name. Drumkit From Hell keeps its own map. Latin Percussion, Jazz, Twisted Kit
# and Metalheads put 19% to 74% of their attacks on other notes.
LAYOUT = re.compile(r"^Toontrack/(?:EZD_POP#ROCK|N\.Y - AVATAR|MONSTER_MIDI_PACK(?:_2)?|EZX_(?:"
                    r"VINTAGE_ROCK|NASHVILLE|FUNKMASTERS|THE_CLASSIC|METAL!|INDIE_FOLK|METAL_MACHINE|"
                    r"AMERICANA|POP!|THE_BLUES|CLAUSTROPHOBIC|ROCK_SOLID|ELECTRONIC|COCKTAIL))$")


def candidates(db):
    seen = set()
    for row_id, path, size, mtime, source, style, use, raw in db.execute("""
        SELECT id,path,size,mtime,source,style,role,result FROM files
        WHERE kind='midi' AND available=1 AND result IS NOT NULL AND source LIKE 'Toontrack/%' ORDER BY path
    """):
        if not LAYOUT.search(source):
            continue
        row = json.loads(raw)
        if "error" in row or row.get("kitNotes") or not row.get("alternateKit") or row.get("meter") != "4/4":
            continue
        if row["equivalent"] in seen:
            continue
        seen.add(row["equivalent"])
        yield (row_id, path, size, mtime, source), (row["hash"], row["equivalent"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profiles", type=Path)
    parser.add_argument("--root", type=Path, help="read from a verified local copy of the collection")
    args = parser.parse_args()
    with sqlite3.connect(args.profiles, timeout=60) as db:
        root, = db.execute("SELECT value FROM metadata WHERE key='root'").fetchone()
        selected = list(candidates(db))
    hashes = {row[0]: digest for row, (digest, _) in selected}
    streams = {row[0]: stream for row, (_, stream) in selected}
    rows = [row for row, _ in selected]
    os.environ.update(MOOSIAC_MIDI_PATTERNS="1", MOOSIAC_MIDI_VENDOR_MAPS="1")
    chunks = [rows[i:i + 128] for i in range(0, len(rows), 128)]
    profiles, unread = {}, 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        for batch in pool.map(lambda chunk: decode(Path(args.root or root), chunk, 120), chunks):
            for raw, row_id in batch:
                result = json.loads(raw)
                unread += "error" in result
                measured = result.get("vendorObservations") or {}
                if measured.get("profiles") and result.get("hash") == hashes[row_id]:
                    profiles[streams[row_id]] = measured
    print(json.dumps(dict(requested=len(rows), unread=unread, profiles=profiles), separators=(",", ":")))


if __name__ == "__main__":
    main()
