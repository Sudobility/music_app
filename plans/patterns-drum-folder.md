# Drum-loop folder analysis

The folder `【鼓类】 1350个风格多样的鼓loop` is a useful source of explicitly named drum material. It contains a mix of standalone kits, ensemble templates, and files without a track on General MIDI channel 10. The local iCloud Drive path uses `com~apple~CloudDocs`.

The same method was extended to the [whole-corpus filename and groove index](patterns-filename-index.md).

## Coverage and duplicates

| Input               | MIDI entries |        Decoded |
| ------------------- | -----------: | -------------: |
| Loose files         |        1,364 |          1,363 |
| Bundled ZIP         |        1,365 |          1,364 |
| Byte-distinct union |        1,332 | 1,332 profiled |

The ZIP contributes one additional byte-distinct file. In the neighboring `1364个midi节奏模板` folder, 1,361 loose entries with the same name are byte-identical. Treat the two folders and the ZIP as one source when counting support for a groove.

Of the 1,332 distinct files, **873 have a kit alone**, **252 have a kit and pitched parts**, and **207 lack a GM kit channel**. There are 799 files that declare 4/4 and 465 with no initial meter declaration. Among the stable 4/4 files, 223 run up to two bars, 99 run over two through four bars, and 476 run longer. The longer items are useful for studying how a groove develops across several bars.

## What the folder adds

### Intended patterns from the filenames

The numbered series are strong evidence that the pack was organized as a pattern library. The filename index found **63 named series with at least two distinct event streams**, covering **421 files**. It also found **192 files with an explicit groove or purpose cue**, such as swing, shuffle, waltz, or fill. A genre-only series such as `FUNK` identifies a style and a set of variations. A name such as `POPSHUF4` also identifies the intended feel. Numeric prefixes are kept as part of the series name because their meaning is unverified.

| Numbered series | Distinct patterns | Intended style or feel |
| --------------- | ----------------: | ---------------------- |
| `FUNK`          |                45 | Funk                   |
| `DISCO`         |                25 | Disco                  |
| `REGGAE`        |                22 | Reggae                 |
| `ROCK`          |                20 | Rock                   |
| `SAMBA`         |                13 | Samba                  |
| `MAMBO`         |                11 | Mambo                  |
| `6SWING`        |                10 | Swing                  |
| `SHUFFL`        |                10 | Shuffle                |
| `BOSSAN`        |                 7 | Bossa nova             |
| `JAZZWAL`       |                 3 | Jazz waltz             |

These are naming families within one source. They are useful for comparing variations and for finding named examples even when a file has no declared meter. The measured events then describe what each example plays. For example, a numbered mambo family remains grouped under Mambo even where the current drum detector describes a kick as a steady four-beat pulse.

### Measured kit features

Filename tokens provided a genre or style hint for 443 distinct files. The 4/4 groove classifier produced measurements for 376 files. The table averages category shares per file over bars the classifier recognized. The filename supplies the intended label, and the rhythm classifier supplies measurable features.

| Filename label     | Distinct files | Files with measured categories | Most common measured categories                                         |
| ------------------ | -------------: | -----------------------------: | ----------------------------------------------------------------------- |
| Funk               |             62 |                             43 | Sixteenth-hat backbeat 39%, ordinary backbeat 20%                       |
| Rock               |             73 |                             23 | Ordinary backbeat 36%, two-beat backbeat 15%, offbeat-kick backbeat 15% |
| Jazz / swing       |             56 |                             17 | Ride-led swing 32%, shuffle 26%                                         |
| Disco              |             41 |                             14 | Open-hat four-beat 37%, other four-beat grooves 32%                     |
| Blues              |             39 |                             26 | Shuffle 24%, four-beat pulse 23%, ordinary backbeat 17%                 |
| Latin / Afro-Cuban |             47 |                              6 | The current classifier covers a small share of the tagged files         |
| Bossa nova         |             16 |                              1 | The current classifier covers a small share of the tagged files         |

The strongest evidence is for **multiple variants within funk, rock, jazz, and disco**, even within a single collection. That supports choosing a broad pattern and varying its supporting hits. The current classifier is built around kit kicks, snare backbeats, and cymbals. Its leading category for samba- and reggae-tagged material was a four-beat kick. That result describes the bars the kit classifier can classify. The defining percussion or accompaniment can be outside its current feature set, so these results are unsuitable as genre rules.

The folder also contains a Li’l Chips Systems readme that describes its material as for noncommercial use and asks recipients to preserve copyright notices. This report contains aggregate measurements. It includes no source MIDI files or individual note sequences.

## Reproduce

```sh
python3 scripts/midi-corpus/drum_folder.py "$CORPUS_DB" "$PROFILE_DB"
```
