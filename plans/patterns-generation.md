# Using the MIDI corpus in generation

The [whole-corpus analysis](patterns-complete-analysis.md) supersedes the initial catalog counts below. It documents coverage of every decoded file, the expanded categories, and the patterns available to generation.

The [filename-derived families](patterns-filename-index.md#using-the-index-for-generation) add 99 options across 10 genres, including 29 from the mapped Drumkit From Hell banks. Measured transition guidance also covers fills, intros, and endings. Compatible requests use these families when available.

The generator can choose a measured groove for a 4/4 piece with a drum kit. It chooses once, keeps the groove through retries and sections, and stores its name with the piece so region rewrites can reuse it. An explicit groove choice takes priority. The existing authored grooves cover other styles and meters.

Each pattern has core drum attacks and a small set of optional placements. The model keeps the core attacks in ordinary groove bars and can vary the supporting hits, velocity, orchestration, and fills. Section prompts suggest different accents while the pattern stays in place. Seven patterns also give the bass guidance based on how often bass and kick attacks coincided in the same MIDI arrangements. The model still writes the melody, harmony, and arrangement.

| Genre           | Patterns in the initial catalog                           |
| --------------- | --------------------------------------------------------- |
| Funk            | Funk pocket, Sixteenth-hat funk pocket                    |
| Rock            | Straight rock pocket, Driving rock pocket                 |
| Jazz            | Ride-led swing pocket                                     |
| Blues           | Blues backbeat pocket                                     |
| House           | Four-beat house pocket                                    |
| Disco           | Four-beat disco pocket                                    |
| Hip-Hop         | Hip-hop backbeat, Sixteenth-hat hip-hop backbeat          |
| Drum and Bass   | Drum and bass broken pocket, Rolling drum and bass pocket |
| Speed Garage    | Four-beat garage pocket                                   |
| Breakbeat House | Broken-kick club pocket                                   |

The catalog was calculated from 1,685 files selected from the [full MIDI analysis](patterns-full-corpus.md). It groups bars by broad kick, backbeat, hi-hat, or ride features, then averages optional placements per file and source group. It stores counts and common positions without exporting source phrases. Speed Garage, Breakbeat House, and Drum and Bass have pack-specific evidence. Other patterns require at least two source groups. Coverage is currently limited to compatible 4/4 kit patterns and measured bass-to-kick alignment.

To rebuild the catalog from the existing checkpoint:

```sh
python3 scripts/midi-corpus/groove_profiles.py "$CORPUS_DB" --catalog
```

The API uses the reviewed catalog at `music_api/src/services/generation/corpus-grooves.json`. The generation-quality checks flag sustained deviations from the selected pattern in active drum bars, leaving room for planned rests and endings. Automated checks cover selection, explicit locks, retries, and region rewrite prompts. Live listening remains unmeasured. Model adherence has one small [live result](#live-result-2026-12-29).

## Meter, accompaniment, and groove controls

The extended pass verified 3,402 distinct local MIDI clips and arrangements. It added measured 3/4 pulses for jazz waltz and waltz, and 6/8 pulses for rock and pop. The 6/8 styles keep their existing 4/4 defaults. The pass also confirmed son and rumba clave directions in dedicated rhythm references and confirmed the sustained brush articulation in the Vintage Rock kit. The brush guidance recognizes the user's request and adapts to what the selected kit can render. [Vintage Rock brush articulation](https://www.toontrack.com/forums/reply/brushes-swirl-technique/) · [General MIDI percussion map](https://musescore.org/sites/musescore.org/files/2024-10/General%20MIDI%20Standard%20Percussion%20Set%20Key%20Map.pdf)

Bass and rhythm-guitar summaries cover 11 genres. The compiler uses distinct timing streams, counts rhythm-guitar chord attacks per instrument track, and summarizes the median proportions of between-beat and kick-aligned attacks. Per-groove bass guidance takes precedence over the genre-wide kick alignment. Only the aggregate evidence reaches the generator.

The web editor's generation panel can preview a compatible family's pulse, lock a selected family for the next generation, and submit a drum-track-only variation of the saved family. Preview playback uses an original synthesized two-bar sketch. The variation uses the existing track replacement job, with the same saved groove, tempo map, measure grid, and surrounding arrangement.

The web and React Native editors expose the same `GenerationChoices` component. Both use `music_lib` for the groove catalog, the two-bar preview schedule, selection and locking, allowed meters, and the drum-only replacement request. The browser and native UI packages provide their own audio playback. The app shells submit jobs through the existing shared client flow.

Rebuild the measured catalog and the shared audition metadata from the existing inventory.

```sh
python3 scripts/midi-corpus/extended_catalog.py "$CORPUS_DB" \
  > ../music_api/src/services/generation/extended-catalog.json
python3 scripts/midi-corpus/export_groove_previews.py ../music_api/src/services/generation \
  > ../music_lib/src/services/generation/groove-previews.json
```

The live adherence probe uses the normal job generation service with one locked funk family, three independent requests and designated fill boundaries. It reports ordinary bars that keep the core, distinct ordinary rhythms and the drum activity at each boundary. Run it from `music_api`. The optional second argument names the generation variant and defaults to `deepseek`.

```sh
bun scripts/live-groove-probe.ts --live
```

The first live attempt sent no variant, so it reached the default endpoints, whose OpenAI provider key returned HTTP 401. The probe now requests the `deepseek` variant (the `-ds` endpoints). The default endpoints still fail for a request without a variant.

### Live result, 2026-12-29

Three eight-bar generations on the DeepSeek endpoints, locked to the family "Funk sixteenth-hat backbeat variations", with fills requested in bars 4 and 8. Every result returned the requested lock. The three runs cost about 1.2 cents in total.

| Run | Ordinary bars keeping the core | Distinct ordinary rhythms | Bar 4            | Bar 8  | Warnings |
| --- | -----------------------------: | ------------------------: | ---------------- | ------ | -------: |
| 1   |                         6 of 6 |                         3 | 20 hits, no toms | 4 hits |       12 |
| 2   |                         6 of 6 |                         2 | 21 hits, 5 toms  | 3 hits |        4 |
| 3   |                         6 of 6 |                         5 | 15 hits, 3 toms  | 3 hits |        3 |

- **Adherence.** All 18 ordinary bars kept the family's core attacks.
- **Variation.** Ordinary bars used two to five distinct rhythms per run.
- **Fills.** Bar 4 had tom hits in two of three runs. In run 1 it only thinned from 24 hits to 20. Bar 8 dropped to three or four hits in every run, closer to an ending stop than a fill.

This is one family, one model and three runs. It shows the lock and core attacks surviving a live generation. It does not measure adherence across families or styles. The warnings were counted but not reviewed, and no listening test was done.

### Live results for the newer grooves, 2026-12-29

The probe now takes `--style`, `--groove`, `--variant`, and `--runs`. Two eight-bar generations per groove ran on the DeepSeek endpoints, for 4.5 cents in total. Every result returned its lock.

| Groove                          | Ordinary bars keeping the core | Distinct ordinary rhythms |
| ------------------------------- | ------------------------------ | ------------------------- |
| Measured reggae cell            | 6 of 6, 6 of 6                 | 4, 4                      |
| Punk backbeat pocket            | 6 of 6, 5 of 6                 | 6, 6                      |
| Pop four-beat pulse             | 4 of 6, 6 of 6                 | 4, 6                      |
| Blues ride-led swing            | 6 of 6, 5 of 6                 | 3, 6                      |
| Measured salsa cell             | No core to check               | 5, 5                      |
| Measured samba cell in two-four | 6 of 6, 6 of 6                 | 3, 4                      |

Sixty of 64 checked bars kept their core. The samba pieces came back in 2/4. The salsa parts used cowbell but no conga, bongo, or güiro, because the request named a standard kit. The percussion layers have not been checked bar by bar, the warnings were not reviewed, and no listening test was done.

### Percussion layers, later the same day

The probe now reports, for each layer, how many ordinary bars play the instrument and how many keep every measured attack. `--percussion` adds a second percussion track and `--save` writes each score as MIDI.

The first salsa runs used no conga, bongo, shaker, or güiro. The kit rule lists only kit drums by pitch name and the encoding wants the name, so the layer lines now give each drum's pitch name. A cell without a core also asks for two hand percussion instruments in every bar.

| Salsa cell, one kit track, 3 runs | Bars playing it | Bars keeping every attack |
| --------------------------------- | --------------: | ------------------------: |
| Cowbell                           |        17 of 18 |                         9 |
| Bongo                             |        16 of 18 |                         5 |
| Conga                             |        16 of 18 |                         3 |
| Shaker                            |        14 of 18 |                         5 |
| Güiro                             |        13 of 18 |                         0 |

The instruments now appear in every run. One kit track rarely holds the full figure of each, so the instruction buys presence more than accuracy.

A second percussion track helped samba. In two runs with it, conga kept its attacks in 12 of 12 bars and agogô in 11 of 12. In five runs with one kit track, conga kept them in 5 of 19 bars that played it. The style presets still request one kit track, because a second track changes the quoted credits.

Pop four-beat pulse kept its core in 30 of 30 bars over five more runs, so the earlier miss was noise.

Nineteen audio files are rendered for listening: fourteen previews and five generations. Nobody has listened to them yet. The probes cost 28 cents in total.
