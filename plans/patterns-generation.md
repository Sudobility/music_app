# Using the MIDI corpus in generation

The [whole-corpus analysis](patterns-complete-analysis.md) supersedes the initial catalog counts below. It documents coverage of every decoded file, the expanded categories, and the patterns available to generation.

The [filename-derived families](patterns-filename-index.md#using-the-index-for-generation) add 60 options across 10 genres. Compatible requests use these families when available.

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

The API uses the reviewed catalog at `music_api/src/services/generation/corpus-grooves.json`. The generation-quality checks flag sustained deviations from the selected pattern in active drum bars, leaving room for planned rests and endings. Automated checks cover selection, explicit locks, retries, and region rewrite prompts. Live listening and model adherence remain unmeasured.
