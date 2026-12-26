# Whole-corpus groove and phrasing analysis

The [drum-loop folder analysis](patterns-drum-folder.md) covers the named 1,350-loop pack and its duplicate template folder separately.
The [whole-corpus filename and groove index](patterns-filename-index.md) applies that label and variation-series analysis to every loose MIDI path and archive member.

The second pass profiled **158,005 byte-distinct MIDI files and archive members**. Content hashes matched **158,005 of 158,005** distinct MIDI files decoded in the first pass. Repeated copies share one result. 0 first-pass hashes are missing from this pass.

The generator catalog uses **39 patterns across 12 genres** from this pass. It also retains 3 earlier pattern names for saved project locks. The figures count groups with enough evidence to use, rather than each unique MIDI bar or rendition.

## Evidence and coverage

- 158,002 streams had quarter-note-based role statistics. 3 used SMPTE timecode or independent sequences, so their event counts are recorded separately from musical-grid statistics.
- The kit-pattern extractor found candidate patterns in 32,709 files. The runtime catalog uses compatible 4/4 charts with a General MIDI kit and a corroborating genre label.
- 91,348 files had no reliable genre from their folder or filename. Their musical statistics still count in the corpus summary. They do not vote for a specific genre.
- Groove evidence uses at least ten distinct normalized event streams and 32 bars. The usual gate is two source groups. Explicitly labeled Drum and Bass, Speed Garage, and Breakbeat House packs can supply pack-specific patterns. Identical event streams and byte-identical files receive a single vote.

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

| Genre       | Patterns                                                                                                                                    | Supporting bars | Patterns with measured bass alignment |
| ----------- | ------------------------------------------------------------------------------------------------------------------------------------------- | --------------: | ------------------------------------: |
| blues       | Blues backbeat pocket, Blues offbeat-kick backbeat, Blues shuffle backbeat, Blues sixteenth-hat backbeat, Blues two-beat backbeat           |          14,753 |                                     5 |
| country     | Country backbeat pocket, Country shuffle backbeat, Country two-beat backbeat                                                                |           4,008 |                                     0 |
| disco       | Four-beat disco pocket, Disco open-hat four-beat pulse                                                                                      |           3,780 |                                     1 |
| funk        | Funk pocket, Funk offbeat-kick backbeat, Funk half-time pocket, Sixteenth-hat funk pocket, Funk two-beat backbeat                           |           2,617 |                                     1 |
| heavyMetal  | Metal backbeat pocket, Metal offbeat-kick backbeat, Metal two-beat backbeat                                                                 |           2,434 |                                     2 |
| hipHop      | Hip-hop backbeat, Hip-hop offbeat-kick backbeat, Sixteenth-hat hip-hop backbeat                                                             |           1,957 |                                     0 |
| house       | Four-beat house pocket, House open-hat four-beat pulse                                                                                      |             509 |                                     0 |
| jazz        | Ride-led swing pocket                                                                                                                       |           1,852 |                                     1 |
| pop         | Pop backbeat pocket, Pop offbeat-kick backbeat, Pop half-time pocket, Pop sixteenth-hat backbeat, Pop two-beat backbeat                     |          37,844 |                                     5 |
| rock        | Straight rock pocket, Rock offbeat-kick backbeat, Rock half-time pocket, Rock shuffle backbeat, Driving rock pocket, Rock two-beat backbeat |         122,840 |                                     4 |
| speedGarage | Four-beat garage pocket, Speed garage open-hat four-beat pulse                                                                              |             129 |                                     0 |
| techno      | Techno four-beat pulse, Techno open-hat four-beat pulse                                                                                     |           6,552 |                                     0 |

A piece selects one pattern and holds its core attacks. Optional hits and phrase accents vary within that pattern. A saved pattern name carries through region rewrites. For styles or meters without enough evidence, the generator keeps the authored groove options.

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
