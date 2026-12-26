# MIDI genre-pattern pilot results

The 2,000-file sample supports the **beat-one kick and snare backbeat** already used by the main funk grooves in `music_api`. Sixteenth-note hi-hats also recur, while quiet-to-loud snare contrast varies substantially by source. The jazz sample combined several kinds of playing and was dominated by one song collection. The results support keeping the existing options. They do not establish a new groove or justify changing the ShapeShyft prompts.

## Coverage

| Group | Candidate paths in selected folders | Sampled | Decoded | Distinct MIDI bytes | Estimated families |
| --- | ---: | ---: | ---: | ---: | ---: |
| Funk | 3,827 | 800 | 733 | 627 | 209 |
| Jazz | 3,246 | 800 | 799 | 721 | 241 |
| Blues | 189 | 189 | 189 | 155 | 39 |
| Controls | 3,383 | 211 | 211 | 211 | 175 |
| **Total** | **10,645** | **2,000** | **1,932** | **1,707** | **657** |

The 11 unused blues slots went to controls. Totals for distinct files and families account for overlaps across groups. The input sample was about 23 MB. Two Bun processes completed the final decode and extraction in about 1.5 seconds on this machine, with files already available locally. That timing does not include iCloud downloads or predict throughput for the full library.

Of the 68 failures, 67 lacked a valid MIDI signature and one had no notes. Sixty-five invalid files began with four zero bytes. Their cause was unverified. Among the decoded files, 76 had no time signature at tick zero, 55 disagreed with a recognizable meter in the pack path, and 15 had multiple signatures or a delayed initial signature. The main groove analysis requires a consistent 4/4 grid and excludes path/metadata conflicts. Very short drum-pack clips can contribute a first bar if they reach beat three.

## Duplicate and variation review

- **Exact copies.** The 1,932 decoded files collapsed to 1,707 distinct byte hashes and 1,705 distinct normalized event signatures. Within the sample, 80 same-name pairs across rhythm-template roots and 34 across the blues-song roots were byte-identical. These are counts of matching pairs.
- **Blues templates.** All 121 files from the `8b` and `12b` template folders fell into five filename families containing 24–25 key and tempo variants each. Whole files ran about 584–1,168 quarter notes. The short labels do not describe the full file length. All 121 whole-file transposition-normalized event signatures were distinct, so exact event matching alone would have treated them as separate examples. Filename grouping supplies a conservative relationship for the pilot. Confirming each family's underlying musical equivalence would require phrase-level comparison.
- **Pack variations.** The 657-family estimate merges exact aliases, normalized equivalents and pack or filename groups. Related drum takes can be grouped too broadly or missed when naming changes. The held-out split is deterministic and operates on these estimated families. It does not establish that all renditions of a song stayed together.

## Measured drum traits

Percentages are **average within-family shares of eligible bars**. Each family gets equal weight. Path labels determine style. The primary view uses General MIDI channel 10 and recognizable kit-note numbers. Named fills are excluded here, but some fills within full songs will remain. An eligible bar contains at least three drum hits. An eligible file has at least half its hits mapped to the drum roles measured here.

| Trait | Funk, 78 families | Jazz, 78 families | Controls, 53 families |
| --- | ---: | ---: | ---: |
| Kick on beat one | 91% | 75% | 84% |
| Snare on both beats two and four | 77% | 50% | 49% |
| At least one closed hi-hat on an odd sixteenth | 58% | 21% | 18% |
| Both a quiet and a loud snare hit in the bar | 34% | 8% | 35% |
| Odd-sixteenth hi-hat and snare contrast in the same bar | 25% | 3% | 7% |
| Kick on all four beats | 6% | 18% | 17% |
| Ride on all four beats plus a swung offbeat after beat two or four | 0% | 7% | 2% |
| Pedal hi-hat on both beats two and four | 6% | 11% | 6% |

Onset comparisons use a tolerance of 0.06 quarter notes. Quiet means MIDI velocity 50 or below and loud means 85 or above. This is a velocity contrast measure. It does not identify a ghost-note articulation or determine whether a note is musically accented.

| Existing `music_api` groove | Assessment |
| --- | --- |
| Funk · **on the one** | The beat-one kick and snare backbeat recur on 88% and 85% of held-out bars by family average. Removing the largest group, the rhythm templates, gave 93% and 70%. The kick downbeat also recurs in the controls. These results support the existing anchors without validating its full kick and hat placements. |
| Funk · **sixteenth funk with ghost notes** | The sixteenth-hat proxy rose to 70% in held-out families. Snare contrast was 5% in rhythm templates, 78% in BFD and 86% in the small GM-channel Toontrack funk subset. The two traits co-occur, with substantial source variation. The fixed ghost-note count and exact velocity range remain unverified. |
| Funk · **half-time shuffle** and **disco-funk** | Snare on beat three alone appeared in 2% of primary bars and four-on-the-floor kick in 6%. The sample pooled all funk variants. These figures cannot estimate the prevalence of either trait within a dedicated shuffle or disco-funk subset. |
| Jazz · **walking bass with swing ride** and **two-feel** | The strict swing-ride proxy was 7% overall and 7% held out. The jazz-song collection supplied 71 of 78 families. Removing it leaves seven families with 27% swing ride. Bass was outside this drum comparison, so the audit cannot distinguish walking bass from two-feel. |
| Jazz · **straight-eight Latin jazz** and **brush ballad** | Some straight ride offbeats were measurable. The sample did not isolate Latin-tagged playing or verify brush articulations. Evidence is insufficient for a revision. |

The primary view contains 499 funk bars, 7,840 jazz bars and 340 control bars after event deduplication. The 19 held-out funk families and 20 held-out jazz families contributed 125 and 2,167 bars respectively. Named fills yielded only nine funk and three jazz families on GM channel 10, too few for new fill rules.

### Vendor-channel sensitivity

Of the 1,092 files with no track labeled GM channel 10, 893 single-track files belonged to selected BFD or Toontrack folders. An exploratory second pass treated their GM-compatible pitches as drums and applied the same coverage filter. Funk grew to 156 families with 92% beat-one kick, 77% backbeat and 39% odd-sixteenth hi-hat. Jazz grew to 128 families with 9% swing ride and 26% pedal hi-hat on beats two and four. That pedal figure was 11% in the primary view. These are sensitivity estimates. The experiment did not verify the vendor note maps, controller-based articulations or mixed-channel tracks.

## Decision for the generator

Keep the current funk and jazz variants. The most useful signal for evaluation is whether generated funk tracks sustain their beat-one kick and backbeat while allowing the hi-hats and dynamics to vary with the chosen groove. A follow-up jazz study should stratify swing, Latin, brushes and meter before measuring rhythm, then check bass against drums in the same arrangements. Validating vendor maps and reviewing the path labels against the actual playing are prerequisites to promoting any new numeric rules from this sample.

The pilot used deterministic path selection, a file-size cap and per-shard output. It did not implement the planned SQLite checkpoint database, per-file watchdog, manual ground-truth review or one- and two-bar clustering. The sample supports genre-level measurements and comparisons with existing rules. It does not establish label precision or identify a publishable new pattern.

## Reproduce locally

Run from the `music_app` repository with Python 3.9+, Bun and the sibling `music_codecs` checkout and its dependencies. The output folder holds a private manifest and per-file diagnostics. The report uses aggregates.

```sh
MIDI_ROOT="$HOME/Library/Mobile Documents/com~apple~CloudDocs/40万MIDI素材(有分类目录）"
PILOT_WORK="$(mktemp -d "${TMPDIR:-/tmp}/moosiac-pattern-pilot.XXXXXX")"
python3 scripts/midi-pattern-pilot/inventory.py "$MIDI_ROOT" > "$PILOT_WORK/manifest.json"
bun scripts/midi-pattern-pilot/extract.ts "$PILOT_WORK/manifest.json" 0 2 > "$PILOT_WORK/shard0.jsonl" &
PILOT_FIRST_PID=$!
bun scripts/midi-pattern-pilot/extract.ts "$PILOT_WORK/manifest.json" 1 2 > "$PILOT_WORK/shard1.jsonl"
wait "$PILOT_FIRST_PID"
python3 scripts/midi-pattern-pilot/summarize.py "$PILOT_WORK" > "$PILOT_WORK/summary.json"
```
