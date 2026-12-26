# Filename and groove index for the full MIDI corpus

The index covers **390,244 MIDI entries** across loose files and archive members. It includes all **385,409 decoded entries**, representing **158,005 byte-distinct MIDI files**.

## What the names tell us

| Best available label                         | Distinct decoded files |
| -------------------------------------------- | ---------------------: |
| Explicit genre or groove cue in the filename |                  8,131 |
| Genre or groove cue in an ancestor folder    |                 48,319 |
| No usable cue                                |                101,555 |

The index identifies **721 named variation series** covering **3,522 byte-distinct files**. Those series contain **634 distinct sets of normalized variants** after identical series are collapsed.

Numbered takes are grouped within their pack or identifiable variation bank. A song title or movement number in a song collection is insufficient to define a groove family. A filename cue such as pop shuffle, jazz waltz, or mambo stays in the index even when the rhythm detector recognizes only a shared backbeat.

## Groove cues found in names

| Cue        | Distinct decoded files |
| ---------- | ---------------------: |
| Straight   |                  9,549 |
| Swing      |                  6,071 |
| Backbeat   |                  1,958 |
| Shuffle    |                    882 |
| Ballad     |                    869 |
| Breakbeat  |                    712 |
| Samba      |                    669 |
| Triplet    |                    435 |
| Half-time  |                    326 |
| Rumba      |                    152 |
| Disco      |                    152 |
| Bossa      |                    140 |
| Train beat |                    130 |
| Bolero     |                    115 |
| Mambo      |                    104 |
| Waltz      |                     75 |

These counts include cues inherited from a named bank. A file can have different names across copies, so the rows can overlap. The private index records whether each cue came from a filename or folder.

## Cross-check against measured drum patterns

| Intended cue      | Measured files | Recognized bars | Bars matching the detector's supported categories |
| ----------------- | -------------: | --------------: | ------------------------------------------------: |
| Shuffle           |             50 |             395 |                                             44.8% |
| Disco             |             48 |             327 |                                             63.9% |
| Breakbeat         |             43 |             121 |                                             40.5% |
| Swing             |             38 |             516 |                                             62.6% |
| Half-time         |              2 |              56 |                                             85.7% |
| Half-time shuffle |              1 |               6 |                                              0.0% |
| Backbeat          |              1 |               2 |                                            100.0% |

The cross-check uses detected bars from labeled drum packs and excludes named fills, intros, and endings. A low match rate can reflect a broad bank label, another feel within a file, a meter mismatch, or a detector that lacks the relevant percussion roles. It does not erase the original label.

## Using the index for generation

The API adds **60 family options across 10 genres** to the 42 existing corpus options. It selects a family for a compatible 4/4 kit request, saves the choice with the piece, and suggests different supporting drum hits at phrase turns. A prompt such as “blues with a relaxed shuffle feel” selects among the measured blues shuffle families. A saved groove or a specifically named pattern takes priority.

| Genre       | Family options |
| ----------- | -------------: |
| Blues       |              2 |
| Country     |              1 |
| Disco       |              2 |
| Funk        |             26 |
| Heavy metal |              3 |
| Hip-hop     |              4 |
| Jazz        |              1 |
| Pop         |              3 |
| Rock        |             16 |
| Swing       |              2 |

Compilation requires at least two distinct takes to support the same kit category. A supporting take must have that category in at least a third of its observed bars, and the category must have support from at least half of the measured takes. Optional attacks require evidence from two takes and at least 25% mean presence in matching bars. The exported catalog contains recurring placements and aggregate counts. The original takes and filenames stay in the local index.

Of the 634 indexed sets, 471 had insufficient measured evidence, 100 had labels, meters or purposes outside the current generator's supported intent filter, and 3 produced guidance equivalent to an included option. This keeps cues such as mambo, jazz waltz, and brushes available in the index for future detector coverage.

Rebuild the runtime catalog from the full filename index and detailed profile database.

```sh
python3 scripts/midi-corpus/filename_variations.py "$FILENAME_INDEX" "$PROFILE_DB" \
  > ../music_api/src/services/generation/filename-grooves.json
```

The queryable SQLite index is at `/private/tmp/moosiac-midi-corpus.VG4uEv/filename-labels.sqlite`. It contains private file paths and labels. The report contains aggregates and can be shared separately.

```sh
python3 scripts/midi-corpus/filename_index.py "$CORPUS_DB" "$PROFILE_DB" "$FILENAME_INDEX"
```
