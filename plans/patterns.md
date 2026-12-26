# Learning genre patterns from the MIDI collection

The completed 2,000-file pilot is documented in [MIDI genre-pattern pilot results](patterns-pilot.md).
The subsequent collection-wide run is documented in [Full MIDI corpus analysis](patterns-full-corpus.md).
The generator integration is documented in [Using the MIDI corpus in generation](patterns-generation.md).
The [whole-corpus groove and phrasing analysis](patterns-complete-analysis.md) covers all decoded content and documents the expanded catalog.

## Decision

Start with a local, offline study of **funk and jazz drum grooves**. Use blues to test whether the analysis can recognize the same material in different keys and tempos. The first useful result is a comparison of the grooves already in `music_api` with the patterns that recur across independent sources. A result that confirms an existing groove or shows insufficient evidence is useful too.

The generator should receive a few reviewed, measurable instructions per groove. Keep MIDI files, individual performances, lyrics, filenames and per-file features out of the app, model prompts and source control. This project needs no model training, new ShapeShyft endpoint or runtime corpus lookup.

## What is on disk

The local iCloud Drive folder resolves to the following path. Pass it as a quoted argument or environment variable. The two tildes and final full-width parenthesis are part of the name.

```sh
export MIDI_ROOT="$HOME/Library/Mobile Documents/com~apple~CloudDocs/40万MIDI素材(有分类目录）"
```

The survey counted **41 top-level directories**, inspected selected directory listings, read **48 MIDI headers** from 12 locations and compared eight pairs of files. It did not count all files, unpack archives or analyze the notes. The advertised 400,000 and counts in folder names are estimates. The sample was deliberately chosen to expose different formats and naming conventions. Its proportions cannot estimate the collection's composition.

| Observed folders or labels                                                        | What they can tell us                                                                                                                   | What to watch for                                                                                                                         |
| --------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| `5万Loop节奏/Midi`, `75204个鼓软音源的节奏MIDI工程文件`                           | Pack, style, meter, feel, tempo and variation. Examples include `12@EZX_JAZZ/310@SWING_6#8`, `510@FUNK`, `510@HIP HOP` and `210@METAL`. | Packs overlap. A product label is weak evidence of style. Some directories contain only a marker file.                                    |
| `【鼓类】 BFD Drums Midi/Grooves` and `Fills`                                     | Explicit separation of regular playing and transitions. Subfolders include popfunk, shuffle, bossa and bebop.                           | Vendor drum mappings may differ. Keep fills separate even if their filenames resemble grooves.                                            |
| `1364个midi节奏模板`, `【鼓类】 1350个风格多样的鼓loop`, Battery                  | Short named examples and templates. Some template headers declare up to 15 tracks.                                                      | All four same-name pairs checked between the first two folders were byte-identical. Inspect the channels before calling a file drum-only. |
| `121首blues音乐/8b` and `12b`                                                     | Filenames suggest families repeated across keys and tempos. Useful for testing deduplication and form detection.                        | Verify bar counts and family membership from events. A hundred variants may represent very few ideas.                                     |
| `117首爵士JAZZ音乐`, `255首-整曲MIDI文件`, domestic and international pop folders | Candidates for bass, accompaniment, ensemble timing and form.                                                                           | Confirm instrumentation and style. Language, artist, medium and instrument are separate tags.                                             |
| `118389首出自国外大师的midi音乐` and `150000个MIDI文件`                           | Broad backfill once the pilot works. Both contain `CountryMusic/Blues`, `Bluegrass` and `Country` under the same parent.                | All four matched pairs checked under `CountryMusic/Blues` were byte-identical. Do not count the roots as independent sources.             |
| Classical, guitar, game, film, anime and ringtone folders                         | Later studies of texture, instrumentation and phrase length.                                                                            | Solo piano, game arrangements and ringtone reductions can distort ensemble statistics.                                                    |

All 48 sampled headers began with `MThd`. Six were format 0 and 42 were format 1. Declared track counts ranged from 1 to 16. Resolutions were 120, 192, 240, 384, 480 and **9,600 ticks per quarter note (PPQ)**. Track count alone cannot identify the instruments. The collection also contains RMI, RAR, WRK, CWP, BFB, audio and text files. One EZdrummer folder exposed a RAR and a text file in the listing. Count these separately and leave them unopened in the pilot.

## Phase 1 — Build a bounded, resumable scanner

Put the proposed Bun/TypeScript tool in `music_api/tools/patterns/`, near the generator and its evaluation scripts. Use the public `decodeMidi` export from `@sudobility/music_codecs` to read raw timing before score import or quantization. Use SQLite in a local, non-iCloud work directory. Keep the source tree read-only.

| Pilot allocation      | Where to sample                                                               | Purpose                                        |
| --------------------- | ----------------------------------------------------------------------------- | ---------------------------------------------- |
| Up to 800 funk files  | `510@FUNK`, `11@EZX_FUNKMASTERS`, BFD funk subfolders and named templates     | Compare kit patterns across libraries          |
| Up to 800 jazz files  | `510@JAZZ`, `12@EZX_JAZZ`, BFD bebop and jazz subfolders, `117首爵士JAZZ音乐` | Compare isolated grooves with ensemble playing |
| Up to 200 blues files | `8b`, `12b` and matched examples under both `CountryMusic/Blues` trees        | Check key, tempo and exact duplicate handling  |
| Up to 200 controls    | Matched templates, non-target styles and ambiguous labels                     | Check false merges and false genre assignments |

Reserve most of each style allocation for ordinary grooves. Include fills, different meters and uncertain mappings to test separation. Leave quotas unfilled when sources run out.

1. **Inventory.** Walk allowlisted pilot subtrees first. Stream directory entries, skip symlinks and hidden files, and record relative path, size, modification time, extension, availability and read status. Preserve original Unicode paths and normalize a separate search key. Check iCloud availability before opening files. Record cloud-only or uncertain entries as deferred and avoid bulk downloads.
2. **Bound the run.** Start with two workers, a fixed sampling seed and at most 2,000 candidate file reads across the pilot. Select by pack, subfolder and role using a seeded sample of paths. Cap each variation family before filling the quota. Do not take the first 2,000 files in filesystem order. Log elapsed time, bytes, peak memory, errors and successful unique families per minute.
3. **Decode safely.** Recognize case-insensitive `.mid` and `.midi` and verify header bytes. Handle formats 0 and 1. Record corrupt, empty, oversized, unsupported format, invalid PPQ, SMPTE and timeout cases independently. Enforce per-file byte, event and time budgets in workers. Keep a failed file from aborting a batch.
4. **Resume.** Store one record per path and one decode result per content hash and extractor version. Commit in batches, checkpoint progress and invalidate changed inputs. Re-running an unchanged sample must produce identical counts without decoding it again. Export a coverage table by root, source family, style, role, meter and exclusion reason.

Proposed interface for the future tool, run from `music_api/`. These commands describe work to implement.

```sh
WORK="$HOME/Library/Caches/moosiac-patterns"
bun tools/patterns/cli.ts inventory --root "$MIDI_ROOT" --work "$WORK" --scope pilot
bun tools/patterns/cli.ts analyze --work "$WORK" --seed 42 --limit 2000 --workers 2 --resume
bun tools/patterns/cli.ts report --work "$WORK" --styles funk,jazz,blues
```

## Phase 2 — Establish independent evidence

**Label several dimensions separately.** Keep a versioned mapping from path tokens to the canonical style keys in `music_api/src/services/generation/genres.ts`. Record source pack, parent variation family, material type, role, meter, feel, tempo and confidence alongside the style. For example, `EZX_JAZZ / SWING_6#8 / FILL_VARIATIONS` suggests jazz, compound meter and a fill. It supplies no evidence for a regular 4/4 jazz groove. Check these hints against the MIDI. Keep conflicts and ambiguous labels in a review queue. Do not force generic folders into pop.

**Deduplicate before splitting or counting.**

- Collapse exact byte matches by SHA-256, retaining all path aliases. Collapse equivalent event streams after stripping metadata and normalizing PPQ and tempo. Preserve meter, rhythmic proportions and instrument roles.
- Group likely transpositions, tempo variants, alternate exports and related pack variations using filename stems plus normalized timing, interval and role summaries. Compare within indexed buckets so the work does not grow quadratically. Inspect borderline pairs. Two unrelated songs sharing a common backbeat must remain independent.
- Count each composition or loop family once per estimate. Average repeated bars within that family first. Balance contributions across source packs and report both family and pack counts. Variations within one family can describe variability without increasing support.
- Reserve about 20% of families for evaluation before fitting patterns. Keep every alias and variant together. Hold out a complete independent pack where feasible. If only one pack supports a result, label it pack-specific.

**Pilot checks.** Use the eight known duplicate pairs as spot checks. Verify blues groupings across keys and tempos. Review at least 20 proposed matches and 20 near misses, plus 30 random labels per target genre where available. Report merge mistakes, missed duplicates and label precision before scaling.

## Phase 3 — Measure patterns

Build the bar grid from time-signature changes. Retain exact beat fractions and raw timing deviations. Convert to the generator's 480 PPQ only when expressing a rule, using `round(sourceTicks × 480 / sourcePPQ)` from absolute positions. A bar spans `numerator × 4 × 480 / denominator` ticks. Separate pickups, incomplete endings and meter changes. Flag missing tempo or meter as inferred. Avoid turning a decoder default into evidence.

Use the decoder's channel split for format 0. Check mixed-channel format 1 files and program changes before assigning roles. Start with GM channel 10 (zero-based 9), programs, track names and kit-specific mapping tables. Verify against note distributions. Leave uncertain kit pieces unmapped and report their share. Treat a missing instrument separately from a present instrument playing rests.

| Material                      | Measurements to aggregate                                                                                                                               | Generator decision                                                                                            |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| Regular drums, first priority | Per-drum onset probability by beat subdivision, co-occurring hits, accent and ghost-note ratios, density, swing position, one- versus two-bar variation | Which accents define the groove, which hits are optional, how much variation fits                             |
| Fills and transitions         | Start within the bar, duration, density change, instrument families and position in the phrase                                                          | Where and how strongly a fill should interrupt the repeating cell                                             |
| Bass and accompaniment        | Bass attacks aligned with kicks, durations, register, chord-relative movement, offbeat chord attacks, voicing size and rests                            | How the rhythm section fits together. Estimate relationships only from parts sounding in the same arrangement |
| Harmony and form              | Chord-change rate, broad harmonic functions, section lengths, repetition, entries and exits                                                             | Which existing cycle and arrangement options need more coverage                                               |
| Lead phrasing                 | Phrase lengths, rest share, register span, interval-size distribution and dynamics                                                                      | Guidance for original phrasing without retaining ordered melodies or hooks                                    |

Start with regular 4/4 drums. Compare straight, triplet and swung subdivisions using deviations from each grid. Keep 6/8 and 12/8 separate. Cluster compatible one- and two-bar windows by drum-role onsets, accents and joint hit frequencies. Summarize each cluster with probabilities and ranges. Avoid averaging incompatible feels into one generic beat or exporting an example bar. Check that clusters survive leaving out each source pack.

## Phase 4 — Turn evidence into generator choices

Produce a local report per style with one row per candidate. Include style, role, meter, feel, tempo range, independent families, source packs, largest pack share, measured ranges, uncertainty, held-out support and nearest existing groove. Record the extractor version and label-map version. Distinguish a **confirmed rule**, a **proposed revision**, a **new variant** and **insufficient evidence**.

Start with these provisional promotion criteria. Calibrate them after the pilot and document any changes.

- At least 30 independent families across three source groups, with no group contributing over half the weight. Review provenance and permitted use before shipping any derived rule.
- At least 90% correct style and role assignments in the reviewed sample. A pattern should recur on held-out material and remain recognizable when the largest pack is removed.
- Compare with neighboring genres and existing grooves. A shared trait can guide several styles. Use a trait to distinguish a genre only when the comparison supports that claim.

For funk, compare against the existing sixteenth, downbeat, shuffle and disco-funk options. For jazz, separate walking, two-feel, Latin and brush playing. Ask whether kick placement, ride subdivisions or velocity contrast explain a missing variation. Report unknowns where the sample is too small. These are questions for the pilot, not findings from the headers.

### Integration in `music_api`

1. Follow `docs/styles.md`. Edit the hand-written `docs/styles/<style>.md` and the corresponding `Groove` in `src/services/generation/genres.ts` together. Keep the exact prompt wording synchronized. Preserve existing names because saved projects lock grooves by name. Add a new name for a distinct variant.
2. Use short numeric instructions in the existing `drums`, `bass` and `harmony` fields. Keep evidence and uncertainty in the report. Leave unsupported roles unchanged. Respect existing `without` exceptions and instrument constraints.
3. Reuse `choices.ts` to select or lock one groove for the piece. `prompts.ts` passes it into planning, track and section writing, and region regeneration. The single-pass generator has a separate prompt path. Test it explicitly before claiming the same coverage. Keep the current ShapeShyft note schema.
4. Check interaction with `drum-cells.ts`, which can repeat two-bar cells and compose fills separately. Evaluate ordinary bars and fills independently. Start new measurements in `style-traits.ts` as diagnostics. Defer any change to automatic retries in `quality.ts` until listening tests justify it.

## Phase 5 — Verify and decide whether to scale

| Gate           | Evidence needed                                                                                                                                                                                                                                                                                                                                                                                       |
| -------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Scanner        | Synthetic fixtures cover format 0/1, mixed PPQ including 9,600, pickups, triplets, meter changes, corrupt files and duplicate aliases. Interruption and resume give the same report as a clean run.                                                                                                                                                                                                   |
| Corpus         | Report the funnel from candidate paths to available files, unique content, independent families, usable bars and held-out families. Show ambiguous and excluded material. No family appears in both splits.                                                                                                                                                                                           |
| Rules          | Run genre documentation, choice, prompt, drum-cell and style-trait tests. Verify a locked groove survives regeneration and that other genres keep their existing behavior.                                                                                                                                                                                                                            |
| Musical result | Score saved generations offline with `scripts/verify-style.ts --file` first. For a later paid comparison, generate at least 10 matched before/after pairs per pilot style with the same model, lineup, length, tempo, meter, key and locked choices. Compare held-out feature ranges, playability, variation, retries, tokens and latency. Blind-listen for feel, coherence and excessive repetition. |
| Rollout        | Keep a change only if it improves the target traits across multiple requests, wins more blind comparisons than it loses and introduces no new playability failures. Treat a close result as inconclusive. Revert the individual groove if it regresses.                                                                                                                                               |

**First milestone:** deliver the pilot coverage report, duplicate review and a funk/jazz comparison against the current rules. Use measured throughput and available local bytes to estimate the full run. Expand only into sources that fill evidence gaps, starting with ensemble parts and underrepresented styles. Keep the large mixed folders for last. The full collection may never need to be decoded.
