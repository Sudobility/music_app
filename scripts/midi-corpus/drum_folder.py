"""Summarize the local 1350 drum-loop folder and its bundled archive."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sqlite3
import statistics

FOLDER = "【鼓类】 1350个风格多样的鼓loop"
MIRROR = "1364个midi节奏模板"
LABELS = (
    ("Bossa nova", r"bossa"),
    ("Hip-hop", r"hip[ _-]*hop"),
    ("Latin / Afro-Cuban", r"mambo|salsa|cha[ _-]*cha|bolero|rumba|latin|mozamb|casc"),
    ("Samba", r"samb"),
    ("Reggae / ska", r"regga?e|regg|(?:^|[^a-z])ska(?:[^a-z]|$)"),
    ("Blues", r"blues|blushuf|rythbl"),
    ("Funk", r"funk"),
    ("Disco", r"disco"),
    ("House", r"house|(?:^|[^a-z])hous[0-9]"),
    ("Country", r"countr"),
    ("Rock", r"rock|(?:^|[^a-z])fastrok"),
    ("Jazz / swing", r"jazz|swing|bebop"),
    ("Pop", r"(?:^|[^a-z])pop(?:[^a-z]|shuf|ball)"),
    ("March", r"march"),
)
LABELS = tuple((style, re.compile(pattern, re.I)) for style, pattern in LABELS)
GROOVE_CUES = tuple((name, re.compile(pattern, re.I)) for name, pattern in (
    ("Half-time shuffle", r"half[ _-]*shuf"),
    ("Shuffle", r"shuff?le|shuf"),
    ("Swing", r"swing"),
    ("Half-time", r"half[ _-]*time"),
    ("Triplet", r"triplet"),
    ("Waltz", r"waltz|jazzwal"),
    ("Ballad", r"ballad|bald"),
    ("Bossa", r"bossa"),
    ("Samba", r"samb"),
    ("Mambo", r"mambo"),
    ("Salsa", r"salsa"),
    ("Cha-cha", r"cha[ _-]*cha"),
    ("Rumba", r"rumba"),
    ("Bolero", r"bolero"),
    ("Clave", r"clave"),
    ("Ska", r"(?:^|[^a-z])ska(?:[^a-z]|$)"),
    ("March", r"march"),
    ("Fill", r"fill"),
    ("Breakbeat", r"break[ _-]*beat"),
))
VARIANT_SUFFIX = re.compile(r"[ _-]*(?P<number>\d{1,3})(?P<take>[a-z]?)$", re.I)


def label(filename):
    stem = Path(filename).stem.lower()
    return next((style for style, regex in LABELS if regex.search(stem)), "Unlabeled")


def filename_intent(filename):
    """Keep genre, explicit groove cue, and numbered series separate."""
    stem = Path(filename).stem.lower()
    style = label(filename)
    groove = next((name for name, regex in GROOVE_CUES if regex.search(stem)), None)
    variant = VARIANT_SUFFIX.search(stem)
    prefix = re.sub(r"[^a-z0-9]", "", stem[:variant.start()]) if variant else ""
    # A neutral name such as BASS001 conveys an instrument rather than a style.
    family = prefix if prefix and (style != "Unlabeled" or groove is not None) else None
    return style, groove, family


def read_rows(conn, query):
    return [(path, json.loads(result)) for path, result in conn.execute(query, (FOLDER + "/%",))]


def analyze(baseline, profiles):
    with sqlite3.connect(baseline, timeout=60) as db:
        db.execute("ATTACH DATABASE ? AS profile_db", (str(profiles),))
        loose = read_rows(db, """SELECT path,result FROM files
                                 WHERE kind='midi' AND result IS NOT NULL AND path LIKE ? ORDER BY path""")
        archived = read_rows(db, """SELECT m.path,m.result FROM archive_members m
                                    JOIN files f ON f.id=m.archive_id
                                    WHERE f.path LIKE ? ORDER BY m.path""")
        mirror = dict(db.execute("""
            SELECT substr(path,instr(path,'/')+1),json_extract(result,'$.hash')
            FROM files WHERE kind='midi' AND path LIKE ?
        """, (MIRROR + "/%",)))
        matched = sum(bool(row.get("hash")) and mirror.get(path.split("/", 1)[1]) == row["hash"]
                      for path, row in loose)
        unique = {}
        for path, row in [*loose, *archived]:
            if row.get("hash"):
                unique.setdefault(row["hash"], (path, row))
        db.execute("CREATE TEMP TABLE wanted (hash TEXT PRIMARY KEY)")
        db.executemany("INSERT INTO wanted VALUES (?)", ((key,) for key in unique))
        feature_rows = {}
        for raw, in db.execute("""
            SELECT f.result FROM profile_db.files f
            JOIN wanted w ON json_extract(f.result,'$.hash')=w.hash
            UNION ALL
            SELECT m.result FROM profile_db.archive_members m
            JOIN wanted w ON json_extract(m.result,'$.hash')=w.hash
        """):
            row = json.loads(raw)
            feature_rows.setdefault(row["hash"], row)

    roles = Counter()
    meters = Counter()
    lengths = Counter()
    labels = Counter()
    coverage = defaultdict(Counter)
    rates = defaultdict(lambda: defaultdict(list))
    intents = Counter()
    named_families = defaultdict(lambda: {"files": 0, "events": set(), "meters": Counter()})
    for digest, (path, row) in unique.items():
        style, groove, family = filename_intent(path)
        labels[style] += 1
        if groove:
            intents[(style, groove)] += 1
        if family:
            group = named_families[(family, style, groove)]
            group["files"] += 1
            group["events"].add(row["equivalent"])
            group["meters"][row["meter"] or "Unspecified"] += 1
        meter = row["meter"]
        meters[meter or "Unspecified"] += 1
        kit = row.get("kitNotes", 0)
        roles["Kit only" if kit and not row.get("melodicTracks")
              else "Ensemble with a kit" if kit else "No GM kit channel"] += 1
        if kit:
            coverage[style]["kit"] += 1
        if meter == "4/4" and not row.get("meterChanges"):
            quarter = row["quarterNotes"]
            lengths["Up to 2 bars" if quarter <= 8.1 else "Over 2 through 4 bars"
                    if quarter <= 16.1 else "Over 4 bars"] += 1
        feature = feature_rows.get(digest, {})
        profiles_by_bar = (feature.get("observations") or {}).get("profiles", {})
        if kit and meter == "4/4" and profiles_by_bar:
            total = sum(value["bars"] for value in profiles_by_bar.values())
            coverage[style]["profiles"] += 1
            coverage[style]["bars"] += total
            for family in ("four", "openHatFour", "backbeat", "brokenBackbeat",
                           "sixteenthBackbeat", "twoBeatBackbeat", "shuffle",
                           "swingRide", "halfTime", "oneDrop"):
                share = profiles_by_bar.get(family, {}).get("bars", 0) / total
                rates[style][family].append(share)
    return dict(
        loose=len(loose), looseDecoded=sum(bool(x.get("hash")) for _, x in loose),
        archived=len(archived), archivedDecoded=sum(bool(x.get("hash")) for _, x in archived),
        mirrorMatches=matched, unique=len(unique), roleProfiles=len(feature_rows),
        roles=roles, meters=meters, lengths=lengths, labels=labels, coverage=coverage,
        filenameCues=[dict(style=style, groove=groove, files=count)
                      for (style, groove), count in intents.most_common()],
        numberedFamilies=[
            dict(family=family, style=style, groove=groove, files=group["files"],
                 distinctEvents=len(group["events"]), meters=group["meters"])
            for (family, style, groove), group in sorted(
                named_families.items(), key=lambda entry: (-len(entry[1]["events"]), entry[0][0])
            ) if len(group["events"]) >= 2
        ],
        rates={style: {family: round(100 * statistics.mean(values), 1) for family, values in groups.items()}
               for style, groups in rates.items()},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("profiles", type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(args.baseline, args.profiles), indent=2, ensure_ascii=False))
