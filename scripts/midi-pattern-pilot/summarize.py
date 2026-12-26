"""Aggregate pilot measurements without exposing source paths or note sequences."""
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import re
import statistics
import sys


def family_key(row):
    path = Path(row["path"])
    stem = path.stem.lower()
    source = row["source"]
    if source == "Blues templates":
        return source, re.sub(r"[^a-z0-9]", "", re.sub(r"-\d+-[a-g][#b]?$", "", stem))
    if source.startswith("Toontrack/"):
        # Variation folders under the same tempo/song identifier are related.
        song = next((part for part in path.parts if re.match(r"\d+-[A-Z]\d+@", part)), None)
        if song:
            return source, song.split("@")[0]
        source_index = next((i for i, part in enumerate(path.parts)
                             if part.split("@")[-1] == source.split("/")[-1]), None)
        if source_index is not None:
            return source, path.parts[source_index + 1:-1]
    if source == "BFD":
        return source, re.sub(r"[_ -]*fills$", "", path.parent.name.lower())
    return source, stem


def groups(rows):
    parent = list(range(len(rows)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    seen = {}
    for i, row in enumerate(rows):
        keys = [("hash", row["hash"]), ("event", row["equivalent"]), ("family", family_key(row))]
        if row["style"] == "blues":
            keys.append(("transposed", row["transposed"]))
        for key in keys:
            parent[root(i)] = root(seen.setdefault(key, i))
    output = defaultdict(list)
    for i, row in enumerate(rows):
        output[root(i)].append(row)
    return list(output.values())


FEATURES = {
    "kick1": "kick0", "backbeat": "backbeat24", "sixteenth_hat": "hatSixteenth",
    "snare_contrast": "snareContrast", "sixteenth_and_contrast": "funkKit",
    "snare3_only": "snare3Only", "four_kicks": "fourKick",
    "swing_ride": "swingRide", "straight_ride": "rideStraightOffbeat",
    "pedal24": "pedal24",
}


def stats(families, style, vendor, fills=False, stratum=None):
    values = []
    for family in families:
        rows = [r for r in family if r["style"] == style and r["observations"] and
                (r["role"] == "fill") == fills and
                (stratum is None or jazz_stratum(r) == stratum) and
                (r["kitNotes"] or (vendor and r["alternateKit"])) and
                r["observations"]["sums"].get("mappedHits", 0) >= 0.5 * r["observations"]["sums"]["hits"]]
        if not rows:
            continue
        rows = list({r["equivalent"]: r for r in rows}.values())
        source = sorted(Counter(r["source"] for r in rows).items(), key=lambda x: (-x[1], x[0]))[0][0]
        stable_id = min(r["hash"] for r in family)
        values.append((source, stable_id, rows))

    def summarize(entries):
        if not entries:
            return None
        metrics = {}
        for label, key in FEATURES.items():
            fractions = [statistics.mean(r["observations"]["sums"].get(key, 0) /
                                         r["observations"]["bars"] for r in rows)
                         for _, _, rows in entries]
            metrics[label] = round(100 * statistics.mean(fractions))
        return dict(families=len(entries), bars=sum(r["observations"]["bars"] for _, _, rows in entries for r in rows),
                    files=sum(len(rows) for _, _, rows in entries), metrics=metrics)

    sources = sorted(set(source for source, _, _ in values))
    source_stats = {source: summarize([v for v in values if v[0] == source]) for source in sources}
    largest = max(sources, key=lambda s: source_stats[s]["families"]) if sources else None
    holdout = [v for v in values if int(sha256(("42:" + v[1]).encode()).hexdigest(), 16) % 5 == 0]
    holdout_ids = {v[1] for v in holdout}
    return dict(discovery=summarize([v for v in values if v[1] not in holdout_ids]), all=summarize(values), sources=source_stats, largest=largest,
                without_largest=summarize([v for v in values if v[0] != largest]),
                holdout=summarize(holdout))


def jazz_stratum(row):
    path = row["path"].lower()
    if re.search(r"brush", path):
        return "brushes"
    if re.search(r"/[^/]*@latin/|\b(?:baiao|bossa|samba)\b", path):
        return "Latin"
    if re.search(r"\b2[ _-]feel\b|\btwo[ _-]feel\b", path):
        return "two-feel"
    if "bebop" in path:
        return "bebop"
    if row.get("meter") == "3/4" or re.search(r"[ _@]3[-#]4", path):
        return "3/4"
    if re.search(r"swing_4#4|jazzswing|\bswing\b", path):
        return "swing"
    if "straight_4#4" in path:
        return "straight"
    return "unspecified"


def vendor_audit(rows):
    sources = defaultdict(list)
    for row in rows:
        if row.get("alternateChannel"):
            sources[row["source"]].append(row)
    output = {}
    for source, files in sorted(sources.items()):
        pitches = Counter()
        for row in files:
            pitches.update(row["alternatePitchCounts"])
        output[source] = dict(files=len(files), channels=Counter(r["alternateChannel"] for r in files),
                              controller_4_files=sum(4 in r["alternateControlChanges"] for r in files),
                              top_pitches=pitches.most_common(5))
    return output


def jazz_bass(families):
    evidence = []
    for family in families:
        rows = {row["equivalent"]: row for row in family
                if row["style"] == "jazz" and row.get("bassObservations")}
        if not rows:
            continue
        values = [row["bassObservations"] for row in rows.values()]
        evidence.append({
            name: statistics.mean(v[name] / v["activeBars"] for v in values)
            for name in ("fourBeats", "oneAndThreeOnly")
        })
    return dict(families=len(evidence), **{
        name: round(100 * statistics.mean(e[name] for e in evidence)) if evidence else None
        for name in ("fourBeats", "oneAndThreeOnly")
    })


def main():
    work = Path(sys.argv[1])
    manifest = json.loads((work / "manifest.json").read_text())
    with_files = [row for file in sorted(work.glob("shard*.jsonl")) for row in map(json.loads, file.open())]
    assert sorted(row["index"] for row in with_files) == list(range(len(manifest["sample"])))
    all_rows = [manifest["sample"][row["index"]] | row for row in with_files]
    rows = [row for row in all_rows if "error" not in row]
    families = groups(rows)
    memberships = {row["index"]: i for i, family in enumerate(families) for row in family}
    templates = [r for r in rows if r["source"] == "Blues templates"]
    jazz_rows = [r for r in rows if r["style"] == "jazz"]
    strata = Counter(map(jazz_stratum, jazz_rows))
    template_families = defaultdict(list)
    for row in templates:
        template_families[memberships[row["index"]]].append(row)
    known_aliases = []
    for source in ("Rhythm templates", "Blues songs"):
        paired = defaultdict(list)
        for r in rows:
            if r["source"] == source:
                paired[Path(r["path"]).name.casefold()].append(r)
        known_aliases.append(sum(a["hash"] == b["hash"] and a["path"].split("/")[0] != b["path"].split("/")[0]
                                 for matches in paired.values() for a, b in combinations(matches, 2)))

    output = dict(
        coverage={style: dict(inventory=sum(r["style"] == style for r in manifest["inventory"]),
                              sampled=sum(r["style"] == style for r in all_rows),
                              decoded=sum(r["style"] == style for r in rows),
                              distinct_bytes=len({r["hash"] for r in rows if r["style"] == style}),
                              families=sum(any(r["style"] == style for r in f) for f in families))
                  for style in ("funk", "jazz", "blues", "control")},
        errors=Counter(r["error"] for r in all_rows if "error" in r),
        bytes_attempted=sum(r["size"] for r in all_rows),
        unique_bytes=len({r["hash"] for r in rows}),
        unique_events=len({r["equivalent"] for r in rows}),
        families=len(families),
        known_aliases=known_aliases,
        blues_templates=dict(files=len(templates), families=sorted(map(len, template_families.values()), reverse=True),
                             exact_transposition_signatures=len({r["transposed"] for r in templates}),
                             lengths=[round(min(r["quarterNotes"] for r in templates)),
                                      round(max(r["quarterNotes"] for r in templates))]),
        meter=Counter(r["meter"] or "unknown" for r in rows),
        conflicts=sum(r["meterConflict"] for r in rows),
        changes=sum(r["meterChanges"] for r in rows),
        no_gm_kit=sum(not r["kitNotes"] for r in rows),
        assumed_kit=sum(bool(r["alternateKit"]) for r in rows),
        vendor_audit=vendor_audit(rows),
        jazz_bass=jazz_bass(families),
        jazz_strata={label: dict(decoded=count,
                                gm=stats(families, "jazz", False, stratum=label)["all"],
                                vendor=stats(families, "jazz", True, stratum=label)["all"])
                     for label, count in sorted(strata.items())},
        features={style: {view: stats(families, style, vendor, fills)
                          for view, vendor, fills in (("gm", False, False), ("vendor", True, False),
                                                       ("fills", False, True))}
                  for style in ("funk", "jazz", "blues", "control")},
    )
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
