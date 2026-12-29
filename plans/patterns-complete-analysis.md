# Whole-corpus groove and phrasing analysis

The [drum-loop folder analysis](patterns-drum-folder.md) covers the named 1,350-loop pack and its duplicate template folder separately.
The [whole-corpus filename and groove index](patterns-filename-index.md) applies that label and variation-series analysis to every loose MIDI path and archive member.

The second pass profiled **158,005 byte-distinct MIDI files and archive members**. Content hashes matched **158,005 of 158,005** distinct MIDI files decoded in the first pass. Repeated copies share one result. 0 first-pass hashes are missing from this pass.

The generator catalog uses **55 patterns across 14 genres** from this pass, after the [category widening](#category-widening) added 16. It also retains 3 earlier pattern names for saved project locks. The figures count groups with enough evidence to use, rather than each unique MIDI bar or rendition.

## Evidence and coverage

- 158,002 streams had quarter-note-based role statistics. 3 used SMPTE timecode or independent sequences, so their event counts are recorded separately from musical-grid statistics.
- The kit-pattern extractor found candidate patterns in 32,709 files. The runtime catalog uses compatible 4/4 charts with a General MIDI kit and a corroborating genre label.
- 91,348 files had no reliable genre from their folder or filename. Their musical statistics still count in the corpus summary. They do not vote for a specific genre.
- Groove evidence uses at least ten distinct normalized event streams and 32 bars. The usual gate is two source groups. Explicitly labeled Drum and Bass, Speed Garage, Breakbeat House, Soul, and Fusion packs can supply pack-specific patterns. Identical event streams and byte-identical files receive a single vote.

## Track roles across the collection

Roles are inferred from General MIDI programs and simultaneous onsets. A chord-role tag describes how the MIDI track plays, while a lead-role tag means the track did not meet the chord-role rule. These tags do not identify which instrument carries the tune in every arrangement.

| Role   |  Tracks | Note attacks | Attacks on quarter-note beats | Offbeat eighths | Triplet subdivisions | Notes up to 0.7 quarter notes |
| ------ | ------: | -----------: | ----------------------------: | --------------: | -------------------: | ----------------------------: |
| Drums  |  95,528 |   58,035,757 |                         38.9% |           28.8% |                 5.3% |                             — |
| Bass   |  61,663 |   25,474,016 |                         46.7% |           30.7% |                 3.8% |                         75.7% |
| Chords | 314,750 |   98,263,934 |                         40.9% |           27.2% |                 6.0% |                         71.4% |
| Lead   | 280,267 |   48,205,186 |                         38.5% |           26.9% |                 6.6% |                         76.6% |

### Pitched-part phrasing by folder label

| Labeled style | Profiled files | Bass attacks on quarter-note beats | Short chord notes | Repeated or stepwise lead intervals |
| ------------- | -------------: | ---------------------------------: | ----------------: | ----------------------------------: |
| funk          |          8,864 |                              38.4% |             81.1% |                               56.3% |
| rock          |         19,634 |                              46.1% |             71.7% |                               55.1% |
| jazz          |          2,283 |                              48.9% |             76.6% |                               56.0% |
| blues         |          1,892 |                              55.8% |             82.4% |                               41.6% |
| pop           |          2,454 |                              48.3% |             67.6% |                               60.2% |
| country       |          1,086 |                              67.3% |             70.3% |                               42.9% |
| hipHop        |          1,168 |                              40.8% |             99.3% |                               39.4% |
| house         |            189 |                              40.8% |             77.8% |                               54.0% |
| classical     |          4,796 |                              49.2% |             75.6% |                               67.8% |

## Patterns available to generation

| Genre       | Patterns                                                                                                                                                                                               | Supporting bars | Patterns with measured bass alignment |
| ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------: | ------------------------------------: |
| blues       | Blues backbeat pocket, Blues offbeat-kick backbeat, Blues four-beat pulse, Blues half-time pocket, Blues shuffle backbeat, Blues sixteenth-hat backbeat, Blues ride-led swing, Blues two-beat backbeat |          27,185 |                                     8 |
| country     | Country backbeat pocket, Country four-beat pulse, Country shuffle backbeat, Country ride-led swing, Country two-beat backbeat                                                                          |           5,490 |                                     0 |
| disco       | Four-beat disco pocket, Disco open-hat four-beat pulse                                                                                                                                                 |           3,780 |                                     1 |
| funk        | Funk pocket, Funk offbeat-kick backbeat, Funk half-time pocket, Sixteenth-hat funk pocket, Funk two-beat backbeat                                                                                      |           2,617 |                                     1 |
| heavyMetal  | Metal backbeat pocket, Metal offbeat-kick backbeat, Metal four-beat pulse, Metal open-hat four-beat pulse, Metal two-beat backbeat                                                                     |           3,826 |                                     4 |
| hipHop      | Hip-hop backbeat, Hip-hop offbeat-kick backbeat, Sixteenth-hat hip-hop backbeat                                                                                                                        |           1,957 |                                     0 |
| house       | Four-beat house pocket, House open-hat four-beat pulse                                                                                                                                                 |             509 |                                     0 |
| jazz        | Jazz four-beat pulse, Jazz shuffle backbeat, Ride-led swing pocket                                                                                                                                     |           4,033 |                                     2 |
| jazzFusion  | Fusion sixteenth-hat backbeat                                                                                                                                                                          |              34 |                                     0 |
| pop         | Pop backbeat pocket, Pop offbeat-kick backbeat, Pop four-beat pulse, Pop half-time pocket, Pop open-hat four-beat pulse, Pop shuffle backbeat, Pop sixteenth-hat backbeat, Pop two-beat backbeat       |          48,331 |                                     8 |
| rock        | Straight rock pocket, Rock offbeat-kick backbeat, Rock four-beat pulse, Rock half-time pocket, Rock open-hat four-beat pulse, Rock shuffle backbeat, Driving rock pocket, Rock two-beat backbeat       |         156,087 |                                     6 |
| soul        | Soul backbeat pocket                                                                                                                                                                                   |              42 |                                     0 |
| speedGarage | Four-beat garage pocket, Speed garage open-hat four-beat pulse                                                                                                                                         |             129 |                                     0 |
| techno      | Techno four-beat pulse, Techno open-hat four-beat pulse                                                                                                                                                |           6,552 |                                     0 |

A piece selects one pattern and holds its core attacks. Optional hits and phrase accents vary within that pattern. A saved pattern name carries through region rewrites. For styles or meters without enough evidence, the generator keeps the authored groove options.

## Category widening

The first catalog allowed each genre only the groove categories expected of it. The 2026-12-29 pass allowed further categories where the existing evidence gate already passed, without changing the gate or the detector. Existing patterns and their names are unchanged.

| Genre      | Added patterns                                     | Basis                                       |
| ---------- | -------------------------------------------------- | ------------------------------------------- |
| pop        | Four-beat pulse, open-hat four-beat pulse, shuffle | 54–255 streams across five or more groups   |
| rock       | Four-beat pulse, open-hat four-beat pulse          | 196–855 streams across three or more groups |
| heavyMetal | Four-beat pulse, open-hat four-beat pulse          | 12–42 streams across two or more groups     |
| blues      | Four-beat pulse, half-time pocket, ride-led swing  | 31–115 streams across three or more groups  |
| country    | Four-beat pulse, ride-led swing                    | 12–52 streams across three or more groups   |
| jazz       | Four-beat pulse, shuffle backbeat                  | 17–78 streams across three or more groups   |
| soul       | Backbeat pocket                                    | 24 streams, one explicitly labeled pack     |
| jazzFusion | Sixteenth-hat backbeat                             | 19 streams, one explicitly labeled pack     |

With the 3 retained names and the 86 [filename families](patterns-filename-index.md#using-the-index-for-generation), the generator now has 144 measured grooves.

Categories that passed the gate were left out where they contradict the genre's own definition or rest on mixed labels. These are jazz backbeat variants, disco without a four-beat kick, house and techno backbeats, samba kit categories, and classical. Eight-Bar Blues stays authored because its streams are key and tempo variants of about five templates. Reggae, punk, gospel, swing, and bebop have too few compatible 4/4 General MIDI streams. Adding a groove to a genre also lowers how often its other grooves are rolled.

The live adherence probe has not been run against any of the 16 new patterns.

## Reproduce

Run the second pass against the first pass's SQLite checkpoint. Keep both databases outside Git.

```sh
python3 scripts/midi-corpus/prepare_profiles.py "$CORPUS_DB" "$PROFILE_DB"
export MOOSIAC_MIDI_PATTERNS=1 MOOSIAC_MIDI_FULL_PROFILES=1
python3 scripts/midi-corpus/run.py "$PROFILE_DB" --workers 8
python3 scripts/midi-corpus/archives.py "$PROFILE_DB"
python3 scripts/midi-corpus/retry_archives.py "$PROFILE_DB" --unar
python3 scripts/midi-corpus/verify_profiles.py "$CORPUS_DB" "$PROFILE_DB"
python3 scripts/midi-corpus/expand_catalog.py "$PROFILE_DB" "$PREVIOUS_CATALOG" --summary "$PROFILE_SUMMARY"
```
