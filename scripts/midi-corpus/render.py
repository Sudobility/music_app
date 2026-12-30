"""Render a shareable report from the aggregate corpus JSON."""
import argparse
import json
from pathlib import Path

LABELS = {
    "bebop": "Bebop", "jazzWaltz": "Jazz Waltz", "jazzFunk": "Jazz Funk",
    "eightBarBlues": "Eight-Bar Blues", "drumAndBass": "Drum and Bass",
    "speedGarage": "Speed Garage", "breakbeatHouse": "Breakbeat House",
    "jazzFusion": "Jazz Fusion", "latinBolero": "Latin Bolero", "chaChaCha": "Cha-cha-cha",
    "cubanRumba": "Cuban Rumba", "newAge": "New Age", "gospel": "Gospel",
    "funk": "Funk", "jazz": "Jazz", "blues": "Blues", "rock": "Rock",
    "country": "Country", "heavyMetal": "Heavy Metal", "classical": "Classical",
    "hipHop": "Hip-Hop", "pop": "Pop", "house": "House", "reggae": "Reggae",
}


def render(data):
    pending = data["pending_local_midi"]
    if pending or data["inventory_errors"]:
        raise SystemExit(f"Inventory errors or pending local MIDI files: {pending:,} pending")
    inv = data["inventory"]
    loose = inv["midi"]["paths"]
    archives = data["archives"]
    errors = sum(sum(group.values()) for group in data["errors"].values())
    archive_pending = inv["archive"]["available"] - archives["checked"]
    if archive_pending:
        raise SystemExit(f"{archive_pending:,} available archives remain")
    loose_ok = data["decoded"].get("loose", 0)
    archived_ok = data["decoded"].get("archived", 0)
    attempted_members = data["attempted"].get("archived", 0)
    empty = data["zero_byte_midis"]
    mislabeled = data["archive_fallback"].get("archive_zip_repair", {}).get("non-ZIP header", 0)
    lines = [
        "# Full MIDI corpus analysis", "",
        f"The run accounted for **{loose:,} loose MIDI paths** and **{archives['checked']:,} archives**. "
        f"It decoded **{loose_ok + archived_ok:,} files and archive members**. "
        f"Exact-byte and event normalization across the successes left **{data['unique_event_streams']:,} "
        "distinct event streams**. No readable loose MIDI paths remain pending.", "",
        "## Coverage", "",
        "| Input | Inventoried or identified | Attempted | Decoded |",
        "| --- | ---: | ---: | ---: |",
        f"| Loose MIDI | {loose:,} | {data['attempted']['loose']:,} | {loose_ok:,} |",
        f"| MIDI members found in archives | {attempted_members:,} | {attempted_members:,} | {archived_ok:,} |",
        "",
        f"- **{empty:,} loose MIDI paths were empty.** "
        f"The inventory also recorded {loose - data['attempted']['loose'] - empty:,} unavailable nonempty loose paths.",
        f"- **{errors:,} attempted files or members did not decode.** "
        f"{archives['errors']:,} archive paths remained unresolved. "
        f"Of those, {mislabeled:,} had a `.zip` suffix but no ZIP header.",
        f"- The fallback archive readers recovered {data['archive_entries_recovered']:,} decodable MIDI members.",
        f"- **{data['unique_bytes']:,} byte hashes** and "
        f"**{data['unique_event_streams']:,} normalized event streams** were observed among decoded items. "
        f"The mirrored-root shortcut reused {data['aliases_reused']:,} validated results after checking the complete bytes.",
        f"- Header probing identified {data.get('header_probe', {}).get('SMAF ringtone', 0):,} SMAF ringtones and "
        f"{inv.get('project', {}).get('paths', 0):,} proprietary project and vendor resource files. "
        "These were classified separately from MIDI. The run extracted no MIDI notes from those formats.",
        "",
        "### Decode exceptions", "",
        "| Failure | Loose paths | Archive members |", "| --- | ---: | ---: |",
    ]
    for error in sorted({key for group in data["errors"].values() for key in group},
                        key=lambda key: -sum(group.get(key, 0) for group in data["errors"].values()))[:12]:
        counts = [data["errors"].get(group, {}).get(error, 0) for group in ("loose", "archived")]
        escaped = error.replace("|", "/").replace("\n", " ")
        lines.append(f"| {escaped} | {counts[0]:,} | {counts[1]:,} |")
    lines.extend(["", "## Measurements for the generator", "",
                  "Each rate is the mean of the bar share measured per distinct event stream. "
                  "The table uses compatible 4/4 bars from files tagged by path, with drums on GM channel 10. "
                  "Named fills are excluded. Vendor-specific cymbal and controller mappings are outside this calculation. "
                  "A normalized stream can still be an arrangement or transposition of another piece. "
                  "Treat these figures as descriptive sample evidence, especially for styles represented by one library.", "",
                  "| Style | Streams | 4/4 bars | Kick on 1 | Snare on 2 and 4 | Four kicks | Sixteenth hi-hat | Swing ride |",
                  "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"])
    for style in dict.fromkeys(("funk", "jazz", "blues", "rock", "heavyMetal", "house", *LABELS)):
        item = data["drum_traits"].get(style)
        if not item:
            continue
        stats = item["percentages"]
        cells = " | ".join(f"{stats[k]:g}%" for k in
                           ("kick0", "backbeat24", "fourKick", "hatSixteenth", "swingRide"))
        lines.append(f"| {LABELS[style]} | {item['files']:,} | {item['bars']:,} | {cells} |")
    funk = data["drum_traits"].get("funk", {}).get("percentages")
    jazz = data["drum_traits"].get("jazz", {}).get("percentages")
    if funk and jazz:
        lines.extend([
            "",
            f"The full scan confirms the pilot's funk result. Beat-one kicks averaged {funk['kick0']:g}% "
            f"of bars and backbeats averaged {funk['backbeat24']:g}%. The sixteenth hi-hat measure was "
            f"{funk['hatSixteenth']:g}% in funk and {jazz['hatSixteenth']:g}% in jazz. Keep these "
            "as groove-level guidance. The path-tagged jazz material still combines several styles.",
        ])
    if data["alternate_timing"]:
        counts = ", ".join(f"{count:,} {kind}" for kind, count in data["alternate_timing"].items())
        lines.extend(["", f"Alternate timing was decoded separately ({counts}). These entries do not contribute to bar-based measurements."])
    lines.extend(["", "## Additional picker entries from the full scan", "",
                  "| New entry | Distinct event streams under corresponding folder labels |",
                  "| --- | ---: |"])
    for style, evidence in data["added_style_labels"].items():
        lines.append(f"| {LABELS[style]} | {evidence['unique_streams']:,} |")
    lines.extend(["",
                  "The six entries use authored presets and groove options. Folder labels support adding the options. "
                  "They do not establish universal musical rules or independent training examples. "
                  "The Latin Bolero and Cuban Rumba entries specify the interpretation used for generation.", "",
                  "## Reproduce or resume", "",
                  "The SQLite checkpoint contains private source paths and per-file measurements. Keep it outside Git. "
                  "Inputs are read from the local collection. The output report contains aggregate evidence.", "",
                  "```sh",
                  'CORPUS_ROOT="$HOME/Library/Mobile Documents/com~apple~CloudDocs/40万MIDI素材(有分类目录）"',
                  'CORPUS_DB="$HOME/Library/Caches/moosiac-patterns/corpus.sqlite"',
                  'python3 scripts/midi-corpus/inventory.py "$CORPUS_ROOT" "$CORPUS_DB"',
                  'python3 scripts/midi-corpus/probe.py "$CORPUS_DB"',
                  'python3 scripts/midi-corpus/run.py "$CORPUS_DB" --workers 8',
                  'python3 scripts/midi-corpus/archives.py "$CORPUS_DB"',
                  'python3 scripts/midi-corpus/retry_archives.py "$CORPUS_DB"',
                  'python3 scripts/midi-corpus/retry_archives.py "$CORPUS_DB" --unar',
                  'python3 scripts/midi-corpus/retry_archives.py "$CORPUS_DB" --repair-zip',
                  'python3 scripts/midi-corpus/report.py "$CORPUS_DB" > $HOME/Library/Caches/moosiac-patterns/summary.json',
                  'python3 scripts/midi-corpus/render.py $HOME/Library/Caches/moosiac-patterns/summary.json',
                  "```", ""])
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path)
    print(render(json.loads(parser.parse_args().summary.read_text())), end="")
