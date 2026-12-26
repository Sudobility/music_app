"""Render coverage and genre patterns from the completed profile pass."""
import argparse
import json
from pathlib import Path


def percentage(value, total):
    return f"{100 * value / total:.1f}%" if total else "—"


def render(summary, catalog, coverage):
    active = {style: [x for x in grooves if not x.get("legacy")]
              for style, grooves in catalog["genres"].items()}
    active = {style: grooves for style, grooves in active.items() if grooves}
    patterns = sum(len(grooves) for grooves in active.values())
    legacy = sum(bool(g.get("legacy")) for grooves in catalog["genres"].values() for g in grooves)
    desc = summary["coverage"]
    lines = [
        "# Whole-corpus groove and phrasing analysis", "",
        f"The second pass profiled **{coverage['profiled']:,} byte-distinct MIDI files and archive members**. "
        f"Content hashes matched **{coverage['expected'] - coverage['missing']:,} of "
        f"{coverage['expected']:,}** distinct MIDI files decoded in the first pass. "
        f"Repeated copies share one result. {coverage['missing']:,} first-pass hashes are missing from this pass.",
        "",
        f"The generator catalog uses **{patterns} patterns across {len(active)} genres** from this pass. "
        f"It also retains {legacy} earlier pattern names for saved project locks. "
        "The figures count groups with enough evidence to use, rather than each unique MIDI bar or rendition.",
        "",
        "## Evidence and coverage", "",
        f"- {desc.get('roleProfiles', 0):,} streams had quarter-note-based role statistics. "
        f"{desc.get('noMusicalGrid', 0):,} used SMPTE timecode or independent sequences, so their event "
        "counts are recorded separately from musical-grid statistics.",
        f"- The kit-pattern extractor found candidate patterns in {desc.get('eligibleDrumFiles', 0):,} files. "
        "The runtime catalog uses compatible 4/4 charts with a General MIDI kit and a corroborating genre label.",
        f"- {summary['styles'].get('unknown', 0):,} files had no reliable genre from their folder or filename. "
        "Their musical statistics still count in the corpus summary. They do not vote for a specific genre.",
        "- Groove evidence uses at least ten distinct normalized event streams and 32 bars. "
        "The usual gate is two source groups. Explicitly labeled Drum and Bass, Speed Garage, and Breakbeat House packs "
        "can supply pack-specific patterns. Identical event streams and byte-identical files receive a single vote.",
        "",
        "## Track roles across the collection", "",
        "Roles are inferred from General MIDI programs and simultaneous onsets. A chord-role tag describes "
        "how the MIDI track plays, while a lead-role tag means the track did not meet the chord-role rule. "
        "These tags do not identify which instrument carries the tune in every arrangement.",
        "",
        "| Role | Tracks | Note attacks | Attacks on quarter-note beats | Offbeat eighths | Triplet subdivisions | Notes up to 0.7 quarter notes |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for role in ("drums", "bass", "chords", "lead"):
        stats = summary["roles"].get(role, {})
        if not stats:
            continue
        attacks = stats["onsets"]
        short = percentage(stats["duration0"] + stats["duration1"], stats["notes"])
        lines.append(
            f"| {role.capitalize()} | {stats['tracks']:,} | {attacks:,} | "
            f"{percentage(stats['beat'], attacks)} | {percentage(stats['offbeatEighth'], attacks)} | "
            f"{percentage(stats['triplet'], attacks)} | {short if role != 'drums' else '—'} |"
        )
    lines.extend([
        "",
        "### Pitched-part phrasing by folder label",
        "",
        "| Labeled style | Profiled files | Bass attacks on quarter-note beats | Short chord notes | Repeated or stepwise lead intervals |",
        "| --- | ---: | ---: | ---: | ---: |",
    ])
    for style in ("funk", "rock", "jazz", "blues", "pop", "country", "hipHop", "house", "classical"):
        group = summary["genreRoles"].get(style, {})
        bass = group.get("bass", {})
        chords = group.get("chords", {})
        lead = group.get("lead", {})
        links = sum(lead.get(f"interval{index}", 0) for index in range(5))
        lines.append(
            f"| {style} | {summary['styles'].get(style, 0):,} | "
            f"{percentage(bass.get('beat', 0), bass.get('onsets', 0))} | "
            f"{percentage(chords.get('duration0', 0) + chords.get('duration1', 0), chords.get('notes', 0))} | "
            f"{percentage(lead.get('interval0', 0) + lead.get('interval1', 0), links)} |"
        )
    lines.extend(["", "## Patterns available to generation", "",
                  "| Genre | Patterns | Supporting bars | Patterns with measured bass alignment |",
                  "| --- | --- | ---: | ---: |"])
    for style, grooves in active.items():
        names = ", ".join(g["name"] for g in grooves)
        bars = sum(g["evidence"]["bars"] for g in grooves)
        paired = sum("bass" in g for g in grooves)
        lines.append(f"| {style} | {names} | {bars:,} | {paired} |")
    lines.extend(["", "A piece selects one pattern and holds its core attacks. Optional hits and phrase accents "
                  "vary within that pattern. A saved pattern name carries through region rewrites. "
                  "For styles or meters without enough evidence, the generator keeps the authored groove options.",
                  "", "## Reproduce", "",
                  "Run the second pass against the first pass's SQLite checkpoint. Keep both databases outside Git.",
                  "", "```sh",
                  'python3 scripts/midi-corpus/prepare_profiles.py "$CORPUS_DB" "$PROFILE_DB"',
                  'export MOOSIAC_MIDI_PATTERNS=1 MOOSIAC_MIDI_FULL_PROFILES=1',
                  'python3 scripts/midi-corpus/run.py "$PROFILE_DB" --workers 8',
                  'python3 scripts/midi-corpus/archives.py "$PROFILE_DB"',
                  'python3 scripts/midi-corpus/retry_archives.py "$PROFILE_DB" --unar',
                  'python3 scripts/midi-corpus/verify_profiles.py "$CORPUS_DB" "$PROFILE_DB"',
                  'python3 scripts/midi-corpus/expand_catalog.py "$PROFILE_DB" "$PREVIOUS_CATALOG" --summary "$PROFILE_SUMMARY"',
                  "```", ""])
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("summary", "catalog", "coverage"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(render(*(json.loads(path.read_text()) for path in (args.summary, args.catalog, args.coverage))), end="")
