// Aggregate full-file phrasing statistics without writing ordered note material.
type Note = { midi: number; ticks: number; durationTicks: number; velocity: number };
type Track = { channel: number; instrument: { number: number }; notes: Note[] };

type Role = 'drums' | 'bass' | 'chords' | 'lead';
type Subdivision = 'beat' | 'offbeatEighth' | 'sixteenth' | 'triplet' | 'other';

export function measureTrackRoles(tracks: Track[], ppq: number) {
  const summary: Partial<
    Record<
      Role,
      {
        tracks: number;
        notes: number;
        simultaneousAttacks: number;
        onsets: number;
        subdivisions: Record<Subdivision, number>;
        durations: number[];
        intervals: number[];
      }
    >
  > = {};
  for (const track of tracks) {
    const program = track.instrument.number;
    const drum = track.channel === 9;
    const role: Role = drum
      ? 'drums'
      : program >= 32 && program <= 39
        ? 'bass'
        : track.notes.some(
              (note, index) => index > 0 && track.notes[index - 1].ticks === note.ticks,
            )
          ? 'chords'
          : 'lead';
    const totals = (summary[role] ??= {
      tracks: 0,
      notes: 0,
      simultaneousAttacks: 0,
      onsets: 0,
      subdivisions: { beat: 0, offbeatEighth: 0, sixteenth: 0, triplet: 0, other: 0 },
      durations: [0, 0, 0, 0],
      intervals: [0, 0, 0, 0, 0],
    });
    totals.tracks++;
    totals.notes += track.notes.length;
    let previous: Note | undefined;
    let simultaneous = false;
    for (const note of track.notes) {
      const length = note.durationTicks / ppq;
      totals.durations[length < 0.35 ? 0 : length < 0.7 ? 1 : length < 1.4 ? 2 : 3]++;
      if (previous?.ticks === note.ticks) {
        if (!simultaneous) totals.simultaneousAttacks++;
        simultaneous = true;
        continue;
      }
      simultaneous = false;
      const tick = ((note.ticks * 480) / ppq) % 480;
      const close = (target: number) => Math.abs(tick - target) <= 25;
      const subdivision =
        close(0) || close(480)
          ? 'beat'
          : close(240)
            ? 'offbeatEighth'
            : close(120) || close(360)
              ? 'sixteenth'
              : close(160) || close(320)
                ? 'triplet'
                : 'other';
      totals.subdivisions[subdivision]++;
      totals.onsets++;
      if (!drum && previous) {
        const size = Math.abs(note.midi - previous.midi);
        totals.intervals[size === 0 ? 0 : size <= 2 ? 1 : size <= 5 ? 2 : size <= 12 ? 3 : 4]++;
      }
      previous = note;
    }
  }
  return summary;
}
