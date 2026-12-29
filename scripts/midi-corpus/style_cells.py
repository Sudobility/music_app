"""Measure a recurring percussion cell for styles the backbeat classifier cannot describe.

Each labeled 4/4 kit is reduced to the share of its bars in which a percussion
role attacks a sixteenth or swung eighth. Outputs only aggregates.
"""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import sqlite3
from statistics import mean

from expand_catalog import gm_layout_packs
from run import decode

TOKEN = r"(?:^|[/ _@.-])(?:{})(?:[/ _@.-]|$)"
# Labels match a folder or file name. A dance name in a title is usually the dance.
STYLES = {
    "samba": ("Samba", r"samba"),
    "bossaNova": ("Bossa nova", r"bossa"),
    "salsa": ("Salsa", r"salsa|mambo|montuno|songo"),
    "chaChaCha": ("Cha-cha-cha", r"cha[- _]?cha"),
    "cubanRumba": ("Rumba", r"rh?umba"),
    "latinBolero": ("Bolero", r"bolero"),
    "tango": ("Tango", r"tango"),
    "reggae": ("Reggae", r"reggae"),
    "march": ("March", TOKEN.format("march(?:es)?") + "|进行曲"),
    "swing": ("Swing", r"big[ _-]*band|(?:^|[/@])swing(?:/|$)"),
    "bebop": ("Bebop", r"be-?bop"),
    "gospel": ("Gospel", r"gospel|spiritual"),
    "trance": ("Trance", TOKEN.format("trance")),
    "bollywood": ("Bollywood", r"bollywood|hindi"),
    "edm": ("Dance", r"(?:^|/)[^/]*(?:\bedm\b|eurodance|\bdance\b|舞曲)[^/]*/"),
}
STYLES = {key: (name, re.compile(pattern, re.I)) for key, (name, pattern) in STYLES.items()}
ROLES = ("kick", "snare", "stick", "clap", "hat", "openHat", "pedal", "ride", "tom", "tambourine",
         "cowbell", "bongo", "conga", "timbale", "agogo", "shaker", "guiro", "clave", "woodblock",
         "cuica", "triangle")
CORE, OPTIONAL = 60, 25


def candidates(db):
    packs = gm_layout_packs(db)
    seen = set()
    for row_id, path, size, mtime, source, use, raw in db.execute("""
        SELECT id,path,size,mtime,source,role,result FROM files
        WHERE kind='midi' AND available=1 AND result IS NOT NULL ORDER BY path
    """):
        lower = path.lower()
        styles = [key for key, (_, regex) in STYLES.items() if regex.search(lower)]
        if not styles or use == "fill":
            continue
        row = json.loads(raw)
        if "error" in row or row.get("meter") != "4/4" or row.get("meterChanges") or row.get("meterConflict"):
            continue
        if not (row.get("kitNotes") or (row.get("alternateKit") and source in packs)):
            continue
        # Equivalent exports and mirrored roots are a single vote.
        if row["equivalent"] in seen:
            continue
        seen.add(row["equivalent"])
        yield (row_id, path, size, mtime, source), styles


def tick(key):
    role, swung, index = re.fullmatch(r"([a-zA-Z]+?)(S?)(\d+)", key).groups()
    return role, int(index) * 480 + 320 if swung else int(index) * 120


def cells(measured):
    catalog, rejected = {}, {}
    for style, packs in sorted(measured.items()):
        packs = {name: rows for name, rows in packs.items() if len(rows) >= 3}
        rows = [row for pack in packs.values() for row in pack]
        bars = sum(row["bars"] for row in rows)
        evidence = dict(files=len(rows), bars=bars, packs=len(packs))
        if len(rows) < 10 or bars < 32 or len(packs) < 2:
            rejected[style] = evidence | {"reason": "evidence gate"}
            continue
        keys = set().union(*(row["hits"] for row in rows))
        rates = defaultdict(dict)
        for key in keys:
            role, position = tick(key)
            rates[role][position] = round(100 * mean(
                mean(row["hits"].get(key, 0) / row["bars"] for row in pack) for pack in packs.values()))
        anchors = {role: sorted(t for t, rate in rates[role].items() if rate >= CORE) for role in ROLES}
        anchors = {role: ticks for role, ticks in anchors.items() if ticks}
        if sum(map(len, anchors.values())) < 2:
            rejected[style] = evidence | {"reason": "no recurring cell"}
            continue
        optional = {}
        for role in ROLES:
            options = sorted(((rate, t) for t, rate in rates[role].items() if OPTIONAL <= rate < CORE),
                             key=lambda item: (-item[0], item[1]))[:4]
            if options:
                optional[role] = sorted(t for _, t in options)
        catalog[style] = [dict(name=f"Measured {STYLES[style][0].lower()} cell", category="cell",
                               anchors=anchors, optional=optional, evidence=evidence)]
    return catalog, rejected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profiles", type=Path)
    parser.add_argument("--rates", action="store_true", help="print rejected styles as well")
    args = parser.parse_args()
    with sqlite3.connect(args.profiles, timeout=60) as db:
        root, = db.execute("SELECT value FROM metadata WHERE key='root'").fetchone()
        selected = list(candidates(db))
    os.environ["MOOSIAC_MIDI_CELLS"] = "1"
    labels = {row[0]: styles for row, styles in selected}
    sources = {row[0]: row[4] for row, _ in selected}
    rows = [row for row, _ in selected]
    chunks = [rows[i:i + 128] for i in range(0, len(rows), 128)]
    measured = defaultdict(lambda: defaultdict(list))
    with ThreadPoolExecutor(max_workers=4) as pool:
        for batch in pool.map(lambda chunk: decode(Path(root), chunk, 120), chunks):
            for raw, row_id in batch:
                cell = json.loads(raw).get("cell")
                if not cell:
                    continue
                for style in labels[row_id]:
                    measured[style][sources[row_id]].append(cell)
    catalog, rejected = cells(measured)
    output = dict(requested=len(rows), genres=catalog)
    if args.rates:
        output["rejected"] = rejected
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
