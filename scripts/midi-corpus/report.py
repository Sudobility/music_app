"""Summarize coverage and aggregate measurements without exporting source notes."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sqlite3
import statistics

STYLE_ADDITIONS = {
    "jazzFusion": r"(?:^|[/@])(?:jazz[# _-]+fusion|fusion)(?:/|$)",
    "latinBolero": r"(?:^|[/@])bolero(?:/|$)",
    "chaChaCha": r"(?:^|[/@])cha[- _]?cha(?:[- _]?cha)?(?:/|$)",
    "cubanRumba": r"(?:^|[/@])rumba(?:/|$)",
    "newAge": r"(?:^|[/@])new[- _]?age(?:/|$)",
    "gospel": r"(?:^|[/@ ])(?:spirituals&)?gospel(?:[/ ]|$)",
}


def stats(database):
    output = {}
    with sqlite3.connect(database, timeout=60) as db:
        inventory = db.execute("""
            SELECT kind,count(*),sum(available),sum(size) FROM files GROUP BY kind ORDER BY kind
        """).fetchall()
        output["inventory"] = {kind: dict(paths=paths, available=available, bytes=size)
                               for kind, paths, available, size in inventory}
        output["zero_byte_midis"] = db.execute(
            "SELECT count(*) FROM files WHERE kind='midi' AND size=0"
        ).fetchone()[0]
        output["inventory_errors"] = int(db.execute(
            "SELECT value FROM metadata WHERE key='inventory_errors'"
        ).fetchone()[0])
        reused = db.execute("SELECT value FROM metadata WHERE key='aliases_reused'").fetchone()
        output["aliases_reused"] = int(reused[0]) if reused else 0
        tables = {name for name, in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "header_probe" in tables:
            output["header_probe"] = dict(db.execute(
                "SELECT result,count(*) FROM header_probe GROUP BY result"
            ))
        output["other_extensions"] = dict(db.execute("""
            SELECT extension, count(*) FROM files WHERE kind IN ('project','other')
            GROUP BY extension ORDER BY count(*) DESC LIMIT 20
        """))
        inputs = """
            SELECT path,style,source,role,result,0 AS member FROM files
            WHERE kind='midi' AND result IS NOT NULL
        """
        if "archive_members" in tables:
            output["archives"] = dict(zip(("checked","errors"), db.execute(
                "SELECT count(*),coalesce(sum(error IS NOT NULL),0) FROM archive_status"
            ).fetchone()))
            inputs += """
                UNION ALL SELECT f.path || '::' || m.path,m.style,m.source,m.role,m.result,1 AS member
                FROM archive_members m JOIN files f ON m.archive_id=f.id
            """
        output["archive_fallback"] = {}
        output["archive_entries_recovered"] = 0
        for table in ("archive_retry", "archive_unar_retry", "archive_zip_repair"):
            if table in tables:
                output["archive_fallback"][table] = dict(db.execute(
                    f"SELECT outcome,count(*) FROM {table} GROUP BY outcome"
                ))
                output["archive_entries_recovered"] += db.execute(
                    f"SELECT coalesce(sum(recovered),0) FROM {table}"
                ).fetchone()[0]
        output["pending_local_midi"] = db.execute("""
            SELECT count(*) FROM files WHERE kind='midi' AND available=1 AND result IS NULL
        """).fetchone()[0]
        output["errors"] = {}
        attempted = Counter()
        valid = Counter()
        failures = defaultdict(Counter)
        bytes_hashes = set()
        signatures = set()
        meters = Counter()
        alternate_timing = Counter()
        styles = Counter()
        per_style = defaultdict(dict)
        packs = defaultdict(Counter)
        candidates = defaultdict(set)
        candidate_sources = defaultdict(Counter)
        labels = {name: re.compile(pattern, re.I) for name, pattern in STYLE_ADDITIONS.items()}
        notes = 0
        for path, style, source, role, raw, from_archive in db.execute(inputs):
            medium = "archived" if from_archive else "loose"
            attempted[medium] += 1
            result = json.loads(raw)
            if issue := result.get("error"):
                reason = re.split(r"[:(]", issue, maxsplit=1)[0].strip()
                failures[medium][reason] += 1
                continue
            valid[medium] += 1
            if result.get("timing"):
                alternate_timing[result["timing"]] += 1
            notes += result.get("notes", 0)
            bytes_hashes.add(result["hash"])
            normalized = result["equivalent"]
            signatures.add(normalized)
            meters[result["meter"] or "unknown"] += 1
            directory = path.rpartition("/")[0]
            for name, regex in labels.items():
                if regex.search(directory):
                    style = name
                    if normalized not in candidates[name]:
                        candidates[name].add(normalized)
                        candidate_sources[name][source] += 1
                    break
            styles[style] += 1
            drums = result.get("drums")
            if (style == "unknown" or role == "fill" or not result.get("kitNotes") or not drums
                    or 2 * drums["mappedHits"] < drums["hits"]):
                continue
            bars = result["observations"]["bars"]
            fractions = {name: count / bars for name, count in drums.items()
                         if name not in {"hits","mappedHits"}}
            if normalized not in per_style[style]:
                per_style[style][normalized] = (bars, fractions)
                packs[style][source] += 1
        output.update(
            attempted=dict(attempted), decoded=dict(valid), errors=dict(failures),
            unique_bytes=len(bytes_hashes), unique_event_streams=len(signatures),
            note_events_including_duplicates=notes, meters=dict(meters), style_tags=dict(styles),
            alternate_timing=dict(alternate_timing),
            added_style_labels={key: dict(unique_streams=len(values), source_counts=candidate_sources[key])
                                for key, values in sorted(candidates.items())},
            drum_traits={style: dict(files=len(values), bars=sum(bars for bars, _ in values.values()),
                                     sources=dict(packs[style]),
                                     percentages={key: round(100 * statistics.mean(item[key]
                                                  for _, item in values.values()), 1)
                                                  for key in next(iter(values.values()))[1]})
                         for style, values in sorted(per_style.items())},
        )
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    print(json.dumps(stats(parser.parse_args().database), indent=2, ensure_ascii=False))
