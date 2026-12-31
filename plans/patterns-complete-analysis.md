# Whole-corpus groove and phrasing analysis

The [drum-loop folder analysis](patterns-drum-folder.md) covers the named 1,350-loop pack and its duplicate template folder separately.
The [whole-corpus filename and groove index](patterns-filename-index.md) applies that label and variation-series analysis to every loose MIDI path and archive member.

The second pass profiled **158,005 byte-distinct MIDI files and archive members**. Content hashes matched **158,005 of 158,005** distinct MIDI files decoded in the first pass. Repeated copies share one result. 0 first-pass hashes are missing from this pass.

The generator catalog uses **71 category patterns across 17 genres** from this pass. The [category widening](#category-widening) added 16, the [other-channel packs](#general-midi-packs-on-other-channels) added 8, the [Toontrack layout](#toontrack-libraries-with-the-documented-layout) added 4, and the [dance pack](#dance-music) added 2. It also retains 1 earlier pattern name for saved project locks. Seven [percussion cells](#percussion-cells) and the 99 [filename families](patterns-filename-index.md#using-the-index-for-generation) bring the generator to 178 measured grooves. The figures count groups with enough evidence to use, rather than each unique MIDI bar or rendition.

## Evidence and coverage

- 158,002 streams had quarter-note-based role statistics. 3 used SMPTE timecode or independent sequences, so their event counts are recorded separately from musical-grid statistics.
- The kit-pattern extractor found candidate patterns in 44,536 files. That includes 4,106 single-track clips from General MIDI-layout packs and 8,385 from libraries measured with Toontrack's documented layout. The runtime catalog uses compatible 4/4 charts with a General MIDI kit and a corroborating genre label.
- 91,348 files had no reliable genre from their folder or filename. Their musical statistics still count in the corpus summary. They do not vote for a specific genre.
- Groove evidence uses at least ten distinct normalized event streams and 32 bars. The usual gate is two source groups. Explicitly labeled Drum and Bass, Speed Garage, Breakbeat House, Soul, Fusion, Punk, and Dance packs can supply pack-specific patterns. Identical event streams and byte-identical files receive a single vote.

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
| blues       | Blues backbeat pocket, Blues offbeat-kick backbeat, Blues four-beat pulse, Blues half-time pocket, Blues shuffle backbeat, Blues sixteenth-hat backbeat, Blues ride-led swing, Blues two-beat backbeat |          32,894 |                                     8 |
| country     | Country backbeat pocket, Country four-beat pulse, Country shuffle backbeat, Country ride-led swing, Country two-beat backbeat                                                                          |           6,709 |                                     3 |
| disco       | Four-beat disco pocket, Disco open-hat four-beat pulse                                                                                                                                                 |           3,780 |                                     2 |
| drumAndBass | Drum and bass broken pocket, Drum and bass offbeat-kick backbeat, Drum and bass half-time pocket, Rolling drum and bass pocket                                                                         |           1,099 |                                     0 |
| edm         | Dance four-beat pulse, Dance open-hat four-beat pulse                                                                                                                                                  |             333 |                                     0 |
| funk        | Funk pocket, Funk offbeat-kick backbeat, Funk four-beat pulse, Funk half-time pocket, Funk open-hat four-beat pulse, Sixteenth-hat funk pocket, Funk two-beat backbeat                                 |           5,877 |                                     1 |
| heavyMetal  | Metal backbeat pocket, Metal offbeat-kick backbeat, Metal four-beat pulse, Metal half-time pocket, Metal open-hat four-beat pulse, Metal sixteenth-hat backbeat, Metal two-beat backbeat               |          11,361 |                                     5 |
| hipHop      | Hip-hop backbeat, Hip-hop offbeat-kick backbeat, Sixteenth-hat hip-hop backbeat                                                                                                                        |           2,395 |                                     0 |
| house       | Four-beat house pocket, House open-hat four-beat pulse                                                                                                                                                 |             509 |                                     0 |
| jazz        | Jazz four-beat pulse, Jazz shuffle backbeat, Ride-led swing pocket                                                                                                                                     |           4,165 |                                     2 |
| jazzFusion  | Fusion backbeat pocket, Fusion sixteenth-hat backbeat, Fusion two-beat backbeat                                                                                                                        |             284 |                                     0 |
| pop         | Pop backbeat pocket, Pop offbeat-kick backbeat, Pop four-beat pulse, Pop half-time pocket, Pop open-hat four-beat pulse, Pop shuffle backbeat, Pop sixteenth-hat backbeat, Pop two-beat backbeat       |          48,453 |                                     8 |
| punk        | Punk backbeat pocket                                                                                                                                                                                   |              82 |                                     0 |
| rock        | Straight rock pocket, Rock offbeat-kick backbeat, Rock four-beat pulse, Rock half-time pocket, Rock open-hat four-beat pulse, Rock shuffle backbeat, Driving rock pocket, Rock two-beat backbeat       |         162,273 |                                     8 |
| soul        | Soul backbeat pocket, Soul offbeat-kick backbeat, Soul sixteenth-hat backbeat, Soul two-beat backbeat                                                                                                  |           1,360 |                                     0 |
| speedGarage | Four-beat garage pocket, Speed garage open-hat four-beat pulse                                                                                                                                         |             129 |                                     0 |
| techno      | Techno four-beat pulse, Techno open-hat four-beat pulse                                                                                                                                                |           6,552 |                                     2 |

Bass alignment needs kit and bass together in ten arrangements from two collections. One collection can stand alone when it supplies 20 arrangements and 200 bars, which added alignment for nine patterns in country, disco, rock, techno, and metal. Hip-hop, soul, fusion, punk, and drum and bass have no paired arrangements.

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

The counts in this section are from before the other-channel packs were included.

Categories that passed the gate were left out where they contradict the genre's own definition or rest on mixed labels. These are jazz backbeat variants, disco without a four-beat kick, house and techno backbeats, samba kit categories, and classical. Eight-Bar Blues stays authored because its streams are key and tempo variants of about five templates. Reggae, punk, gospel, swing, and bebop have too few compatible 4/4 General MIDI streams. Adding a groove to a genre also lowers how often its other grooves are rolled.

## General MIDI packs on other channels

Many drum-library clips are a single track on MIDI channel 1, so the channel-10 rule left them out. A pack now counts as kit evidence when at least 90% of the hits in its single-track clips fall on General MIDI kit notes 35–59. The rule is computed from the stored pitch counts and admits 19 packs, including the generic Blues, Country, Funk, Jazz, Pop, Rock, and Metal groove folders. It excludes the EZX libraries, whose hi-hat and articulation notes sit outside that range. Bass alignment is unavailable for these clips because they hold no bass track.

The change adds 4,106 files to the evidence for existing patterns and adjusts their optional placements. No core attacks or names changed. It also adds 8 patterns.

| Genre       | Added patterns                                                   | Basis                                     |
| ----------- | ---------------------------------------------------------------- | ----------------------------------------- |
| drumAndBass | Offbeat-kick backbeat, half-time pocket                          | 26–93 streams across two or three groups  |
| heavyMetal  | Half-time pocket, sixteenth-hat backbeat                         | 26–118 streams across two or three groups |
| soul        | Offbeat-kick backbeat, sixteenth-hat backbeat, two-beat backbeat | 16–39 streams across three or four groups |
| punk        | Backbeat pocket                                                  | 65 streams, one explicitly labeled folder |

The two earlier Drum and Bass patterns and the Soul backbeat now rest on three or four source groups. Drum-pack folders named jungle, soul, R&B, Motown, trance, or trap also count toward those genres.

## Toontrack libraries with the documented layout

Many Toontrack libraries keep the General MIDI kit notes and put hi-hat articulations elsewhere, so the General MIDI reading missed most of their hi-hats. The extractor now aliases the hi-hat and snare-edge notes of Toontrack's extended General MIDI layout: closed and tight hats (22, 62–65), open hats (17, 24–26, 60), pedal (21), and snare edge (33). The note names come from the published Superior Drummer layout, with C1 as note 36. A Toontrack moderator describes the "Toontrack extended GM layout" as shared by its MIDI catalog. [Cubase: How To Create Drum Maps](https://www.soundonsound.com/node/4908986) · [Toontrack forum](https://toontrack.com/forums/topic/how-to-assign-the-drum-kits-pieces-to-the-midi-keyboard/page/2)

The article describes one kit, so the layout was checked against each library's own notes. Two measures were used: the share of attacks on notes the layout does not name, and the share of kick-and-snare clips with no hi-hat or ride.

| Library            | Attacks on unnamed notes | Clips with no timekeeper, General MIDI reading | With the layout |
| ------------------ | -----------------------: | ---------------------------------------------: | --------------: |
| EZdrummer Pop/Rock |                       0% |                                            51% |              0% |
| New York Avatar    |                       8% |                                            47% |              4% |
| The Blues          |                       0% |                                            61% |              2% |
| Funkmasters        |                       3% |                                            54% |              8% |
| Pop!               |                       4% |                                            84% |             16% |
| Metal Machine      |                       0% |                                            73% |             17% |

The layout is applied to the 18 libraries where under 10% of attacks fall on unnamed notes, which now include the two Monster MIDI packs. Jazz, Twisted Kit, and Metalheads put 19% to 34% of their attacks elsewhere and are excluded, as is Latin Percussion. Drumkit From Hell keeps its own map. The Progressive, Factory, Rock, and Metal packs use a different, unidentified layout and stay unmeasured.

The pass measured 17,284 distinct clips and 10,320 yielded groove bars. The added evidence reaches the existing patterns without changing a name or core attack. It adds Funk four-beat pulse, Funk open-hat four-beat pulse, Fusion backbeat pocket, and Fusion two-beat backbeat. Fusion now rests on three source groups.

The filename families read the same measurements. That qualified ten more family sets (471 to 461 with insufficient evidence) and added four families. Most of the unmeasured sets belong to Drumkit From Hell banks or to the packs with the unidentified layout.

## Dance music

Folders named dance, eurodance, or EDM label their contents when no other genre label applies. One explicitly labeled dance pack supplies Dance four-beat pulse (29 streams, 196 bars) and Dance open-hat four-beat pulse (15 streams, 137 bars). Its backbeat variants are left out, as for house and techno.

## Percussion cells

The backbeat classifier cannot describe styles defined by cross-stick, hand percussion, or a march pulse. `scripts/midi-corpus/style_cells.py` measures a recurring percussion cell for them in 4/4, 2/4, and 6/8. It records the share of bars in which each General MIDI percussion role attacks each sixteenth or swung eighth. Each source group gets equal weight and the usual evidence gate applies.

A cell has two parts. The **core** holds attacks present in at least 60% of bars across all labeled kits. A **layer** holds the attacks of one instrument, measured only among the kits where that instrument is a steady part, and needs its own ten streams in two groups. A cell needs two core attacks or two layers.

| Cell              | Streams |   Bars | Groups | Core                                                         | Layers                                            |
| ----------------- | ------: | -----: | -----: | ------------------------------------------------------------ | ------------------------------------------------- |
| Samba             |     315 | 27,070 |      6 | Kick on beats 1 and 3                                        | Hat, tom, tambourine, bongo, conga, agogo, shaker |
| Samba in two-four |     117 | 16,454 |      2 | Kick on 1, the sixteenth before 2, 2, and the last sixteenth | Pedal hat, ride                                   |
| Salsa             |      90 |  3,695 |      6 | None                                                         | Kick, hat, cowbell, bongo, conga, shaker, güiro   |
| Bossa nova        |      54 |    603 |      5 | Kick on beats 1 and 3, hat on 2 and 4                        | Hat, ride                                         |
| Reggae            |      39 |  1,399 |      4 | Kick on beat 3, hat on all four beats                        | Snare on beat 3                                   |
| March             |      27 |    918 |      6 | Snare on beats 2 and 4                                       | Kick on all four beats, snare, tom                |
| Cha-cha-cha       |      21 |  1,226 |      2 | Kick on beat 1                                               | Hat on 2 and 4, cowbell on beats 2, 3, and 4      |

The reggae cell is a one drop. The salsa güiro layer is the long-short-short figure on beats 1, 2, the "and" of 2, 3, 4, and the "and" of 4. No attack is shared by every salsa ensemble, so the salsa cell has layers only and nothing is enforced bar by bar.

Whole-pattern clustering was tried first for the clave styles. It split them into small groups that each came from one source, and none passed the gate.

The generator names each layer's drums by pitch name and number. For a cell without a core it asks for at least two hand percussion instruments in every ordinary bar.

The generator offers each cell as "Measured samba cell" and so on. A cell is one consensus pattern, so it is rolled alongside the genre's authored grooves. A measured family replaces them when a kit is present. The same holds for a genre whose category patterns total fewer than 100 supporting bars, which today is punk.

| Style                      | Outcome                                                                                                                                             |
| -------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| Rumba                      | Left out. Its labeled kits are ballroom and blues rumbas on a drum kit, and the generator's rumba is Cuban hand percussion.                         |
| March in 2/4, salsa in 2/4 | One source group each.                                                                                                                              |
| March in 6/8               | No labeled stream.                                                                                                                                  |
| Bolero                     | One source group. A single large group is now admitted with 20 streams and 200 bars, and bolero meets that, but its kits share no recurring attack. |
| Bebop, gospel, trance      | One source group each, below the single-group size.                                                                                                 |
| Swing, Bollywood           | Fewer than three streams in any source group.                                                                                                       |
| Tango                      | Left out. The generator writes tango without a kit.                                                                                                 |

The corpus files were cloud-only on 2026-12-29 and iCloud did not deliver them. The passes ran from the local archive of the collection instead. `scripts/midi-corpus/local_copy.py` extracts the candidates and checks each against its recorded SHA-256.

Lo-fi, trap, electro swing, and bluegrass have fewer than five labeled kit files. Classical, baroque, ragtime, ambient, new age, and cinematic styles have no kit groove to measure. Eight-Bar Blues stays authored.

## Reproduce

Run the second pass against the first pass's SQLite checkpoint. Keep both databases outside Git.

```sh
python3 scripts/midi-corpus/prepare_profiles.py "$CORPUS_DB" "$PROFILE_DB"
export MOOSIAC_MIDI_PATTERNS=1 MOOSIAC_MIDI_FULL_PROFILES=1
python3 scripts/midi-corpus/run.py "$PROFILE_DB" --workers 8
python3 scripts/midi-corpus/archives.py "$PROFILE_DB"
python3 scripts/midi-corpus/retry_archives.py "$PROFILE_DB" --unar
python3 scripts/midi-corpus/verify_profiles.py "$CORPUS_DB" "$PROFILE_DB"
# Only when the collection is cloud-only: extract and verify the candidates from a local archive.
python3 scripts/midi-corpus/local_copy.py "$PROFILE_DB" "$ARCHIVE" "$LOCAL_ROOT" --vendor
python3 scripts/midi-corpus/local_copy.py "$PROFILE_DB" "$ARCHIVE" "$LOCAL_ROOT"
python3 scripts/midi-corpus/local_copy.py "$PROFILE_DB" "$ARCHIVE" "$LOCAL_ROOT" --family "$FILENAME_INDEX" "$CORPUS_DB"
python3 scripts/midi-corpus/vendor_supplement.py "$PROFILE_DB" --root "$LOCAL_ROOT" > "$VENDOR_SUPPLEMENT"
python3 scripts/midi-corpus/expand_catalog.py "$PROFILE_DB" "$PREVIOUS_CATALOG" \
  --supplement "$VENDOR_SUPPLEMENT" --summary "$PROFILE_SUMMARY"
python3 scripts/midi-corpus/style_cells.py "$PROFILE_DB" --root "$LOCAL_ROOT" \
  > ../music_api/src/services/generation/style-cells.json
python3 scripts/midi-corpus/export_groove_previews.py ../music_api/src/services/generation \
  > ../music_lib/src/services/generation/groove-previews.json
```
