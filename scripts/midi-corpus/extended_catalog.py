"""Compile kit, meter, and accompaniment profiles from unique local takes."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sqlite3
from statistics import median

from run import decode

ACCOMPANIMENT = {"rock", "pop", "funk", "jazz", "blues", "country", "hipHop",
                 "heavyMetal", "soul", "samba", "reggae", "disco", "salsa", "bossaNova"}
LATIN = {"salsa", "mambo", "samba", "bossaNova", "chaChaCha", "cubanRumba", "latinBolero"}
MAP_SOURCES = {"Toontrack/EZX_JAZZ", "Toontrack/EZX_VINTAGE_ROCK"}


def candidates(database):
    pools = defaultdict(dict)
    with sqlite3.connect(database) as db:
        root, = db.execute("SELECT value FROM metadata WHERE key='root'").fetchone()
        for path, size, mtime, style, source, role, data in db.execute("""
            SELECT path,size,mtime,style,source,role,result FROM files
            WHERE kind='midi' AND available=1 AND role!='fill' AND result IS NOT NULL AND (
                style IN ('rock','pop','funk','jazz','blues','country','hipHop','heavyMetal','soul',
                          'samba','reggae','disco','salsa','mambo','bossaNova','chaChaCha','cubanRumba','latinBolero',
                          'jazzWaltz','waltz') OR source IN ('Toontrack/EZX_JAZZ','Toontrack/EZX_VINTAGE_ROCK')
                OR path LIKE '%6#8%' OR path LIKE '%6-8%' OR (source='Toontrack/JAZZ' AND path LIKE '%clave%')) ORDER BY path
        """):
            result = json.loads(data)
            if not result.get("hash"):
                continue
            meter = result.get("meter") or result.get("inferredMeter")
            programs = result.get("programs", [])
            is_clave_reference = source == "Toontrack/JAZZ" and any(
                cue in Path(path).name.casefold() for cue in ("son clave", "rumba clave"))
            if is_clave_reference and meter == "4/4":
                style = "salsa" if "son clave" in Path(path).name.casefold() else "cubanRumba"
                target = ("claveReference", style, meter)
            elif meter in {"3/4", "6/8"} and (result.get("kitNotes") or source in MAP_SOURCES):
                target = ("meter", style, meter)
            elif source == "Toontrack/EZX_VINTAGE_ROCK" and "brush" in path.casefold():
                target = ("brush", "jazz", "4/4")
            elif style in LATIN and result.get("kitNotes"):
                target = ("latin", style, meter)
            elif role == "arrangement" and style in ACCOMPANIMENT and any(24 <= p <= 39 for p in programs):
                target = ("accompaniment", style, meter)
            else:
                continue
            pools[target].setdefault(result.get("equivalent", result["hash"]),
                                     (result["hash"], path, size, mtime, source, style))
    rows = {}
    for target, entries in pools.items():
        limit = 350 if target[0] == "accompaniment" else 2500
        for signature in sorted(entries)[:limit]:
            row = entries[signature]
            rows[row[0]] = row
    return Path(root), list(rows.values())


def summarize(results):
    accompaniment = defaultdict(list)
    meters = defaultdict(Counter)
    for style, result in results:
        for role, measures in result.get("accompaniment", {}).items():
            accompaniment[(style, role)].append(measures)
        kit = result.get("specialtyKit")
        if not kit:
            continue
        for category, bars in kit["counts"].items():
            if not bars:
                continue
            if category.startswith(("son", "rumba")) and style not in LATIN:
                continue
            genre = ("jazzWaltz" if style in {"jazz", "jazzWaltz"} else "waltz") if category == "waltz" else style
            if category == "brushes":
                genre = "jazz"
            if genre == "unknown":
                continue
            if category == "compound" and genre not in ACCOMPANIMENT | {"jazzWaltz", "waltz"}:
                continue
            if 2 * bars < kit["bars"] and not category.startswith(("son", "rumba")):
                continue
            meters[(genre, category)]["files"] += 1
            meters[(genre, category)]["bars"] += bars

    roles = defaultdict(dict)
    for (style, role), rows in sorted(accompaniment.items()):
        if len(rows) < 8 or style not in ACCOMPANIMENT:
            continue
        with_kit = [r for r in rows if r["kit"]]
        data = dict(files=len(rows), offbeat=round(100 * median(r["offbeats"] / r["attacks"] for r in rows)))
        if role == "guitar":
            data["chords"] = round(100 * median(r["chordAttacks"] / r["attacks"] for r in rows))
        if role == "bass" and len(with_kit) >= 8:
            data["kickAlignment"] = round(100 * median(r["aligned"] / r["attacks"] for r in with_kit))
        roles[style][role] = data
    grooves = defaultdict(dict)
    clave = defaultdict(dict)
    for (genre, category), evidence in sorted(meters.items()):
        if category.startswith(("son", "rumba")):
            clave[genre][category] = evidence
        elif evidence["files"] >= 3 and evidence["bars"] >= (3 if category == "brushes" else 8):
            grooves[genre][category] = evidence
    return dict(accompaniment=roles, specialties=grooves, claveReferences=clave)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    args = parser.parse_args()
    root, rows = candidates(args.inventory)
    styles = {row[0]: row[-1] for row in rows}
    os.environ["MOOSIAC_MIDI_EXTENDED_PROFILES"] = "1"
    chunks = [[row[:5] for row in rows[i:i + 128]] for i in range(0, len(rows), 128)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        batches = pool.map(lambda chunk: decode(root, chunk, 90), chunks)
        results = []
        for batch in batches:
            for data, digest in batch:
                result = json.loads(data)
                if result.get("hash") == digest:
                    results.append((styles[digest], result))
    print(json.dumps(dict(requested=len(rows), verified=len(results), **summarize(results)), indent=2))


if __name__ == "__main__":
    main()
