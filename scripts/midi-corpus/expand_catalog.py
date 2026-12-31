"""Build a genre catalog and a coverage report from the complete profile pass."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sqlite3
from statistics import mean, median

import re

from inventory import classify

GENERAL = ("backbeat", "sixteenthBackbeat", "brokenBackbeat", "twoBeatBackbeat")
DANCE = ("four", "openHatFour")
CLUB = ("backbeat", "sixteenthBackbeat", "brokenBackbeat", "halfTime")
CATEGORIES = {
    "pop": GENERAL + DANCE + ("halfTime", "shuffle"),
    "rock": GENERAL + DANCE + ("halfTime", "shuffle"),
    "heavyMetal": GENERAL + DANCE + ("halfTime",),
    "punk": GENERAL,
    "funk": GENERAL + DANCE + ("halfTime",),
    "soul": GENERAL + ("halfTime", "shuffle"),
    "jazz": ("swingRide", "shuffle", "four"),
    "bebop": ("swingRide",),
    "swing": ("swingRide",),
    "jazzFusion": GENERAL + ("halfTime", "swingRide"),
    "jazzFunk": GENERAL + ("halfTime",),
    "blues": GENERAL + ("shuffle", "halfTime", "swingRide", "four"),
    "eightBarBlues": GENERAL + ("shuffle",),
    "country": ("twoBeatBackbeat", "backbeat", "shuffle", "four", "swingRide"),
    "house": DANCE,
    "techno": DANCE,
    "trance": DANCE,
    "disco": DANCE,
    "edm": DANCE,
    "reggae": ("oneDrop",),
    "hipHop": CLUB,
    "drumAndBass": CLUB,
    "speedGarage": DANCE + ("brokenBackbeat",),
    "breakbeatHouse": ("backbeat", "brokenBackbeat", "sixteenthBackbeat"),
    "trap": ("halfTime", "sixteenthBackbeat"),
    "lofi": ("backbeat", "halfTime", "shuffle"),
    "gospel": ("backbeat", "sixteenthBackbeat", "twoBeatBackbeat"),
}

GENRE_NAMES = {
    "pop": "Pop", "rock": "Rock", "heavyMetal": "Metal", "punk": "Punk",
    "funk": "Funk", "soul": "Soul", "jazz": "Jazz", "bebop": "Bebop",
    "swing": "Swing", "jazzFusion": "Fusion", "jazzFunk": "Jazz-funk",
    "blues": "Blues", "eightBarBlues": "Eight-bar blues", "country": "Country",
    "house": "House", "techno": "Techno", "trance": "Trance", "disco": "Disco", "edm": "Dance",
    "reggae": "Reggae", "hipHop": "Hip-hop", "drumAndBass": "Drum and bass",
    "speedGarage": "Speed garage", "breakbeatHouse": "Breakbeat house", "trap": "Trap",
    "lofi": "Lo-fi", "gospel": "Gospel",
}
CATEGORY_NAMES = {
    "backbeat": "backbeat pocket", "sixteenthBackbeat": "sixteenth-hat backbeat",
    "brokenBackbeat": "offbeat-kick backbeat", "twoBeatBackbeat": "two-beat backbeat",
    "halfTime": "half-time pocket", "shuffle": "shuffle backbeat", "four": "four-beat pulse",
    "openHatFour": "open-hat four-beat pulse", "swingRide": "ride-led swing", "oneDrop": "one-drop",
}
ANCHORS = {
    "four": {"kick": [0, 480, 960, 1440]},
    "openHatFour": {"kick": [0, 480, 960, 1440]},
    "swingRide": {"ride": [0, 480, 960, 1440]},
    "halfTime": {"kick": [0], "snare": [960]},
    "twoBeatBackbeat": {"kick": [0, 960], "snare": [480, 1440]},
    "oneDrop": {"kick": [960], "snare": [960]},
}
# Soul, Fusion, Punk and Dance are explicitly labeled folders or packs within a drum library.
PACK_SPECIFIC = {"drumAndBass", "speedGarage", "breakbeatHouse", "soul", "jazzFusion", "punk", "edm"}
ROLE_KEYS = ("kick", "snare", "hat", "openHat", "pedal", "ride")
# Labels that are reliable as drum-pack folder names but too loose for song titles.
PACK_TAGS = tuple((style, re.compile(pattern, re.I)) for style, pattern in (
    ("drumAndBass", r"jungle"),
    ("soul", r"(?:^|[/ _@.-])(?:soul|r&b|rnb|motown)(?:[/ _@.-]|$)"),
    ("trance", r"(?:^|[/ _@.-])trance(?:[/ _@.-]|$)"),
    ("trap", r"(?:^|[/ _@.-])trap(?:[/ _@.-]|$)"),
))
# A folder named for dance music labels everything in it. A file name does not.
FOLDER_TAGS = (("edm", re.compile(r"(?:^|/)[^/]*(?:\bedm\b|eurodance|\bdance\b|舞曲)[^/]*/", re.I)),)
GM_KIT_RANGE = range(35, 60)


def gm_layout_packs(db):
    """Packs whose single-track clips keep at least 90% of their hits on General MIDI kit notes."""
    inside, total = Counter(), Counter()
    seen = set()
    for _, _, source, _, raw, _ in available_rows(db):
        if '"alternateKit":0' in raw or '"alternateKit"' not in raw:
            continue
        row = json.loads(raw)
        if "error" in row or row["hash"] in seen or row.get("kitNotes"):
            continue
        seen.add(row["hash"])
        for pitch, amount in (row.get("alternatePitchCounts") or {}).items():
            total[source] += amount
            inside[source] += amount if int(pitch) in GM_KIT_RANGE else 0
    return {source for source, amount in total.items() if inside[source] >= 0.9 * amount}


def available_rows(db):
    yield from db.execute("""
        SELECT path,style,source,role,result,0 FROM files WHERE kind='midi' AND result IS NOT NULL
        UNION ALL
        SELECT f.path || '/' || m.path,m.style,m.source,m.role,m.result,1
        FROM archive_members m JOIN files f ON f.id=m.archive_id
        """)


def broaden_style(path, style, pack=False):
    automatic, _, _ = classify(path)
    if style == "unknown" and automatic == "unknown":
        lower = path.lower()
        tags = (PACK_TAGS if pack else ()) + FOLDER_TAGS
        return next((key for key, regex in tags if regex.search(lower)), style)
    # Refresh the explicit style tags when the first inventory predates them.
    if automatic in CATEGORIES and (style == "unknown" or automatic in {
        "jazzFusion", "newAge", "latinBolero", "chaChaCha", "cubanRumba", "gospel",
        "punk", "soul", "swing", "trance", "trap", "lofi",
    }):
        return automatic
    return style


def collect(database, supplement=None):
    supplement = supplement or {}
    grouped = defaultdict(lambda: defaultdict(list))
    coverage = Counter()
    role_totals = defaultdict(Counter)
    genre_roles = defaultdict(lambda: defaultdict(Counter))
    style_files = Counter()
    meters = Counter()
    seen = set()
    rhythmic_streams = set()
    with sqlite3.connect(database, timeout=60) as db:
        pending = db.execute("SELECT count(*) FROM files WHERE kind='midi' AND result IS NULL").fetchone()[0]
        archives = db.execute("SELECT count(*) FROM files WHERE kind='archive' AND available=1").fetchone()[0]
        checked = db.execute("SELECT count(*) FROM archive_status").fetchone()[0]
        coverage["pendingLoose"] = pending
        coverage["checkedArchives"] = checked
        coverage["expectedArchives"] = archives
        gm_packs = gm_layout_packs(db)
        coverage["gmLayoutPacks"] = len(gm_packs)
        for path, style, source, use, raw, member in available_rows(db):
            coverage["archivedAttempts" if member else "looseAttempts"] += 1
            row = json.loads(raw)
            if "error" in row:
                coverage["profileFailures"] += 1
                continue
            if row["hash"] in seen:
                coverage["exactAliases"] += 1
                continue
            seen.add(row["hash"])
            coverage["distinctFiles"] += 1
            coverage["noteEvents"] += row.get("notes", 0)
            if row.get("profileStatus"):
                coverage["noMusicalGrid"] += 1
            elif row.get("roleFeatures"):
                coverage["roleProfiles"] += 1
            meters[row["meter"] or "unknown"] += 1
            style = broaden_style(path, style, use != "arrangement")
            style_files[style] += 1
            for role, metrics in row.get("roleFeatures", {}).items():
                totals = role_totals[role]
                per_style = genre_roles[style][role]
                per_style["files"] += 1
                for key in ("notes", "tracks", "onsets", "simultaneousAttacks"):
                    totals[key] += metrics[key]
                    per_style[key] += metrics[key]
                totals.update(metrics["subdivisions"])
                per_style.update(metrics["subdivisions"])
                for index, amount in enumerate(metrics["durations"]):
                    totals[f"duration{index}"] += amount
                    per_style[f"duration{index}"] += amount
                for index, amount in enumerate(metrics["intervals"]):
                    totals[f"interval{index}"] += amount
                    per_style[f"interval{index}"] += amount
            # A pack with a General MIDI layout counts even when its clips sit on another channel.
            mapped = row.get("kitNotes") or (row.get("alternateKit") and source in gm_packs)
            # A library with a documented layout was measured again with that layout.
            remapped = (supplement.get(row["equivalent"]) or {}).get("profiles")
            if not (mapped or remapped) or row["meter"] != "4/4" or use == "fill":
                continue
            profiles = remapped or (row.get("observations") or {}).get("profiles", {})
            if not profiles:
                continue
            coverage["eligibleDrumFiles"] += 1
            coverage["alternateChannelDrumFiles"] += 0 if row.get("kitNotes") else 1
            coverage["vendorLayoutDrumFiles"] += 1 if remapped else 0
            if style not in CATEGORIES:
                continue
            # Equivalent exports and mirrored roots are a single vote.
            signature = row["equivalent"]
            if signature in rhythmic_streams:
                continue
            rhythmic_streams.add(signature)
            for category, values in profiles.items():
                if category in CATEGORIES[style]:
                    grouped[(style, category)][source].append(values)
    return grouped, dict(coverage), dict(role_totals), genre_roles, style_files, meters


def onsets(role, rates, required, category):
    if role == "kick" and category in DANCE:
        return []
    candidates = []
    for index in range(16):
        tick = index * 120
        freq = rates.get(f"{role}{index}", 0)
        if freq < 25 or tick in required.get(role, ()):
            continue
        if role == "hat" and category == "sixteenthBackbeat" and tick % 240 == 0:
            continue
        if role == "kick" and category == "oneDrop" and tick == 0:
            continue
        if role == "snare" and category == "halfTime" and tick in (480, 1440):
            continue
        candidates.append((freq, tick))
    if role in ("hat", "ride") and category in ("shuffle", "swingRide"):
        candidates = [pair for pair in candidates if pair[1] % 480 == 0]
        candidates.extend((rates[f"{role}Swing{index}"], index * 480 + 320)
                          for index in range(4) if rates.get(f"{role}Swing{index}", 0) >= 25)
    return sorted(tick for _, tick in sorted(candidates, key=lambda item: (-item[0], item[1]))[:4])


def patterns(grouped, previous):
    legacy = {(style, groove["category"]): groove for style, grooves in previous["genres"].items()
              for groove in grooves}
    catalog = defaultdict(list)
    for (style, category), packs in sorted(grouped.items()):
        packs = {name: rows for name, rows in packs.items() if len(rows) >= 3}
        rows = [row for pack in packs.values() for row in pack]
        bars = sum(row["bars"] for row in rows)
        if len(rows) < 10 or bars < 32 or len(packs) < (1 if style in PACK_SPECIFIC else 2):
            continue
        keys = sorted(set().union(*(row["hits"] for row in rows)))
        rates = {key: round(100 * mean(mean(row["hits"].get(key, 0) / row["bars"] for row in pack)
                                        for pack in packs.values())) for key in keys}
        required = ANCHORS.get(category, {"kick": [0], "snare": [480, 1440]})
        extra = {role: onsets(role, rates, required, category) for role in ROLE_KEYS}
        previous_entry = legacy.pop((style, category), None)
        name = previous_entry["name"] if previous_entry else f"{GENRE_NAMES[style]} {CATEGORY_NAMES[category]}"
        item = dict(name=name, category=category, anchors=required,
                    optional={role: hits for role, hits in extra.items() if hits},
                    evidence=dict(files=len(rows), bars=bars, packs=len(packs)))
        paired = [[row for row in pack if row.get("bassAttacks", 0) >= 8] for pack in packs.values()]
        paired = [group for group in paired if len(group) >= 3]
        paired_files = [row for group in paired for row in group]
        paired_bars = sum(row["bassBars"] for row in paired_files)
        # One collection can stand alone when it pairs kit and bass in 20 arrangements.
        single = len(paired) == 1 and len(paired_files) >= 20 and paired_bars >= 200
        if (len(paired) >= 2 or single) and len(paired_files) >= 10 and paired_bars >= 32:
            shares = [mean(row["pairedAttacks"] / row["bassAttacks"] for row in pack) for pack in paired]
            item["bass"] = dict(files=len(paired_files), bars=paired_bars, packs=len(paired),
                                alignedPercent=round(100 * median(shares)))
        catalog[style].append(item)
    for (style, _), groove in legacy.items():
        # Keep previously saved project names resolvable, but give new pieces
        # the updated evidence in preference to entries from the smaller pilot.
        catalog[style].append(groove | {"legacy": True})
    return dict(sorted(catalog.items()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("previous", type=Path)
    parser.add_argument("--summary", type=Path)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--supplement", type=Path, help="vendor_supplement.py output")
    args = parser.parse_args()
    supplement = json.loads(args.supplement.read_text())["profiles"] if args.supplement else None
    grouped, coverage, roles, genre_roles, styles, meters = collect(args.database, supplement)
    if not args.preview and (coverage["pendingLoose"] or coverage["checkedArchives"] != coverage["expectedArchives"]):
        parser.error("complete the loose-file and archive passes before generating a final catalog")
    catalog = patterns(grouped, json.loads(args.previous.read_text()))
    if args.summary:
        args.summary.write_text(json.dumps(dict(
            coverage=coverage, roles=roles, genreRoles=genre_roles, styles=styles, meters=meters
        ), indent=2) + "\n")
    print(json.dumps(dict(coverage=coverage, genres=catalog), indent=2))


if __name__ == "__main__":
    main()
