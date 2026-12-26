"""Check that every byte-distinct decoded MIDI in the baseline has a profile."""
import argparse
import json
from pathlib import Path
import sqlite3


def verify(baseline, profiles):
    with sqlite3.connect(":memory:") as db:
        db.execute("ATTACH DATABASE ? AS baseline", (str(baseline),))
        db.execute("ATTACH DATABASE ? AS profiles", (str(profiles),))
        for namespace, table in (("baseline", "expected"), ("profiles", "measured")):
            db.execute(f"""
                CREATE TEMP TABLE {table} AS
                SELECT json_extract(result,'$.hash') AS hash FROM {namespace}.files
                WHERE kind='midi' AND json_extract(result,'$.hash') IS NOT NULL
                UNION SELECT json_extract(result,'$.hash') AS hash FROM {namespace}.archive_members
                WHERE json_extract(result,'$.hash') IS NOT NULL
            """)
            db.execute(f"CREATE UNIQUE INDEX {table}_hash ON {table}(hash)")
        missing = db.execute("""
            SELECT count(*) FROM expected e WHERE NOT EXISTS (SELECT 1 FROM measured m WHERE m.hash=e.hash)
        """).fetchone()[0]
        outside = db.execute("""
            SELECT count(*) FROM measured m WHERE NOT EXISTS (SELECT 1 FROM expected e WHERE e.hash=m.hash)
        """).fetchone()[0]
        return {
            "expected": db.execute("SELECT count(*) FROM expected").fetchone()[0],
            "profiled": db.execute("SELECT count(*) FROM measured").fetchone()[0],
            "missing": missing,
            "extra": outside,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("profiles", type=Path)
    args = parser.parse_args()
    result = verify(args.baseline, args.profiles)
    print(json.dumps(result, indent=2))
    if result["missing"]:
        raise SystemExit(1)
