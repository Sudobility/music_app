# Full MIDI corpus analysis

The run accounted for **385,761 loose MIDI paths** and **546 archives**. It decoded **385,409 files and archive members**. Exact-byte and event normalization across the successes left **149,547 distinct event streams**. No readable loose MIDI paths remain pending.

## Coverage

| Input                          | Inventoried or identified | Attempted | Decoded |
| ------------------------------ | ------------------------: | --------: | ------: |
| Loose MIDI                     |                   385,761 |   385,571 | 380,934 |
| MIDI members found in archives |                     4,483 |     4,483 |   4,475 |

- **190 loose MIDI paths were empty.** The inventory also recorded 0 unavailable nonempty loose paths.
- **4,645 attempted files or members did not decode.** 21 archive paths remained unresolved. Of those, 18 had a `.zip` suffix but no ZIP header.
- The fallback archive readers recovered 1,086 decodable MIDI members.
- **158,005 byte hashes** and **149,547 normalized event streams** were observed among decoded items. The mirrored-root shortcut reused 82,827 validated results after checking the complete bytes.
- Header probing identified 14,144 SMAF ringtones and 958 proprietary project and vendor resource files. These were classified separately from MIDI. The run extracted no MIDI notes from those formats.

### Decode exceptions

| Failure                                               | Loose paths | Archive members |
| ----------------------------------------------------- | ----------: | --------------: |
| invalid header                                        |       1,863 |               0 |
| no notes                                              |         607 |               0 |
| truncated format 2 track                              |         186 |               0 |
| A variable-length quantity ran past four bytes.       |          80 |               1 |
| A data byte appeared before any status byte at 9207.  |          28 |               0 |
| A data byte appeared before any status byte at 9410.  |          22 |               0 |
| A data byte appeared before any status byte at 24127. |          21 |               0 |
| invalid SMPTE time division                           |          20 |               0 |
| The file ended mid-value at byte 16384.               |          20 |               0 |
| unsupported format or timing                          |          19 |               0 |
| A data byte appeared before any status byte at 2478.  |          19 |               0 |
| A data byte appeared before any status byte at 17778. |          18 |               0 |

## Measurements for the generator

Each rate is the mean of the bar share measured per distinct event stream. The table uses compatible 4/4 bars from files tagged by path, with drums on GM channel 10. Named fills are excluded. Vendor-specific cymbal and controller mappings are outside this calculation. A normalized stream can still be an arrangement or transposition of another piece. Treat these figures as descriptive sample evidence, especially for styles represented by one library.

| Style           | Streams | 4/4 bars | Kick on 1 | Snare on 2 and 4 | Four kicks | Sixteenth hi-hat | Swing ride |
| --------------- | ------: | -------: | --------: | ---------------: | ---------: | ---------------: | ---------: |
| Funk            |     421 |    6,116 |       91% |            74.9% |       8.5% |            55.6% |       0.4% |
| Jazz            |     371 |   19,042 |     60.3% |            33.1% |      13.6% |            17.7% |      12.6% |
| Blues           |     289 |   34,603 |     86.3% |            70.6% |        13% |             7.4% |      21.1% |
| Rock            |   2,842 |  257,005 |     82.7% |            64.5% |      12.5% |            14.8% |       1.4% |
| Heavy Metal     |     131 |   10,269 |       73% |            37.1% |      12.3% |            16.7% |         0% |
| House           |      74 |    2,252 |     94.7% |            63.2% |      41.6% |              55% |       3.1% |
| Bebop           |      12 |       95 |     37.3% |            10.4% |       2.1% |               0% |         0% |
| Jazz Funk       |      19 |       19 |      5.3% |               0% |         0% |               0% |         0% |
| Eight-Bar Blues |      22 |    4,739 |     96.8% |            81.2% |      17.3% |             1.9% |      45.7% |
| Drum and Bass   |      13 |      332 |       85% |            57.5% |       5.5% |            39.8% |         0% |
| Speed Garage    |      38 |      124 |       91% |            56.6% |      79.6% |            30.7% |         0% |
| Breakbeat House |      52 |      160 |      100% |            58.5% |      43.6% |            32.7% |         0% |
| Jazz Fusion     |      83 |      247 |     82.2% |            40.2% |      17.7% |              47% |       0.4% |
| Cha-cha-cha     |       8 |      329 |       58% |            39.1% |        12% |            11.9% |         0% |
| New Age         |       7 |      360 |     35.7% |            39.4% |       0.9% |            40.9% |         0% |
| Gospel          |       2 |      190 |     94.2% |            70.4% |      25.2% |               0% |         0% |
| Country         |     181 |   11,690 |       93% |            61.1% |      22.3% |            10.9% |       8.7% |
| Classical       |      94 |    4,984 |     44.3% |            39.3% |      10.5% |             7.8% |       0.5% |
| Hip-Hop         |     103 |    3,174 |     91.3% |            70.2% |       1.7% |            39.6% |         0% |
| Pop             |   1,632 |  127,521 |     82.6% |            56.4% |      10.4% |            17.1% |       1.2% |
| Reggae          |      32 |      880 |     61.7% |            25.6% |      34.2% |            43.7% |         0% |

The full scan confirms the pilot's funk result. Beat-one kicks averaged 91% of bars and backbeats averaged 74.9%. The sixteenth hi-hat measure was 55.6% in funk and 17.7% in jazz. Keep these as groove-level guidance. The path-tagged jazz material still combines several styles.

Alternate timing was decoded separately (8 independent sequences). These entries do not contribute to bar-based measurements.

## Additional picker entries from the full scan

| New entry    | Distinct event streams under corresponding folder labels |
| ------------ | -------------------------------------------------------: |
| Cha-cha-cha  |                                                       12 |
| Cuban Rumba  |                                                       21 |
| Gospel       |                                                       13 |
| Jazz Fusion  |                                                      290 |
| Latin Bolero |                                                       84 |
| New Age      |                                                       31 |

The six entries use authored presets and groove options. Folder labels support adding the options. They do not establish universal musical rules or independent training examples. The Latin Bolero and Cuban Rumba entries specify the interpretation used for generation.

## Reproduce or resume

The SQLite checkpoint contains private source paths and per-file measurements. Keep it outside Git. Inputs are read from the local collection. The output report contains aggregate evidence.

```sh
CORPUS_ROOT="$HOME/Library/Mobile Documents/com~apple~CloudDocs/40万MIDI素材(有分类目录）"
CORPUS_DB="$HOME/Library/Caches/moosiac-patterns/corpus.sqlite"
python3 scripts/midi-corpus/inventory.py "$CORPUS_ROOT" "$CORPUS_DB"
python3 scripts/midi-corpus/probe.py "$CORPUS_DB"
python3 scripts/midi-corpus/run.py "$CORPUS_DB" --workers 8
python3 scripts/midi-corpus/archives.py "$CORPUS_DB"
python3 scripts/midi-corpus/retry_archives.py "$CORPUS_DB"
python3 scripts/midi-corpus/retry_archives.py "$CORPUS_DB" --unar
python3 scripts/midi-corpus/retry_archives.py "$CORPUS_DB" --repair-zip
python3 scripts/midi-corpus/report.py "$CORPUS_DB" > $HOME/Library/Caches/moosiac-patterns/summary.json
python3 scripts/midi-corpus/render.py $HOME/Library/Caches/moosiac-patterns/summary.json
```
