"""Measure locally available mapped kit takes and named transition clips."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
from pathlib import Path
import sqlite3
from statistics import median

from filename_variations import read_families, series_label, TRANSITIONS
from run import decode


def mapped_banks(db):
    banks = defaultdict(dict)
    for path, take, digest, event, style, feel, purpose, meter in db.execute("""
        SELECT path,take,hash,event_hash,genre,groove,purpose,meter_hint
        FROM intents WHERE archived=0 AND source='Toontrack/EZX_DRUMKIT_FROM_HELL'
          AND meter='4/4' AND event_hash IS NOT NULL ORDER BY path
    """):
        if purpose in TRANSITIONS or meter not in (None, "4/4") or style != "heavyMetal":
            continue
        parts = path.casefold().split("/")
        library = next((i for i, part in enumerate(parts) if part.endswith("@ezx_drumkit_from_hell")), -1)
        if library < 0:
            continue
        bank = "/".join(parts[library:-1])
        if not re.search(r"/\d+@_?groove[ _-]*\d+(?:/|$)", bank):
            continue
        # The bank location and full take filename disambiguate similarly
        # numbered grooves in other folders and collapse mirrored paths.
        key = parts[-1]
        banks[bank].setdefault((key, event), (key, digest, event, style, feel, purpose, "directory", meter))
    return {bank: list(rows.values()) for bank, rows in banks.items()
            if len({row[2] for row in rows.values()}) >= 2 and len({row[0] for row in rows.values()}) >= 2}


def inputs(db, families, banks):
    family_events = {}
    by_hash = defaultdict(set)
    for events, aliases in families.items():
        for rows in aliases.values():
            style = series_label(rows, 3)
            purposes = {row[5] for row in rows if row[5] in TRANSITIONS}
            if not style or len(purposes) != 1:
                continue
            purpose, = purposes
            family_events.setdefault(events, set()).add((style, purpose))
            for row in rows:
                if row[5] == purpose:
                    by_hash[row[1]].add((events, row[2]))

    eligible = {row[1] for rows in banks.values() for row in rows}
    targets = defaultdict(set)
    paths = {}
    for path, digest, event, style, purpose, source in db.execute("""
        SELECT path, hash, event_hash, genre, purpose, source FROM intents
        WHERE archived=0 AND hash IS NOT NULL AND (meter_hint IS NULL OR meter_hint='4/4')
          AND (source='Toontrack/EZX_DRUMKIT_FROM_HELL' OR (is_pack=1
               AND purpose IN ('fill','intro','ending','break')))
        ORDER BY path
    """):
        mapped = source == "Toontrack/EZX_DRUMKIT_FROM_HELL" and digest in eligible
        if purpose == "fill" and digest in by_hash:
            for events, _ in by_hash[digest]:
                targets[digest].update((events, event, *label) for label in family_events[events]
                                       if label[1] == purpose and len(family_events[events]) == 1)
        elif style and purpose in {"intro", "ending", "break"}:
            targets[digest].add((None, event, style, purpose))
        # Every labeled fill also counts once toward its genre's fill shapes.
        if style and purpose == "fill":
            targets[digest].add((None, event, style, purpose))
        if (mapped or digest in targets) and (digest not in paths or mapped):
            paths[digest] = path
    return paths, targets


def transition_catalog(results, targets):
    per_family = defaultdict(dict)
    standalone = defaultdict(dict)
    for digest, result in results.items():
        if not (profiles := result.get("transitions")):
            continue
        for family, event, style, purpose in targets.get(digest, ()):
            window = {"intro": "start", "ending": "end"}.get(purpose, "clip")
            profile = profiles[window]
            if not profile or (purpose != "ending" and profile["attacks"] < 3):
                continue
            if family is None:
                standalone[(style, purpose)][event] = profile
            else:
                per_family[(style, purpose, family)][event] = profile

    def shape(profiles):
        span = median(p["beats"] for p in profiles)
        density = median(p["attacksPerBeat"] if p["attacks"] > 1 else 1 for p in profiles)
        return ("short" if span <= 2 else "bar" if span <= 4 else "twoBars",
                "sparse" if density < 2 else "steady" if density < 3.5 else "dense")

    counts = defaultdict(Counter)
    for (style, purpose, _), takes in per_family.items():
        if len(takes) >= 2:
            counts[(style, purpose)][shape(takes.values())] += 1
    catalog = defaultdict(dict)
    for (style, purpose), options in sorted(counts.items()):
        catalog[style][purpose] = [dict(span=span, density=density, families=count)
                                  for (span, density), count in sorted(options.items())]
    for (style, purpose), clips in sorted(standalone.items()):
        if purpose == "fill":
            # With enough labeled fills, their common shapes replace the family estimate.
            shapes = Counter(shape([profile]) for profile in clips.values())
            floor = max(5, 0.15 * len(clips))
            options = [dict(span=span, density=density, clips=count)
                       for (span, density), count in shapes.most_common() if count >= floor]
            if len(clips) >= 20 and options:
                catalog[style][purpose] = options
        elif len(clips) >= 3:
            span, density = shape(clips.values())
            catalog[style][purpose] = [dict(span=span, density=density, clips=len(clips))]
    return dict(catalog)


def selection(filename_index, inventory):
    """The clips to measure, as extractor rows keyed by content hash."""
    with sqlite3.connect(filename_index) as db:
        banks = mapped_banks(db)
        paths, targets = inputs(db, read_families(filename_index), banks)
    with sqlite3.connect(inventory) as db:
        root, = db.execute("SELECT value FROM metadata WHERE key='root'").fetchone()
        by_path = {path: digest for digest, path in paths.items()}
        rows = [(by_path[path], path, size, mtime, source) for path, size, mtime, source
                in db.execute("SELECT path,size,mtime,source FROM files WHERE kind='midi' AND available=1")
                if path in by_path]
    return root, rows, paths, targets, banks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("filename_index", type=Path)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("--root", type=Path, help="read from a verified local copy of the collection")
    args = parser.parse_args()
    root, rows, paths, targets, banks = selection(args.filename_index, args.inventory)
    root = args.root or root
    os.environ.update(MOOSIAC_MIDI_PATTERNS="1", MOOSIAC_MIDI_FAMILY_PROFILES="1")
    chunks = [rows[i:i + 128] for i in range(0, len(rows), 128)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        batches = pool.map(lambda chunk: decode(Path(root), chunk, 90), chunks)
        results = {}
        for batch in batches:
            for raw, expected in batch:
                result = json.loads(raw)
                if result.get("hash") == expected:
                    results[expected] = result
    mapped = {digest: r["mappedKitObservations"] for digest, r in sorted(results.items())
              if (r.get("mappedKitObservations") or {}).get("profiles")}
    print(json.dumps(dict(requested=len(paths), verified=len(results), mapped=mapped,
                          banks=banks, transitions=transition_catalog(results, targets)), indent=2))


if __name__ == "__main__":
    main()
