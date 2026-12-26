"""Estimate common drum onsets within broad groove categories.

Outputs only aggregates. Original event sequences stay in the MIDI collection.
"""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import random
import sqlite3
import statistics
import subprocess
import tempfile

EXTRACTOR = Path(__file__).resolve().parents[1] / "midi-pattern-pilot" / "extract.ts"
CATEGORIES = {
    "funk": ("sixteenthBackbeat", "backbeat"),
    "rock": ("backbeat", "sixteenthBackbeat"),
    "jazz": ("swingRide",),
    "blues": ("backbeat",),
    "house": ("four",),
    "disco": ("four",),
    "hipHop": ("backbeat", "sixteenthBackbeat"),
    "drumAndBass": ("backbeat", "sixteenthBackbeat"),
    "speedGarage": ("four", "backbeat"),
    "breakbeatHouse": ("backbeat", "sixteenthBackbeat"),
}
# Packs with explicit genre labels are informative even when no second
# collection has enough GM-compatible files to measure that particular groove.
PACK_SPECIFIC = {"drumAndBass", "speedGarage", "breakbeatHouse"}
PATTERN_NAMES = {
    "funk": {"backbeat": "Funk pocket", "sixteenthBackbeat": "Sixteenth-hat funk pocket"},
    "rock": {"backbeat": "Straight rock pocket", "sixteenthBackbeat": "Driving rock pocket"},
    "jazz": {"swingRide": "Ride-led swing pocket"},
    "blues": {"backbeat": "Blues backbeat pocket"},
    "house": {"four": "Four-beat house pocket"},
    "disco": {"four": "Four-beat disco pocket"},
    "hipHop": {"backbeat": "Hip-hop backbeat", "sixteenthBackbeat": "Sixteenth-hat hip-hop backbeat"},
    "drumAndBass": {"backbeat": "Drum and bass broken pocket", "sixteenthBackbeat": "Rolling drum and bass pocket"},
    "speedGarage": {"four": "Four-beat garage pocket"},
    "breakbeatHouse": {"backbeat": "Broken-kick club pocket"},
}


def catalog(genres):
    """Turn broad probabilities into a small set of anchors and optional grid points."""
    def anchors(category):
        if category == "four":
            return dict(kick=[0, 480, 960, 1440])
        if category == "swingRide":
            return dict(ride=[0, 480, 960, 1440])
        return dict(kick=[0], snare=[480, 1440])

    result = {}
    for style, categories in genres.items():
        for category, profile in categories.items():
            name = PATTERN_NAMES[style].get(category)
            if name is None:
                continue
            required = anchors(category)
            optional = {}
            for role in ("kick", "snare", "hat", "openHat", "pedal"):
                if role == "kick" and category == "four":
                    continue
                candidates = []
                for grid in range(16):
                    tick = grid * 120
                    freq = profile["rates"].get(f"{role}{grid}", 0)
                    if freq >= 26 and tick not in required.get(role, ()):
                        candidates.append((freq, tick))
                if role == "hat" and category == "sixteenthBackbeat":
                    candidates = [item for item in candidates if item[1] % 240]
                selected = sorted(candidates, key=lambda item: (-item[0], item[1]))[:4]
                if selected:
                    optional[role] = sorted(tick for _, tick in selected)
            result.setdefault(style, []).append(dict(
                name=name, category=category, anchors=required, optional=optional,
                evidence={key: profile[key] for key in ("files", "bars", "packs")},
                **({"bass": profile["bass"]} if "bass" in profile else {}),
            ))
    return result


def samples(db):
    rng = random.Random(42)
    for style in CATEGORIES:
        packs = defaultdict(list)
        for path, size, mtime, source, signature in db.execute("""
            SELECT path,size,mtime,source,json_extract(result,'$.equivalent')
            FROM files
            WHERE style=? AND role!='fill' AND json_extract(result,'$.kitNotes')>0
            AND json_extract(result,'$.observations.bars')>0
            AND json_extract(result,'$.drums.mappedHits')*2>=json_extract(result,'$.drums.hits')
            ORDER BY path
        """, (style,)):
            packs[source].append(dict(path=path, size=size, mtime=mtime, source=source,
                                      style=style, signature=signature))
        signatures = set()
        for options in packs.values():
            rng.shuffle(options)
            used = 0
            for row in options:
                if row["signature"] in signatures:
                    continue
                signatures.add(row["signature"])
                yield row
                used += 1
                if used >= 48:
                    break


def extract(root, rows):
    with tempfile.TemporaryDirectory(prefix="moosiac-pattern-data-") as folder:
        manifest = Path(folder) / "sample.json"
        manifest.write_text(json.dumps(dict(root=root, sample=rows)))
        result = subprocess.run(
            ["bun", str(EXTRACTOR), str(manifest)], capture_output=True, text=True, check=True,
            env=os.environ | {"MOOSIAC_MIDI_PATTERNS": "1"}, timeout=90,
        )
    return [(rows[row.pop("index")], row) for row in map(json.loads, result.stdout.splitlines())]


def summarize(rows):
    grouped = defaultdict(lambda: defaultdict(list))
    for entry, result in rows:
        if result.get("meter") != "4/4" or result.get("meterConflict") or not result.get("kitNotes"):
            continue
        observations = result.get("observations") or {}
        for category, counts in observations.get("profiles", {}).items():
            if category in CATEGORIES[entry["style"]]:
                grouped[(entry["style"], category)][entry["source"]].append(counts)
    output = {}
    for (style, category), packs in sorted(grouped.items()):
        packs = {name: files for name, files in packs.items() if len(files) >= 3}
        files = [row for group in packs.values() for row in group]
        bars = sum(row["bars"] for row in files)
        if len(files) < 8 or bars < 24 or len(packs) < (1 if style in PACK_SPECIFIC else 2):
            continue
        keys = sorted(set().union(*(row["hits"] for row in files)))
        rates = {
            key: round(100 * statistics.mean(
                statistics.mean(row["hits"].get(key, 0) / row["bars"] for row in group)
                for group in packs.values()
            ))
            for key in keys
        }
        paired = [[row for row in group if row.get("bassAttacks", 0) >= 8] for group in packs.values()]
        paired = [group for group in paired if len(group) >= 3]
        paired_files = [row for group in paired for row in group]
        bass_bars = sum(row["bassBars"] for row in paired_files)
        bass = {}
        if len(paired) >= 2 and len(paired_files) >= 10 and bass_bars >= 32:
            source_means = [statistics.mean(row["pairedAttacks"] / row["bassAttacks"] for row in group)
                            for group in paired]
            bass = {"bass": dict(files=len(paired_files), bars=bass_bars, packs=len(paired),
                                 alignedPercent=round(100 * statistics.median(source_means)))}
        output.setdefault(style, {})[category] = dict(
            files=len(files), bars=bars, packs=len(packs), rates=rates
        ) | bass
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--catalog", action="store_true")
    options = parser.parse_args()
    with sqlite3.connect(options.database) as db:
        root = db.execute("SELECT value FROM metadata WHERE key='root'").fetchone()[0]
        rows = list(samples(db))
    chunks = [rows[start:start+192] for start in range(0, len(rows), 192)]
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda chunk: extract(root, chunk), chunks))
    genres = summarize(item for part in results for item in part)
    print(json.dumps(dict(seed=42, sampled=len(rows),
                          genres=catalog(genres) if options.catalog else genres), indent=2))


if __name__ == "__main__":
    main()
