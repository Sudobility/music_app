// Role and meter summaries used by the corpus compiler. No event order is exported.
type Note = { midi: number; ticks: number; durationTicks: number };
type Track = { channel: number; instrument: { number: number }; notes: Note[] };

const KICK = [35, 36];
const SNARE = [38, 40];
const CYMBAL = [42, 44, 46, 51, 53, 59];

export function accompanimentProfile(tracks: Track[], kit: Note[], ppq: number) {
  const kicks = new Set(
    kit
      .filter((note) => KICK.includes(note.midi))
      .map((note) => Math.round((note.ticks * 16) / ppq)),
  );
  const roles: [string, Track[]][] = [
    [
      'bass',
      tracks.filter(
        (track) =>
          track.channel !== 9 && track.instrument.number >= 32 && track.instrument.number <= 39,
      ),
    ],
    [
      'guitar',
      tracks.filter(
        (track) =>
          track.channel !== 9 && track.instrument.number >= 24 && track.instrument.number <= 31,
      ),
    ],
  ];
  return Object.fromEntries(
    roles.flatMap(([role, inputs]) => {
      let attacks = 0;
      let chordAttacks = 0;
      let offbeats = 0;
      let aligned = 0;
      for (const track of inputs) {
        const byTick = new Map<number, number>();
        for (const note of track.notes) {
          const tick = Math.round((note.ticks * 16) / ppq);
          byTick.set(tick, (byTick.get(tick) ?? 0) + 1);
        }
        const chords = [...byTick.values()].filter((count) => count >= 2).length;
        // Apply the rhythm-guitar test to each instrument track, so two
        // monophonic tracks attacking together never create a false chord.
        if (role === 'guitar' && chords < 8) continue;
        attacks += byTick.size;
        chordAttacks += chords;
        for (const tick of byTick.keys()) {
          if (tick % 16 !== 0) offbeats++;
          if (kicks.has(tick) || kicks.has(tick - 1) || kicks.has(tick + 1)) aligned++;
        }
      }
      return attacks >= 24
        ? [[role, { attacks, chordAttacks, offbeats, aligned, kit: kicks.size >= 8 }]]
        : [];
    }),
  );
}

export function specialtyKitProfile(
  kit: Note[],
  ppq: number,
  meter: string,
  vintageBrushes: boolean,
) {
  if (!kit.length) return null;
  const beatLength = meter === '4/4' ? 4 : 3;
  const barTicks = beatLength * 480;
  const bars = new Map<number, Map<number, Set<number>>>();
  const brushBars = new Set<number>();
  for (const note of kit) {
    const grid = Math.round((note.ticks * 16) / ppq) * 30;
    const index = Math.floor(grid / barTicks);
    if (vintageBrushes && note.midi === 67 && note.durationTicks >= ppq / 2) brushBars.add(index);
    const row = bars.get(index) ?? new Map<number, Set<number>>();
    const offsets = row.get(note.midi) ?? new Set<number>();
    offsets.add(grid % barTicks);
    row.set(note.midi, offsets);
    bars.set(index, row);
  }

  const has = (bar: Map<number, Set<number>>, pitches: number[], at: number) =>
    pitches.some((pitch) => [...(bar.get(pitch) ?? [])].some((tick) => Math.abs(tick - at) <= 30));
  const counts = { waltz: 0, compound: 0, brushes: 0, son32: 0, son23: 0, rumba32: 0, rumba23: 0 };
  for (const [index, bar] of bars) {
    if (
      meter === '3/4' &&
      has(bar, [...KICK, ...CYMBAL], 0) &&
      has(bar, CYMBAL, 480) &&
      has(bar, CYMBAL, 960)
    )
      counts.waltz++;
    if (
      meter === '6/8' &&
      has(bar, KICK, 0) &&
      has(bar, [...KICK, ...SNARE], 720) &&
      [240, 480, 960, 1200].filter((tick) => has(bar, CYMBAL, tick)).length >= 2
    )
      counts.compound++;
    if (brushBars.has(index)) counts.brushes++;
    if (meter !== '4/4') continue;
    if (bar.get(75)?.size === 5) {
      const cell = (ticks: number[]) => ticks.every((tick) => has(bar, [75], tick));
      if (cell([0, 360, 720, 1200, 1440])) counts.son32++;
      if (cell([240, 480, 960, 1320, 1680])) counts.son23++;
      if (cell([0, 360, 840, 1200, 1440])) counts.rumba32++;
      if (cell([240, 480, 960, 1320, 1800])) counts.rumba23++;
    }
    const next = bars.get(index + 1);
    if (index % 2 || !next) continue;
    const three = (side: Map<number, Set<number>>, last: number) =>
      side.get(75)?.size === 3 && [0, 720, last].every((tick) => has(side, [75], tick));
    const two = (side: Map<number, Set<number>>) =>
      side.get(75)?.size === 2 && [480, 960].every((tick) => has(side, [75], tick));
    if (two(next) && three(bar, 1440)) counts.son32++;
    if (two(bar) && three(next, 1440)) counts.son23++;
    if (two(next) && three(bar, 1680)) counts.rumba32++;
    if (two(bar) && three(next, 1680)) counts.rumba23++;
  }
  return { bars: bars.size, counts };
}
