"""Index intended genre, groove, and variation-series labels across the MIDI corpus."""
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import json
from pathlib import Path, PurePosixPath
import re
import sqlite3
import unicodedata

from drum_folder import FOLDER, MIRROR

# Leading labels describe a template. Phrases elsewhere in song titles do not.
GENRES = (
    ("electroSwing", r"electro[ _-]*swing"),
    ("drumAndBass", r"drum[ _-]*(?:and|n|&)[ _-]*bass|dnb|d\+b"),
    ("speedGarage", r"speed[ _-]*garage"),
    ("breakbeatHouse", r"breakbeat[ _-]*house"),
    ("jazzWaltz", r"jazz[ _-]*wal(?:tz)?"),
    ("jazzFusion", r"jazz[ _#-]*fusion"),
    ("jazzFunk", r"jazz[ _-]*funk"),
    ("eightBarBlues", r"(?:8|eight)[ _-]*bar[ _-]*blues"),
    ("bossaNova", r"bossa(?:[ _-]*nova|n)?"),
    ("chaChaCha", r"cha[ _-]*cha(?:[ _-]*cha)?"),
    ("latinBolero", r"(?:latin[ _-]*)?bolero"),
    ("cubanRumba", r"(?:cuban[ _-]*)?rumba"),
    ("newAge", r"new[ _-]*age"),
    ("hipHop", r"hip[ _-]*hop"),
    ("heavyMetal", r"(?:heavy[ _-]*)?metal"),
    ("bluegrass", r"bluegrass"),
    ("bebop", r"bebop"),
    ("gospel", r"gospel|spirituals[ _-]*&[ _-]*gospel"),
    ("smoothJazz", r"smooth[ _-]*jazz"),
    ("jazz", r"jazz|爵士"),
    ("funk", r"funk(?:y)?"),
    ("blues", r"blues|rythbl|blushuf(?=\d|$)"),
    ("disco", r"disco"),
    ("rock", r"rock|fastrok"),
    ("pop", r"pop(?=shuf|ball|[ _\d.-]|$)|流行"),
    ("country", r"countr(?:y)?"),
    ("samba", r"samba"),
    ("mambo", r"mambo"),
    ("salsa", r"salsa"),
    ("reggae", r"reggae|one[ _-]*drop"),
    ("ska", r"ska"),
    ("hipHop", r"boom[ _-]*bap"),
    ("house", r"house"),
    ("techno", r"techno"),
    ("trance", r"trance"),
    ("trap", r"trap"),
    ("lofi", r"lo[ _-]*fi"),
    ("punk", r"punk"),
    ("soul", r"soul"),
    ("waltz", r"waltz"),
    ("march", r"march"),
    ("swing", r"swing|big[ _-]*band"),
    ("classical", r"classical|古典"),
)
GROOVES = (
    ("half-time shuffle", r"half[ _-]*shuf(?:fle)?"),
    ("shuffle", r"shuf(?:f(?:le)?)?"),
    ("shuffle", r"blushuf"),
    ("one-drop", r"one[ _-]*drop"),
    ("two-step", r"(?:two|2)[ _-]*step"),
    ("two-feel", r"(?:two|2)[ _-]*feel"),
    ("half-time", r"half[ _-]*time"),
    ("four-on-the-floor", r"(?:4|four)[ _-]*on[ _-]*(?:the[ _-]*)?floor"),
    ("breakbeat", r"break[ _-]*beat"),
    ("backbeat", r"back[ _-]*beat"),
    ("straight", r"straight"),
    ("swing", r"swing"),
    ("triplet", r"triplet"),
    ("four-beat pulse", r"four[ _-]*beat"),
    ("boogie", r"boogie"),
    ("gallop", r"gallop"),
    ("disco", r"disco"),
    ("ballad", r"ballad|bald"),
    ("bossa", r"bossa(?:n)?"),
    ("samba", r"samba"),
    ("mambo", r"mambo"),
    ("salsa", r"salsa"),
    ("cha-cha", r"cha[ _-]*cha"),
    ("rumba", r"rumba"),
    ("bolero", r"bolero"),
    ("clave", r"clave"),
    ("songo", r"songo"),
    ("ska", r"ska"),
    ("march", r"march"),
    ("waltz", r"waltz|jazzwal"),
    ("brushes", r"brush(?:es)?"),
    ("train beat", r"train[ _-]*beat"),
    ("four-on-the-floor", r"4otf"),
)
PURPOSE = (
    ("fill", r"fills?|fill[ _-]*variations?"),
    ("intro", r"intro"),
    ("ending", r"ending|outro"),
    ("break", r"break|breakdown"),
    ("variation", r"variation|variant"),
    ("groove", r"grooves?|loops?|patterns?|rhythms?"),
)
PERCUSSION_CLASSES = {
    "half-time shuffle": ("halfTime", "shuffle"), "shuffle": ("shuffle",),
    "swing": ("swingRide", "shuffle"), "one-drop": ("oneDrop",),
    "half-time": ("halfTime",), "four-on-the-floor": ("four", "openHatFour"),
    "disco": ("four", "openHatFour"), "backbeat": ("backbeat", "sixteenthBackbeat",
        "brokenBackbeat", "twoBeatBackbeat"), "breakbeat": ("brokenBackbeat", "sixteenthBackbeat"),
}
PACK_ROOTS = {FOLDER, MIRROR, "75204个鼓软音源的节奏MIDI工程文件", "5万Loop节奏",
              "121首blues音乐"}
NUMBERED = re.compile(r"^(.*?[a-z][a-z _.-]*?)[ _.-]*(\d{1,4})([a-z]?)$", re.I)
VARIATION_BANK = re.compile(r"^\d{2,3}-s\d+@")
BANK_PREFIX = re.compile(r"^(?:(?:\d{2,3}-s\d+|\d{1,4})[@ _.-]+|\d{1,3}(?=[a-z]))")
PRODUCT_PREFIX = re.compile(r"^(?:ezx|sdx|s2|ezd)[@ _#.-]+")
NON_SERIES = {"groove", "loop", "fill", "beat", "pattern", "track", "song", "part",
              "variation", "midi", "intro", "ending", "outro", "demo"}
METER = re.compile(r"(?<!\d)([2-9]|1[012])\s*[/#-]\s*([248]|16)(?!\d)")
EXPLICIT_SONG_NUMBER = re.compile(r"(?:\b(?:op|bw?v|k|kv|hob|no|track|movement)\.?[ _-]*\d|^\d{1,3}[ -]+\S)")


def rules(entries):
    return tuple((name, re.compile(pattern)) for name, pattern in entries)


GENRES, GROOVES, PURPOSE = rules(GENRES), rules(GROOVES), rules(PURPOSE)


def normalize(value):
    return unicodedata.normalize("NFKC", value).casefold().strip()


@lru_cache(maxsize=65536)
def components(text, is_file):
    label = normalize(text)
    key = BANK_PREFIX.sub("", label, count=1)
    if not is_file:
        key = PRODUCT_PREFIX.sub("", key, count=1)
    # Underscores, digits and separators delimit template labels. A catalog
    # series such as POPSHUF or BLUSHUF also uses a familiar compound spelling.
    genre = next((name for name, expression in GENRES
                  if (m := expression.match(key)) and (
                      m.end() == len(key) or not key[m.end()].isalpha()
                      or key[m.end():].startswith(("shuf", "beat", "groove", "loop", "fill", "ball", "wal"))
                      or "流行" in key or "古典" in key or "爵士" in key
                  )), None)
    tokens = [key, *re.split("[_ @.-]+", key)]
    if is_file and genre:
        # The suffix can carry the feel even when attached to the genre.
        for _, expression in GENRES:
            m = expression.match(key)
            if m:
                tokens.append(key[m.end():])
                break
    groove = next((name for name, expression in GROOVES for token in tokens
                   if (m := expression.match(token)) and (
                       m.end() == len(token) or not token[m.end()].isalpha()
                   )), None)
    purpose = next((name for name, expression in PURPOSE for token in tokens
                     if (m := expression.match(token)) and (
                         m.end() == len(token) or not token[m.end()].isalpha()
                     )), None)
    return genre, groove, purpose


def classify_name(path, source, original_role):
    parts = path.replace("\\", "/").split("/")
    root = parts[0]
    pack = root in PACK_ROOTS or "鼓类" in root or source.startswith("Toontrack/")
    stem = normalize(PurePosixPath(parts[-1]).stem)
    genre, groove, purpose = components(stem, True)
    parent_genre = parent_groove = parent_purpose = None
    for parent in reversed(parts[:-1]):
        if ".zip" in parent.casefold() or ".rar" in parent.casefold():
            continue
        a, b, c = components(parent, False)
        if b and METER.search(parent) and a == b:
            # A meter bank such as SWING_6#8 names a feel within its pack.
            a = None
        parent_genre = parent_genre or a
        parent_groove = parent_groove or b
        parent_purpose = parent_purpose or c
    if not pack and original_role == "arrangement":
        # In an arrangement folder, accept explicit standalone templates and
        # directory labels. Keep ambiguous title tokens out of the genre votes.
        explicit_template = bool(purpose or (groove and re.search(r"\d[0-9a-z]?$", stem)))
        if not explicit_template:
            genre = groove = None
    purpose = purpose or parent_purpose or ("fill" if original_role == "fill" else None)
    intended_genre = genre or parent_genre
    intended_groove = groove or parent_groove
    meter = next((f"{m[1]}/{m[2]}" for part in reversed(parts[:-1])
                  if pack and (m := METER.search(part))), None)
    variant = NUMBERED.match(stem) if pack and not EXPLICIT_SONG_NUMBER.search(stem) else None
    family = take = None
    if variant and (intended_genre or intended_groove or genre or groove):
        prefix = re.sub(r"[^a-z0-9]", "", variant[1])
        if prefix and prefix not in NON_SERIES:
            parent = normalize(parts[-2]).removesuffix("::") if len(parts) > 2 else ""
            if re.search(r"\.(?:zip|rar|7z)$", parent):
                parent = ""
            root_key = "mirrored rhythm templates" if root in {FOLDER, MIRROR} else source or root
            family = "/".join(obj for obj in (root_key, parent, prefix) if obj)
            take = str(int(variant[2])) + variant[3]
    elif pack and (intended_genre or intended_groove) and len(parts) > 2:
        parent = normalize(parts[-2])
        if VARIATION_BANK.match(parent):
            family = "/".join((source or root, parent))
            take = stem
    scope = "filename" if genre or groove else "directory" if intended_genre or intended_groove else "unlabeled"
    return dict(
        genre=intended_genre, groove=intended_groove, purpose=purpose,
        scope=scope, meterHint=meter, family=family, take=take, isPack=pack,
    )


def read_entries(db):
    for path, source, role, ordinal, result in db.execute("""
        SELECT path, source, role, -1, result FROM baseline.files WHERE kind='midi'
        UNION ALL
        SELECT f.path || '::/' || m.path, m.source, m.role, m.ordinal, m.result
        FROM baseline.archive_members m JOIN baseline.files f ON f.id=m.archive_id
    """):
        row = json.loads(result) if result else {}
        yield (path, source, role, ordinal, row.get("hash"), row.get("equivalent"),
               row.get("meter"), row.get("kitNotes"), row.get("error"))


def build_index(baseline, index_path):
    with sqlite3.connect(index_path, timeout=60) as db:
        db.execute("ATTACH DATABASE ? AS baseline", (str(baseline),))
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript("""
            DROP TABLE IF EXISTS intents;
            CREATE TABLE intents (
              path TEXT NOT NULL, source TEXT NOT NULL, archived INTEGER NOT NULL,
              member_ordinal INTEGER NOT NULL,
              hash TEXT, event_hash TEXT, meter TEXT, kit_notes INTEGER, decode_error TEXT,
              genre TEXT, groove TEXT, purpose TEXT, scope TEXT, meter_hint TEXT,
              family TEXT, take TEXT, is_pack INTEGER NOT NULL,
              PRIMARY KEY(path, member_ordinal)
            );
        """)
        batch = []
        for path, source, role, ordinal, digest, events, meter, kit_notes, error in read_entries(db):
            info = classify_name(path, source, role)
            batch.append((path, source, ordinal >= 0, ordinal, digest, events, meter, kit_notes, error,
                          info["genre"], info["groove"], info["purpose"], info["scope"],
                          info["meterHint"], info["family"], info["take"], info["isPack"]))
            if len(batch) >= 4000:
                db.executemany("INSERT INTO intents VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", batch)
                batch.clear()
        if batch:
            db.executemany("INSERT INTO intents VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", batch)
        db.executescript("""
            CREATE INDEX intents_hash ON intents(hash);
            CREATE INDEX intents_family ON intents(family) WHERE family IS NOT NULL;
        """)
        db.commit()


def summarize(index_path, profiles):
    with sqlite3.connect(index_path, timeout=60) as db:
        db.execute("ATTACH DATABASE ? AS profiles", (str(profiles),))
        coverage = dict(db.execute("""
            SELECT CASE archived WHEN 1 THEN 'archive' ELSE 'loose' END, count(*) FROM intents GROUP BY archived
        """))
        decoded = db.execute("SELECT count(*),count(DISTINCT hash) FROM intents WHERE hash IS NOT NULL").fetchone()
        scopes = dict(db.execute("""
            SELECT priority,count(*) FROM (
              SELECT hash,min(CASE scope WHEN 'filename' THEN '1 filename'
                WHEN 'directory' THEN '2 directory' ELSE '3 unlabeled' END) priority
              FROM intents WHERE hash IS NOT NULL GROUP BY hash)
            GROUP BY priority
        """))
        by_genre = dict(db.execute("""
            SELECT genre,count(DISTINCT hash) FROM intents WHERE hash IS NOT NULL AND genre IS NOT NULL
            GROUP BY genre ORDER BY 2 DESC
        """))
        by_groove = dict(db.execute("""
            SELECT groove,count(DISTINCT hash) FROM intents WHERE hash IS NOT NULL AND groove IS NOT NULL
            GROUP BY groove ORDER BY 2 DESC
        """))
        by_purpose = dict(db.execute("""
            SELECT purpose,count(DISTINCT hash) FROM intents WHERE hash IS NOT NULL AND purpose IS NOT NULL
            GROUP BY purpose ORDER BY 2 DESC
        """))
        conflicts = db.execute("""
            SELECT count(*) FROM (
              SELECT hash FROM intents WHERE hash IS NOT NULL AND scope='filename' AND genre IS NOT NULL
              GROUP BY hash HAVING count(DISTINCT genre)>1
            )
        """).fetchone()[0]
        metered = dict(db.execute("""
            SELECT CASE WHEN meter IS NULL THEN 'header unspecified'
                        WHEN meter=meter_hint THEN 'agreement' ELSE 'different header' END,
                   count(DISTINCT hash)
            FROM intents WHERE hash IS NOT NULL AND meter_hint IS NOT NULL GROUP BY 1
        """))
        families = db.execute("""
            SELECT family, count(DISTINCT event_hash) variants, count(DISTINCT take) takes
            FROM intents WHERE family IS NOT NULL AND event_hash IS NOT NULL
            GROUP BY family HAVING variants>=2 AND takes>=2 ORDER BY variants DESC
        """).fetchall()
        qualified = {family for family, _, _ in families}
        family_members = set()
        family_events = defaultdict(set)
        family_labels = defaultdict(set)
        for family, genre, digest, event_hash in db.execute("""
            SELECT family,genre,hash,event_hash FROM intents
            WHERE family IS NOT NULL AND hash IS NOT NULL
        """):
            if family in qualified:
                family_members.add(digest)
                family_events[family].add(event_hash)
                if genre:
                    family_labels[family].add(genre)
        # If two named series contain the same normalized variants, keep both
        # names in the private index while counting their material once.
        event_sets = defaultdict(set)
        for family, events in family_events.items():
            event_sets[frozenset(events)].update(family_labels[family])
        style_families = Counter()
        for labels in event_sets.values():
            if len(labels) == 1:
                style_families[next(iter(labels))] += 1
            else:
                style_families["Mixed or unassigned"] += 1
        evidence = defaultdict(Counter)
        # Ignore conflicting aliases when scoring agreement with the actual rhythm.
        cues = dict(db.execute("""
            SELECT hash,min(groove) FROM intents
            WHERE hash IS NOT NULL AND groove IS NOT NULL AND is_pack=1
            AND coalesce(purpose,'') NOT IN ('fill','intro','ending','break')
            GROUP BY hash HAVING count(DISTINCT groove)=1
        """))
        seen = set()
        for raw, in db.execute("""
            SELECT result FROM profiles.files WHERE result IS NOT NULL
            UNION ALL SELECT result FROM profiles.archive_members
        """):
            row = json.loads(raw)
            digest = row.get("hash")
            groove = cues.get(digest)
            categories = PERCUSSION_CLASSES.get(groove)
            patterns = (row.get("observations") or {}).get("profiles", {})
            if not categories or not patterns or digest in seen or not row.get("kitNotes"):
                continue
            seen.add(digest)
            values = evidence[groove]
            values["files"] += 1
            values["recognizedBars"] += sum(p["bars"] for p in patterns.values())
            values["matchingBars"] += sum(patterns.get(key, {}).get("bars", 0) for key in categories)
        return dict(
            coverage=coverage, decodedPaths=decoded[0], distinctDecoded=decoded[1], scope=scopes,
            explicitGenreConflicts=conflicts, genres=by_genre, grooves=by_groove, purposes=by_purpose,
            namedMeters=metered,
            numberedFamilies=len(families), distinctFamilySets=len(event_sets),
            familyMembers=len(family_members), familyGenres=dict(style_families),
            evidence=evidence,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "profiles", "index"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--summary-only", action="store_true")
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    if len({p.resolve() for p in (args.baseline, args.profiles, args.index)}) != 3:
        parser.error("use a separate output database")
    if not args.summary_only:
        if args.index.exists() and not args.rebuild:
            parser.error("output database already exists; choose another path or use --rebuild")
        build_index(args.baseline, args.index)
    print(json.dumps(summarize(args.index, args.profiles), indent=2, ensure_ascii=False))
