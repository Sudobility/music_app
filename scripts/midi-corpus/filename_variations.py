"""Compile filename families into aggregate, four-four kit guidance for generation."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from statistics import mean, median

from expand_catalog import ANCHORS, CATEGORIES, CATEGORY_NAMES, GENRE_NAMES, ROLE_KEYS, onsets
from filename_index import PERCUSSION_CLASSES

TRANSITIONS = {"fill", "intro", "ending", "break"}
FEELS = {
    key: value for key, value in PERCUSSION_CLASSES.items() if key != "half-time shuffle"
} | {
    "straight": ("backbeat", "sixteenthBackbeat", "brokenBackbeat", "twoBeatBackbeat",
                 "halfTime", "four", "openHatFour"),
    "two-feel": ("twoBeatBackbeat",),
    "four-beat pulse": ("four", "openHatFour"),
}


def read_families(database):
    with sqlite3.connect(database) as db:
        groups = defaultdict(list)
        for row in db.execute("""
            WITH series AS (
                SELECT family FROM intents WHERE family IS NOT NULL AND event_hash IS NOT NULL
                GROUP BY family HAVING count(DISTINCT event_hash) >= 2 AND count(DISTINCT take) >= 2
            )
            SELECT family, take, hash, event_hash, genre, groove, purpose, scope, meter_hint
            FROM intents JOIN series USING (family)
            WHERE event_hash IS NOT NULL
            ORDER BY family, take, hash, genre, groove, purpose, scope, meter_hint
        """):
            groups[row[0]].append(row[1:])
    families = defaultdict(dict)
    for name, rows in groups.items():
        families[frozenset(row[2] for row in rows)][name] = rows
    return families


def read_profiles(database, needed, vendor=None):
    """Read 4/4 kit observations. `vendor` holds libraries measured with a documented layout."""
    vendor = vendor or {}
    profiles = {}
    with sqlite3.connect(database) as db:
        for raw, in db.execute("""
            SELECT result FROM files WHERE kind='midi' AND result IS NOT NULL
            UNION ALL SELECT result FROM archive_members WHERE result IS NOT NULL
        """):
            result = json.loads(raw)
            digest = result.get("hash")
            if digest in needed and digest not in profiles:
                if result.get("meter") != "4/4" or result.get("meterConflict"):
                    continue
                if result.get("kitNotes"):
                    profiles[digest] = result.get("observations") or {}
                elif result.get("equivalent") in vendor:
                    profiles[digest] = vendor[result["equivalent"]]
    return profiles


def series_label(rows, column):
    labels = {row[column] for row in rows if row[column] and row[6] == "filename"}
    if not labels:
        labels = {row[column] for row in rows if row[column]}
    return next(iter(labels)) if len(labels) == 1 else None


def measure(rows, profiles, categories):
    # A take and an equivalent event stream can each contribute at most once.
    candidates = defaultdict(dict)
    for take, digest, event, *_ in rows:
        observed = profiles.get(digest, {})
        if observed.get("profiles"):
            candidates[take][event] = observed
    # A suffix reused for different contents does not identify a unique take.
    observed = {}
    for variants in candidates.values():
        if len(variants) == 1:
            event, profile = next(iter(variants.items()))
            observed.setdefault(event, profile)
    by_category = defaultdict(list)
    for profile in observed.values():
        for category, metrics in profile["profiles"].items():
            if category in categories and 3 * metrics["bars"] >= profile["bars"]:
                by_category[category].append(metrics)
    eligible = [(category, takes) for category, takes in by_category.items()
                if len(takes) >= 2 and 2 * len(takes) >= len(observed)]
    return sorted(eligible, key=lambda item: (-len(item[1]), -sum(t["bars"] for t in item[1]), item[0]))


def compile_pattern(style, feel, name, category, takes):
    anchors = ANCHORS.get(category, {"kick": [0], "snare": [480, 1440]})
    # Use marginal frequencies with equal weight per take and recurring support
    # from at least two takes. No measure, note sequence or take is exported.
    keys = set().union(*(take["hits"] for take in takes))
    rates = {}
    for key in keys:
        frequencies = [take["hits"].get(key, 0) / take["bars"] for take in takes]
        if sum(rate > 0 for rate in frequencies) >= 2:
            rates[key] = round(100 * mean(frequencies))
    optional = {role: hits for role in ROLE_KEYS if (hits := onsets(role, rates, anchors, category))}
    if not optional:
        return None
    identifier = sha256(name.encode()).hexdigest()[:10]
    genre = GENRE_NAMES[style]
    detail = CATEGORY_NAMES[category] if feel == genre.casefold() else feel or CATEGORY_NAMES[category]
    description = f"{genre} {detail}"
    pattern = dict(name=f"{description} variations [{identifier}]", category=category,
                   anchors=anchors, optional=optional, filenameFamily={"feel": feel} if feel else {},
                   evidence=dict(files=len(takes), bars=sum(t["bars"] for t in takes), packs=1))
    paired = [take for take in takes if take["bassAttacks"] >= 8]
    bars = sum(take["bassBars"] for take in paired)
    if len(paired) >= 3 and bars >= 12:
        pattern["bass"] = dict(files=len(paired), bars=bars, packs=1, alignedPercent=round(
            100 * median(take["pairedAttacks"] / take["bassAttacks"] for take in paired)))
    return pattern


def matching_options(names, profiles):
    options = []
    eligible_label = False
    for name, rows in names.items():
        style = series_label(rows, 3)
        feel = series_label(rows, 4)
        if style not in CATEGORIES:
            continue
        # Ambiguous cues require review, even if some generic bars match.
        if (not feel and any(row[4] for row in rows)) or (feel and feel not in FEELS):
            continue
        if any(row[5] in TRANSITIONS or row[7] not in (None, "4/4") for row in rows):
            continue
        categories = CATEGORIES[style]
        if feel == "shuffle" and style == "pop":
            categories += ("shuffle",)
        if feel:
            categories = set(categories).intersection(FEELS[feel])
        if not categories:
            continue
        eligible_label = True
        for category, takes in measure(rows, profiles, categories):
            pattern = compile_pattern(style, feel, name, category, takes)
            if pattern:
                options.append((style, pattern))
                break
    return options, eligible_label


def compile_catalog(families, profiles, mapped=None, banks=None):
    genres = defaultdict(list)
    coverage = Counter()
    seen_guidance = set()
    candidates = []
    for names in sorted(families.values(), key=min):
        options, eligible_label = matching_options(names, profiles)
        labels = {(style, pattern["filenameFamily"].get("feel")) for style, pattern in options}
        if not options:
            coverage["insufficientEvidence" if eligible_label else "unsupportedIntent"] += 1
            continue
        if len(labels) != 1:
            coverage["conflictingLabels"] += 1
            continue
        style, pattern = min(options, key=lambda item: (-item[1]["evidence"]["files"], item[1]["name"]))
        candidates.append((False, style, pattern))

    seen_banks = set()
    for name, rows in sorted((banks or {}).items()):
        events = frozenset(row[2] for row in rows)
        if events in seen_banks:
            continue
        seen_banks.add(events)
        options, _ = matching_options({name: rows}, mapped or {})
        if options:
            style, pattern = options[0]
            candidates.append((True, style, pattern))
    if banks:
        coverage["mappedBanks"] = len(seen_banks)

    # Existing selections retain their names and guidance when a new source
    # yields an equivalent pattern.
    for uses_mapped, style, pattern in sorted(candidates, key=lambda item: item[0]):
        signature = json.dumps([style, pattern["category"], pattern["filenameFamily"].get("feel"),
                                pattern["optional"], (pattern.get("bass") or {}).get("alignedPercent")], sort_keys=True)
        if signature in seen_guidance:
            coverage["equivalentGuidance"] += 1
            continue
        seen_guidance.add(signature)
        if uses_mapped:
            coverage["mappedIntegrated"] += 1
        genres[style].append(pattern)
        coverage["integrated"] += 1
    return dict(coverage={"indexed": len(families)} | dict(coverage),
                genres={style: sorted(patterns, key=lambda pattern: pattern["name"])
                        for style, patterns in sorted(genres.items())})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("filename_index", type=Path)
    parser.add_argument("profiles", type=Path)
    parser.add_argument("--supplement", type=Path)
    parser.add_argument("--vendor", type=Path, help="vendor_supplement.py output")
    parser.add_argument("--previous", type=Path, help="catalog whose mapped banks and transitions to keep")
    args = parser.parse_args()
    families = read_families(args.filename_index)
    needed = {row[1] for aliases in families.values() for rows in aliases.values() for row in rows}
    supplement = json.loads(args.supplement.read_text()) if args.supplement else {}
    vendor = json.loads(args.vendor.read_text())["profiles"] if args.vendor else None
    catalog = compile_catalog(families, read_profiles(args.profiles, needed, vendor), supplement.get("mapped"), supplement.get("banks"))
    if args.supplement:
        catalog["transitions"] = supplement["transitions"]
    elif args.previous:
        # The mapped banks and transitions need the local clips. Without them,
        # carry those parts over from the previous catalog unchanged.
        previous = json.loads(args.previous.read_text())
        names = {p["name"] for patterns in catalog["genres"].values() for p in patterns}
        guidance = {(style, json.dumps([p["category"], p["optional"]], sort_keys=True))
                    for style, patterns in catalog["genres"].items() for p in patterns}
        for style, patterns in previous["genres"].items():
            for pattern in patterns:
                key = (style, json.dumps([pattern["category"], pattern["optional"]], sort_keys=True))
                if pattern["name"] not in names and key not in guidance:
                    catalog["genres"].setdefault(style, []).append(pattern)
                    catalog["coverage"]["integrated"] += 1
            if style in catalog["genres"]:
                catalog["genres"][style].sort(key=lambda pattern: pattern["name"])
        catalog["genres"] = dict(sorted(catalog["genres"].items()))
        for key in ("mappedBanks", "mappedIntegrated"):
            if key in previous["coverage"]:
                catalog["coverage"][key] = previous["coverage"][key]
        catalog["transitions"] = previous["transitions"]
    print(json.dumps(catalog, indent=2))


if __name__ == "__main__":
    main()
