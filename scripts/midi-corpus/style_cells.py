"""Measure a recurring percussion cell for styles the backbeat classifier cannot describe.

Each labeled kit is reduced to the share of its bars in which a percussion role
attacks a sixteenth or swung eighth. A cell has a core that recurs across all
labeled kits and layers that recur among the kits using one instrument.
Outputs only aggregates.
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
# Tango is left out because the generator writes it without a kit. Dance music is
# left out because its labeled files mix four-beat and backbeat grooves, which the
# groove categories separate and a single cell would average together. Rumba is
# left out because its labeled kits are ballroom and blues rumbas played on a
# drum kit, where the generator's rumba is Cuban hand percussion.
STYLES = {
    "samba": ("Samba", r"samba"),
    "bossaNova": ("Bossa nova", r"bossa"),
    "salsa": ("Salsa", r"salsa|mambo|montuno|songo"),
    "chaChaCha": ("Cha-cha-cha", r"cha[- _]?cha"),
    "latinBolero": ("Bolero", r"bolero"),
    "reggae": ("Reggae", r"reggae"),
    "march": ("March", TOKEN.format("march(?:es)?") + "|进行曲"),
    "swing": ("Swing", r"big[ _-]*band|(?:^|[/@])swing(?:/|$)"),
    "bebop": ("Bebop", r"be-?bop"),
    "gospel": ("Gospel", r"gospel|spiritual"),
    "trance": ("Trance", TOKEN.format("trance")),
    "bollywood": ("Bollywood", r"bollywood|hindi"),
}
STYLES = {key: (name, re.compile(pattern, re.I)) for key, (name, pattern) in STYLES.items()}
ROLES = ("kick", "snare", "stick", "clap", "hat", "openHat", "pedal", "ride", "tom", "tambourine",
         "cowbell", "bongo", "conga", "timbale", "agogo", "shaker", "guiro", "clave", "woodblock",
         "cuica", "triangle")
CORE, OPTIONAL = 60, 25
# One source group can stand alone when it holds this many distinct streams and bars.
SINGLE_SOURCE_FILES, SINGLE_SOURCE_BARS = 20, 200
METERS = ("4/4", "2/4", "6/8")
METER_WORDS = {"2/4": "two-four", "6/8": "six-eight"}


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
        if "error" in row or row.get("meter") not in METERS or row.get("meterChanges") or row.get("meterConflict"):
            continue
        if not (row.get("kitNotes") or (row.get("alternateKit") and source in packs)):
            continue
        # Equivalent exports and mirrored roots are a single vote.
        if row["equivalent"] in seen:
            continue
        seen.add(row["equivalent"])
        yield (row_id, path, size, mtime, source), [(style, row["meter"]) for style in styles]


def tick(key):
    role, swung, index = re.fullmatch(r"([a-zA-Z]+?)(S?)(\d+)", key).groups()
    return role, int(index) * 480 + 320 if swung else int(index) * 120


def gated(packs, single=False):
    """Apply the evidence gate. `single` admits one large source group, at lower confidence."""
    packs = {name: rows for name, rows in packs.items() if len(rows) >= 3}
    rows = [row for pack in packs.values() for row in pack]
    evidence = dict(files=len(rows), bars=sum(row["bars"] for row in rows), packs=len(packs))
    passed = len(rows) >= 10 and evidence["bars"] >= 32 and len(packs) >= 2
    if single and len(packs) == 1 and len(rows) >= SINGLE_SOURCE_FILES and evidence["bars"] >= SINGLE_SOURCE_BARS:
        passed = True
    return (packs if passed else None), evidence


def role_rates(packs):
    """Mean share of bars per role and tick, giving each source group equal weight."""
    rates = defaultdict(dict)
    for key in set().union(*(row["hits"] for pack in packs.values() for row in pack)):
        role, position = tick(key)
        rates[role][position] = round(100 * mean(
            mean(row["hits"].get(key, 0) / row["bars"] for row in pack) for pack in packs.values()))
    return rates


def split(rates, skip=()):
    core = sorted(t for t, rate in rates.items() if rate >= CORE and t not in skip)
    options = sorted(((rate, t) for t, rate in rates.items() if OPTIONAL <= rate < CORE),
                     key=lambda item: (-item[0], item[1]))[:4]
    return core, sorted(t for _, t in options)


def plays(row, role):
    """Whether the role is a steady part of this kit: some attack recurs in half its bars."""
    return any(amount >= row["bars"] / 2 for key, amount in row["hits"].items() if tick(key)[0] == role)


def cells(measured):
    catalog, rejected = defaultdict(list), {}
    for (style, meter), sources in sorted(measured.items()):
        label = style if meter == "4/4" else f"{style} {meter}"
        packs, evidence = gated(sources, single=True)
        if not packs:
            rejected[label] = evidence | {"reason": "evidence gate"}
            continue
        rates = role_rates(packs)
        anchors, optional = {}, {}
        for role in ROLES:
            core, extra = split(rates[role])
            if core:
                anchors[role] = core
            if extra:
                optional[role] = extra
        # An instrument that only some kits use is measured among those kits.
        layers = {}
        for role in ROLES:
            users, proof = gated({name: [row for row in rows if plays(row, role)]
                                  for name, rows in sources.items()}, single=len(packs) == 1)
            if not users:
                continue
            core, extra = split(role_rates(users)[role], anchors.get(role, ()))
            if core:
                layers[role] = dict(core=core, optional=extra, files=proof["files"], packs=proof["packs"])
        if sum(map(len, anchors.values())) < 2 and len(layers) < 2:
            rejected[label] = evidence | {"reason": "no recurring cell"}
            continue
        name = f"Measured {STYLES[style][0].lower()} cell"
        catalog[style].append(dict(
            name=name if meter == "4/4" else f"{name} in {METER_WORDS[meter]}",
            category="cell", **({} if meter == "4/4" else {"meter": meter}),
            anchors=anchors, optional=optional, layers=layers, evidence=evidence))
    return dict(catalog), rejected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profiles", type=Path)
    parser.add_argument("--rates", action="store_true", help="print rejected styles as well")
    parser.add_argument("--root", type=Path, help="read from a verified local copy of the collection")
    args = parser.parse_args()
    with sqlite3.connect(args.profiles, timeout=60) as db:
        root, = db.execute("SELECT value FROM metadata WHERE key='root'").fetchone()
        selected = list(candidates(db))
    root = args.root or root
    os.environ["MOOSIAC_MIDI_CELLS"] = "1"
    labels = {row[0]: styles for row, styles in selected}
    sources = {row[0]: row[4] for row, _ in selected}
    rows = [row for row, _ in selected]
    chunks = [rows[i:i + 128] for i in range(0, len(rows), 128)]
    measured = defaultdict(lambda: defaultdict(list))
    unread = 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        for batch in pool.map(lambda chunk: decode(Path(root), chunk, 120), chunks):
            for raw, row_id in batch:
                result = json.loads(raw)
                unread += "error" in result
                cell = result.get("cell")
                if not cell:
                    continue
                for label in labels[row_id]:
                    measured[tuple(label)][sources[row_id]].append(cell)
    catalog, rejected = cells(measured)
    output = dict(requested=len(rows), unread=unread, genres=catalog)
    if args.rates:
        output["rejected"] = rejected
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
