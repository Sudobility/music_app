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

The initial pass added **60 family options across 10 genres** to the 42 existing corpus options. It selects a family for a compatible 4/4 kit request, saves the choice with the piece, and suggests different supporting drum hits at phrase turns. A prompt such as “blues with a relaxed shuffle feel” selects among the measured blues shuffle families. A saved groove or a specifically named pattern takes priority.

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

### Where detector work could add coverage

The audit assigns each of the 471 sets with insufficient evidence to the furthest stage reached by any filename alias.

| Limiting stage                                                                                | Family sets |
| --------------------------------------------------------------------------------------------- | ----------: |
| Fewer than two distinct variants with compatible 4/4 meter evidence                           |          12 |
| Fewer than two distinct variants with drum notes on MIDI channel 10                           |         387 |
| Fewer than two distinct variants with recognized drum bars                                    |          33 |
| Fewer than two distinct variants with a compatible category in at least a third of their bars |          18 |
| Shared category or unique take evidence falls below the family threshold                      |          21 |

### Alternate-channel kits and transitions

The supplemental pass verified the file hashes of 17,205 local clips. It remeasured the Drumkit From Hell bank using the documented kick, snare, and cymbal assignments. The full bank path distinguishes grooves with repeated numbers across folders, and equivalent event sets in mirrored packs count once. Of 897 distinct mapped banks, 166 qualified and 26 yielded distinct groove guidance. These 26 heavy-metal options bring the filename catalog to **86 families** and the overall catalog to **128 measured grooves**. [Drumkit From Hell keyboard layout](https://www.scribd.com/doc/210322995/Drum-Kit-From-Hell)

A later pass read 18 more Toontrack libraries with [their documented layout](patterns-complete-analysis.md#toontrack-libraries-with-the-documented-layout) and rebuilt the catalog from the local archive. Ten more family sets qualified. With the widened categories, the filename catalog now holds **99 families** across 10 genres, 29 of them from the mapped banks.

Fill guidance now counts every labeled fill clip once toward its genre, which is about 4,000 distinct fills. A genre with at least 20 gets the shapes that each hold 15% of its fills, in place of the family estimate. Swing gained fill guidance. The runtime now has 35 options for 13 genres. A fill clip that opens with a bar of groove is counted at its full length, so the two-bar shapes are overstated.

Of the 60 indexed transition sets, 55 fill families supplied usable evidence. In addition, 70 individually labeled intros and 29 endings supplied usable evidence. The runtime groups them into 29 options for 12 genres. The prompts limit fills to planned section changes and use intro and ending guidance only where the form calls for those roles. Each option describes only a broad length and attack density. The local clips do not provide enough evidence for a break profile.

Rebuild the runtime catalog using the full filename index, baseline inventory, and detailed profile database.

```sh
# Add --root "$LOCAL_ROOT" when reading from a verified local copy of the collection.
python3 scripts/midi-corpus/family_supplement.py "$FILENAME_INDEX" "$CORPUS_DB" > "$SUPPLEMENT"
python3 scripts/midi-corpus/filename_variations.py "$FILENAME_INDEX" "$PROFILE_DB" \
  --supplement "$SUPPLEMENT" --vendor "$VENDOR_SUPPLEMENT" \
  > ../music_api/src/services/generation/filename-grooves.json
```

Keep the supplemental checkpoint local. It includes fingerprints and bank labels used to validate and group clips.

The queryable SQLite index is at `$HOME/Library/Caches/moosiac-patterns/filename-labels.sqlite`. It contains private file paths and labels. The report contains aggregates and can be shared separately.

```sh
python3 scripts/midi-corpus/filename_index.py "$CORPUS_DB" "$PROFILE_DB" "$FILENAME_INDEX"
```
