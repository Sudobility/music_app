import { createHash } from 'node:crypto';
import { constants, lstatSync, openSync, closeSync, fstatSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

import { decodeMidi } from '../../../music_codecs/src/midi/decode';

type Input = { path: string; size: number; mtime: number; source: string };
type Note = ReturnType<typeof decodeMidi>['tracks'][number]['notes'][number];
type Drum = 'kick' | 'snare' | 'hat' | 'openHat' | 'pedal' | 'ride';

const drums: Partial<Record<number, Drum>> = {
  35: 'kick',
  36: 'kick',
  38: 'snare',
  40: 'snare',
  42: 'hat',
  44: 'pedal',
  46: 'openHat',
  51: 'ride',
  53: 'ride',
  59: 'ride',
};
const manifest = (await Bun.file(process.argv[2]).json()) as { root: string; sample: Input[] };
const shard = Number(process.argv[3] ?? 0);
const shards = Number(process.argv[4] ?? 1);
const digest = (value: string | Uint8Array) => createHash('sha256').update(value).digest('hex');

function extract(row: Input) {
  const path = join(manifest.root, row.path);
  const stat = lstatSync(path);
  if (
    !stat.isFile() ||
    !stat.blocks ||
    stat.size !== row.size ||
    stat.size > 2097152 ||
    Math.abs(stat.mtimeMs - row.mtime / 1e6) > 1
  ) {
    throw new Error('file changed or is unavailable');
  }
  const fd = openSync(path, constants.O_RDONLY | constants.O_NOFOLLOW);
  let bytes: Buffer;
  try {
    const opened = fstatSync(fd);
    if (!opened.isFile() || opened.ino !== stat.ino || opened.size !== stat.size) {
      throw new Error('file changed while opening');
    }
    bytes = readFileSync(fd);
  } finally {
    closeSync(fd);
  }
  if (bytes.length < 14 || bytes.toString('ascii', 0, 4) !== 'MThd')
    throw new Error(`invalid header (${bytes.subarray(0, 4).toString('hex')})`);
  const format = bytes.readUInt16BE(8);
  const ppq = bytes.readUInt16BE(12);
  if (format > 1 || ppq === 0 || ppq >= 32768) throw new Error('unsupported format or timing');
  const midi = decodeMidi(Uint8Array.from(bytes).buffer);
  const tracks = midi.tracks.filter((track) => track.notes.length > 0);
  if (!tracks.length) throw new Error('no notes');

  const kit = tracks.filter((track) => track.channel === 9).flatMap((track) => track.notes);
  const alternateKit =
    kit.length === 0 &&
    (row.source.startsWith('Toontrack/') || row.source === 'BFD') &&
    tracks.length === 1
      ? tracks[0].notes
      : [];
  const melodic = tracks.filter((track) => track.channel !== 9);
  const signatures = midi.header.timeSignatures;
  const meter = signatures.find((event) => event.ticks === 0)?.timeSignature.join('/');
  const pathMeter = row.path.match(/(?:STRAIGHT|SWING)(?:_\d+)?_([346]|12)#([48])/i);
  const inferredMeter = pathMeter ? `${pathMeter[1]}/${pathMeter[2]}` : undefined;
  const meterChanges = signatures.some((event) => event.timeSignature.join('/') !== meter);
  const tick = (value: number) => Math.round((value * 480) / ppq);
  const signature = (transpose: number, withVelocity: boolean) => {
    const events = tracks
      .flatMap((track) =>
        track.notes.map((note) =>
          [
            track.channel === 9 ? 128 : track.instrument.number,
            tick(note.ticks),
            note.midi - (track.channel === 9 ? 0 : transpose),
            tick(note.durationTicks),
            ...(withVelocity ? [note.velocity] : []),
          ].join(','),
        ),
      )
      .sort();
    return digest(JSON.stringify([meter ?? inferredMeter, meterChanges, events]));
  };
  // The lowest melodic pitch provides a deterministic transposition reference.
  const lowest = melodic.reduce(
    (result, track) => track.notes.reduce((min, note) => Math.min(min, note.midi), result),
    128,
  );
  const duration = Math.max(...tracks.map((track) => track.durationTicks));
  const meterConflict = !!(meter && inferredMeter && meter !== inferredMeter);
  const stableFour =
    (meter === '4/4' || (!meter && inferredMeter === '4/4')) && !meterChanges && !meterConflict;
  const bass = melodic
    .filter((track) => track.instrument.number >= 32 && track.instrument.number <= 39)
    .flatMap((track) => track.notes);
  const observations = stableFour
    ? measureKit(
        kit.length ? kit : alternateKit,
        ppq,
        duration,
        row.source.startsWith('Toontrack/') || row.source === 'BFD',
      )
    : null;
  return {
    hash: digest(bytes),
    equivalent: signature(0, true),
    transposed: signature(lowest, false),
    bytes: bytes.length,
    ppq,
    format,
    tracks: tracks.length,
    kitNotes: kit.length,
    melodicTracks: melodic.length,
    meter: meter ?? null,
    inferredMeter: inferredMeter ?? null,
    meterChanges,
    meterConflict,
    alternateKit: alternateKit.length,
    alternateChannel: alternateKit.length ? tracks[0].channel + 1 : null,
    alternateControlChanges: alternateKit.length
      ? Object.keys(tracks[0].controlChanges).map(Number)
      : [],
    alternatePitchCounts: countPitches(alternateKit),
    bassObservations: stableFour && kit.length ? measureBass(bass, ppq, duration) : null,
    bpm: midi.header.tempos.find((event) => event.ticks === 0)?.bpm ?? null,
    quarterNotes: duration / ppq,
    observations,
  };
}

function countPitches(notes: Note[]) {
  const counts: Record<number, number> = {};
  for (const note of notes) counts[note.midi] = (counts[note.midi] ?? 0) + 1;
  return counts;
}

function measureBass(notes: Note[], ppq: number, duration: number) {
  const bars = new Map<number, number>();
  const complete = Math.floor((duration / ppq + 0.08) / 4);
  for (const note of notes) {
    const beat = note.ticks / ppq;
    const nearest = Math.round(beat);
    const bar = Math.floor((beat + 0.04) / 4);
    if (bar >= complete) continue;
    const hit =
      Math.abs(beat - nearest) <= 0.06 && Math.floor(nearest / 4) === bar ? 1 << (nearest % 4) : 0;
    bars.set(bar, (bars.get(bar) ?? 0) | hit);
  }
  if (!bars.size) return null;
  const masks = [...bars.values()];
  return {
    activeBars: masks.length,
    fourBeats: masks.filter((mask) => mask === 15).length,
    oneAndThreeOnly: masks.filter((mask) => mask === 5).length,
  };
}

function measureKit(notes: Note[], ppq: number, duration: number, packClip: boolean) {
  const quarterNotes = duration / ppq;
  // Raw decoded tracks end at the final note release. A short pack clip may
  // end in silence. Include its first bar when it reaches at least beat three.
  const barCount =
    packClip && quarterNotes >= 2 && quarterNotes < 4 ? 1 : Math.floor((quarterNotes + 0.08) / 4);
  const bars: Note[][] = Array.from({ length: Math.min(1024, barCount) }, () => []);
  for (const note of notes) {
    // Snap only near a bar boundary for membership, keeping the original onset below.
    bars[Math.floor((note.ticks / ppq + 0.04) / 4)]?.push(note);
  }
  const active = bars.filter((notes) => notes.length >= 3);
  if (!active.length) return null;
  const sums: Record<string, number> = {};
  const add = (key: string, count = 1) => {
    sums[key] = (sums[key] ?? 0) + count;
  };
  for (const bar of active) {
    const has = new Set<string>();
    const kickBeats = new Set<number>();
    for (const note of bar) {
      const drum = drums[note.midi];
      if (!drum) continue;
      add('mappedHits');
      const offset = (note.ticks / ppq) % 4;
      const nearest = Math.round(offset * 4) % 16;
      const beat = Math.round(offset) % 4;
      const subdivision = offset % 1;
      const grid = Math.abs(offset * 4 - Math.round(offset * 4)) <= 0.24;
      const offbeat = Math.abs(subdivision - 0.5) <= 0.06;
      const swung = Math.abs(subdivision - 2 / 3) <= 0.06;
      const velocity = Math.round(note.velocity * 127);
      if (grid) has.add(`${drum}${nearest}`);
      if (drum === 'kick' && Math.abs(offset - Math.round(offset)) <= 0.06) kickBeats.add(beat);
      if (drum === 'snare' && (velocity <= 50 || velocity >= 85)) {
        has.add(velocity <= 50 ? 'quietSnare' : 'loudSnare');
      }
      if (drum === 'hat' && grid && nearest % 2 === 1) has.add('hatSixteenth');
      if (drum === 'ride' && swung && [1, 3].includes(Math.floor(offset))) has.add('rideSwing24');
      if (drum === 'ride' && offbeat) has.add('rideStraightOffbeat');
    }
    if (kickBeats.size === 4) has.add('fourKick');
    if (has.has('snare4') && has.has('snare12')) has.add('backbeat24');
    if (has.has('snare8') && !has.has('snare4') && !has.has('snare12')) has.add('snare3Only');
    if (has.has('pedal4') && has.has('pedal12')) has.add('pedal24');
    if (has.has('quietSnare') && has.has('loudSnare')) has.add('snareContrast');
    if (has.has('hatSixteenth') && has.has('snareContrast')) has.add('funkKit');
    if (
      has.has('rideSwing24') &&
      ['ride0', 'ride4', 'ride8', 'ride12'].every((key) => has.has(key))
    ) {
      has.add('swingRide');
    }
    add('hits', bar.length);
    for (const key of has) add(key);
  }
  return { bars: active.length, sums };
}

for (const [index, row] of manifest.sample.entries()) {
  if (index % shards !== shard) continue;
  try {
    console.log(JSON.stringify({ index, ...extract(row) }));
  } catch (error) {
    console.log(
      JSON.stringify({ index, error: error instanceof Error ? error.message : String(error) }),
    );
  }
}
