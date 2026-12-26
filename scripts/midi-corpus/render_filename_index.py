"""Render aggregate filename-intent findings without exposing the private index."""
import argparse
import json
from pathlib import Path


def render(data, index):
    total = sum(data["coverage"].values())
    counts = data["scope"]
    filename = counts.get("1 filename", 0)
    directory = counts.get("2 directory", 0)
    unknown = counts.get("3 unlabeled", 0)
    conflicts = data["explicitGenreConflicts"]
    conflict_note = (f" The index also retains {conflicts:,} exact-copy groups whose filenames give "
                     "conflicting genre cues." if conflicts else "")
    lines = [
        "# Filename and groove index for the full MIDI corpus", "",
        f"The index covers **{total:,} MIDI entries** across loose files and archive members. "
        f"It includes all **{data['decodedPaths']:,} decoded entries**, representing "
        f"**{data['distinctDecoded']:,} byte-distinct MIDI files**.", "",
        "## What the names tell us", "",
        "| Best available label | Distinct decoded files |",
        "| --- | ---: |",
        f"| Explicit genre or groove cue in the filename | {filename:,} |",
        f"| Genre or groove cue in an ancestor folder | {directory:,} |",
        f"| No usable cue | {unknown:,} |",
        "",
        f"The index identifies **{data['numberedFamilies']:,} named variation series** covering "
        f"**{data['familyMembers']:,} byte-distinct files**. Those series contain "
        f"**{data['distinctFamilySets']:,} distinct sets of normalized variants** after identical series are collapsed."
        + conflict_note,
        "",
        "Numbered takes are grouped within their pack or identifiable variation bank. A song title or movement number "
        "in a song collection is insufficient to define a groove family. A filename cue such as pop shuffle, jazz waltz, "
        "or mambo stays in the index even when the rhythm detector recognizes only a shared backbeat.",
        "",
        "## Groove cues found in names", "",
        "| Cue | Distinct decoded files |",
        "| --- | ---: |",
    ]
    for cue, count in list(data["grooves"].items())[:16]:
        lines.append(f"| {cue.capitalize()} | {count:,} |")
    lines.extend([
        "",
        "These counts include cues inherited from a named bank. A file can have different names across copies, "
        "so the rows can overlap. The private index records whether each cue came from a filename or folder.",
        "",
        "## Cross-check against measured drum patterns", "",
        "| Intended cue | Measured files | Recognized bars | Bars matching the detector's supported categories |",
        "| --- | ---: | ---: | ---: |",
    ])
    for cue, evidence in sorted(data["evidence"].items(), key=lambda item: -item[1]["files"]):
        total_bars = evidence["recognizedBars"]
        pct = 100 * evidence["matchingBars"] / total_bars if total_bars else 0
        lines.append(f"| {cue.capitalize()} | {evidence['files']:,} | {total_bars:,} | {pct:.1f}% |")
    lines.extend([
        "",
        "The cross-check uses detected bars from labeled drum packs and excludes named fills, intros, and endings. "
        "A low match rate can reflect a broad bank label, another feel within a file, a meter mismatch, or a detector "
        "that lacks the relevant percussion roles. It does not erase the original label.",
        "",
        "## Using the index for generation", "",
        "Use the genre and intended groove to look up a named family. Use measured drum and bass features to explain "
        "its recurring accents and differences between takes. The existing generator catalog supplies compatible "
        "measured options. Labels for styles such as mambo, clave, or brush playing remain evidence for review "
        "where the current 4/4 kit detector lacks a matching pattern.",
        "",
        f"The queryable SQLite index is at `{index}`. It contains private file paths and labels. "
        "The report contains aggregates and can be shared separately.",
        "",
        "```sh",
        'python3 scripts/midi-corpus/filename_index.py "$CORPUS_DB" "$PROFILE_DB" "$FILENAME_INDEX"',
        "```",
    ])
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path)
    parser.add_argument("index", type=Path)
    args = parser.parse_args()
    print(render(json.loads(args.summary.read_text()), args.index), end="")
