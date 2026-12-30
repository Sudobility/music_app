import { createHash } from 'node:crypto';
import { constants, openSync, closeSync, fstatSync, readSync } from 'node:fs';
import { join } from 'node:path';

import { decodeMidi } from '../../../music_codecs/src/midi/decode';
import { measureTrackRoles } from './inventory-features';
import { accompanimentProfile, specialtyKitProfile } from './extended-features';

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
const byteLimit = Number(process.env.MOOSIAC_MIDI_MAX_BYTES ?? 2_097_152);
const corpusMode = process.env.MOOSIAC_MIDI_CORPUS === '1';
const patternMode = process.env.MOOSIAC_MIDI_PATTERNS === '1';
const fullProfiles = process.env.MOOSIAC_MIDI_FULL_PROFILES === '1';
const familyProfiles = process.env.MOOSIAC_MIDI_FAMILY_PROFILES === '1';
const extendedProfiles = process.env.MOOSIAC_MIDI_EXTENDED_PROFILES === '1';
const cellMode = process.env.MOOSIAC_MIDI_CELLS === '1';
const vendorMode = process.env.MOOSIAC_MIDI_VENDOR_MAPS === '1';

// Toontrack's extended General MIDI layout keeps the GM kit notes and adds
// articulations outside them. These are the hi-hat and snare-edge notes from the
// published Superior Drummer layout (Sound On Sound, February 2009), with C1 as
// note 36. Only the roles measured here are aliased.
const toontrackAliases: Partial<Record<number, number>> = {
  17: 46, // hi-hat open 5
  21: 44, // hi-hat closed pedal
  22: 42, // hi-hat closed
  24: 46, // hi-hat open 1
  25: 46, // hi-hat open 2
  26: 46, // hi-hat open 3
  33: 38, // snare edge
  60: 46, // hi-hat open 4
  62: 42, // hi-hat tight
  63: 42, // hi-hat tight tip
  64: 42, // hi-hat sequenced hard
  65: 42, // hi-hat sequenced soft
};
const usesToontrackLayout = (source: string) =>
  /^Toontrack\/(?:EZX_|EZD_|N\.Y - AVATAR$)/.test(source) &&
  source !== 'Toontrack/EZX_DRUMKIT_FROM_HELL' &&
  source !== 'Toontrack/EZX_LATIN_PERCUSSION';

// General MIDI percussion grouped into the roles a style cell can name.
const cellRoles: Partial<Record<number, string>> = {};
for (const [role, pitches] of Object.entries({
  kick: [35, 36],
  snare: [38, 40],
  stick: [37],
  clap: [39],
  hat: [42],
  pedal: [44],
  openHat: [46],
  ride: [51, 53, 59],
  tom: [41, 43, 45, 47, 48, 50],
  tambourine: [54],
  cowbell: [56],
  bongo: [60, 61],
  conga: [62, 63, 64],
  timbale: [65, 66],
  agogo: [67, 68],
  shaker: [69, 70, 82],
  guiro: [73, 74],
  clave: [75],
  woodblock: [76, 77],
  cuica: [78, 79],
  triangle: [80, 81],
})) {
  for (const pitch of pitches) cellRoles[pitch] = role;
}
const cellBarQuarters: Record<string, number> = { '4/4': 4, '2/4': 2, '6/8': 3 };

// Aliases in the Drumkit From Hell EZX map, restricted to the kit roles we measure.
const dfhAliases: Partial<Record<number, number>> = {
  21: 44,
  22: 42,
  33: 38,
  34: 36,
  56: 53,
  65: 42,
  70: 38,
  96: 51,
  97: 53,
  98: 59,
  99: 51,
  100: 51,
  101: 51,
  102: 53,
  103: 59,
  104: 51,
};
const digest = (value: string | Uint8Array) => createHash('sha256').update(value).digest('hex');

function standardMidi(bytes: Buffer): Buffer {
  // MacBinary stores the data fork immediately after its 128-byte header.
  if (
    bytes.length >= 142 &&
    bytes[0] === 0 &&
    bytes[1] >= 1 &&
    bytes[1] <= 63 &&
    bytes.toString('ascii', 128, 132) === 'MThd'
  ) {
    const forkLength = bytes.readUInt32BE(83);
    if (forkLength < 14 || 128 + forkLength > bytes.length) {
      throw new Error('truncated MacBinary MIDI data fork');
    }
    return bytes.subarray(128, 128 + forkLength);
  }
  if (bytes.toString('ascii', 0, 4) !== 'RIFF' || bytes.toString('ascii', 8, 12) !== 'RMID') {
    return bytes;
  }
  for (let offset = 12; offset + 8 <= bytes.length;) {
    const size = bytes.readUInt32LE(offset + 4);
    const start = offset + 8;
    if (start + size > bytes.length) throw new Error('truncated RMID chunk');
    if (bytes.toString('ascii', offset, offset + 4) === 'data') {
      return bytes.subarray(start, start + size);
    }
    offset = start + size + (size % 2);
  }
  throw new Error('RMID contains no data chunk');
}

function decodeBytes(payload: Buffer) {
  const data =
    payload.byteOffset === 0 && payload.byteLength === payload.buffer.byteLength
      ? (payload.buffer as ArrayBuffer)
      : Uint8Array.from(payload).buffer;
  return decodeMidi(data);
}

function decodeIndependentSequences(
  payload: Buffer,
  original: Buffer,
  format: number,
  division: number,
) {
  const smpte = Boolean(division & 0x8000);
  const fps = 256 - (division >> 8);
  const subframes = division & 255;
  if (smpte && (![24, 25, 29, 30].includes(fps) || !subframes)) {
    throw new Error('invalid SMPTE time division');
  }
  // Use a temporary division solely to let the shared parser enumerate events.
  // SMPTE does not supply the musical grid used by the genre measurements.
  const parserDivision = smpte ? fps * subframes : division;
  const buffers: Buffer[] = [];
  if (format === 2) {
    const header = Buffer.from(payload.subarray(0, 14));
    header.writeUInt32BE(6, 4);
    header.writeUInt16BE(0, 8);
    header.writeUInt16BE(1, 10);
    header.writeUInt16BE(parserDivision, 12);
    for (let offset = 8 + payload.readUInt32BE(4); offset + 8 <= payload.length;) {
      const end = offset + 8 + payload.readUInt32BE(offset + 4);
      if (end > payload.length) throw new Error('truncated format 2 track');
      if (payload.toString('ascii', offset, offset + 4) === 'MTrk') {
        buffers.push(Buffer.concat([header, payload.subarray(offset, end)]));
      }
      offset = end;
    }
  } else {
    const copy = Buffer.from(payload);
    copy.writeUInt16BE(parserDivision, 12);
    buffers.push(copy);
  }
  const sequences = buffers.map(decodeBytes);
  const tracks = sequences.flatMap((sequence) =>
    sequence.tracks.filter((track) => track.notes.length),
  );
  if (!tracks.length) throw new Error('no notes');
  const notes = tracks.reduce((count, track) => count + track.notes.length, 0);
  const kitNotes = tracks.reduce(
    (count, track) => count + (track.channel === 9 ? track.notes.length : 0),
    0,
  );
  return {
    hash: digest(original),
    equivalent: digest(payload),
    bytes: original.length,
    format,
    timing: smpte ? 'smpte' : 'independent sequences',
    sequences: sequences.length,
    tracks: tracks.length,
    notes,
    kitNotes,
    meter: null,
    observations: null,
    ...(fullProfiles ? { profileStatus: 'no shared musical grid' } : {}),
  };
}

function extract(row: Input) {
  const path = join(manifest.root, row.path);
  const fd = openSync(path, constants.O_RDONLY | constants.O_NOFOLLOW);
  let bytes: Buffer;
  try {
    const opened = fstatSync(fd);
    if (
      !opened.isFile() ||
      !opened.blocks ||
      opened.size !== row.size ||
      opened.size > byteLimit ||
      Math.abs(opened.mtimeMs - row.mtime / 1e6) > 1
    ) {
      throw new Error('file changed or is unavailable');
    }
    bytes = Buffer.allocUnsafeSlow(opened.size);
    let offset = 0;
    while (offset < bytes.length) {
      const read = readSync(fd, bytes, offset, bytes.length - offset, null);
      if (read === 0) throw new Error('file truncated while reading');
      offset += read;
    }
  } finally {
    closeSync(fd);
  }
  const payload = standardMidi(bytes);
  if (payload.length < 14 || payload.toString('ascii', 0, 4) !== 'MThd')
    throw new Error(`invalid header (${bytes.subarray(0, 4).toString('hex')})`);
  const format = payload.readUInt16BE(8);
  const ppq = payload.readUInt16BE(12);
  if (format > 2 || ppq === 0) throw new Error('unsupported format or timing');
  if (corpusMode && (format === 2 || ppq >= 32768)) {
    return decodeIndependentSequences(payload, bytes, format, ppq);
  }
  if (format > 1 || ppq >= 32768) throw new Error('unsupported format or timing');
  const midi = decodeBytes(payload);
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
        patternMode && kit.length ? bass : [],
      )
    : null;
  const dfh = familyProfiles && stableFour && row.source === 'Toontrack/EZX_DRUMKIT_FROM_HELL';
  const mappedKit =
    dfh && alternateKit.length
      ? alternateKit.map((note) => ({ ...note, midi: dfhAliases[note.midi] ?? note.midi }))
      : [];
  const stableMeter = !meterChanges && !meterConflict ? (meter ?? inferredMeter) : undefined;
  const vintage = row.source === 'Toontrack/EZX_VINTAGE_ROCK';
  const jazz = row.source === 'Toontrack/EZX_JAZZ';
  // These source kits share the documented GM core. Brush swirl is specific
  // to Vintage Rock and is never interpreted as a GM note.
  const claveReference =
    /(?:son|rumba) clave/i.test(row.path.split('/').at(-1) ?? '') &&
    row.source === 'Toontrack/JAZZ' &&
    alternateKit.length > 0 &&
    alternateKit.every((note) => note.midi === 37 || note.midi === 75);
  const specialtyKit = claveReference
    ? alternateKit.map((note) => ({ ...note, midi: 75 }))
    : vintage || jazz
      ? kit.length
        ? kit
        : alternateKit
      : kit;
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
    ...(familyProfiles && stableFour
      ? {
          mappedKitObservations: mappedKit.length
            ? measureKit(mappedKit, ppq, duration, true, [])
            : null,
          transitions: transitionProfiles(kit.length ? kit : alternateKit, ppq),
        }
      : {}),
    ...(extendedProfiles && stableMeter
      ? {
          accompaniment:
            stableMeter === '4/4' && !alternateKit.length
              ? accompanimentProfile(tracks, kit, ppq)
              : {},
          specialtyKit: ['3/4', '6/8', '4/4'].includes(stableMeter)
            ? specialtyKitProfile(specialtyKit, ppq, stableMeter, vintage)
            : null,
        }
      : {}),
    ...(fullProfiles ? { roleFeatures: measureTrackRoles(tracks, ppq) } : {}),
    ...(vendorMode && stableFour && alternateKit.length && usesToontrackLayout(row.source)
      ? {
          vendorObservations: measureKit(
            alternateKit.map((note) => ({
              ...note,
              midi: toontrackAliases[note.midi] ?? note.midi,
            })),
            ppq,
            duration,
            true,
            [],
          ),
        }
      : {}),
    ...(cellMode && stableMeter && stableMeter in cellBarQuarters
      ? {
          cell: measureCell(
            kit.length ? kit : alternateKit,
            ppq,
            duration,
            row.source.startsWith('Toontrack/') || row.source === 'BFD',
            cellBarQuarters[stableMeter],
          ),
        }
      : {}),
    ...(corpusMode
      ? {
          notes: tracks.reduce((count, track) => count + track.notes.length, 0),
          programs: [...new Set(melodic.map((track) => track.instrument.number))].sort(
            (a, b) => a - b,
          ),
          drums: observations
            ? Object.fromEntries(
                [
                  'hits',
                  'mappedHits',
                  'kick0',
                  'backbeat24',
                  'hatSixteenth',
                  'snareContrast',
                  'funkKit',
                  'snare3Only',
                  'fourKick',
                  'swingRide',
                  'rideStraightOffbeat',
                  'pedal24',
                ].map((key) => [key, observations.sums[key] ?? 0]),
              )
            : null,
        }
      : {}),
  };
}

function transitionProfiles(notes: Note[], ppq: number) {
  const attacks = [...new Set(notes.map((note) => Math.round((note.ticks * 16) / ppq)))];
  if (!attacks.length) return null;
  let first = Infinity;
  let last = -Infinity;
  for (const attack of attacks) {
    first = Math.min(first, attack);
    last = Math.max(last, attack);
  }
  function profile(window: number[]) {
    const beats = (Math.max(...window) - Math.min(...window) + 4) / 16;
    return { beats, attacks: window.length, attacksPerBeat: window.length / beats };
  }
  return {
    clip: last - first <= 124 ? profile(attacks) : null,
    start: profile(attacks.filter((attack) => attack - first <= 124)),
    end: profile(attacks.filter((attack) => last - attack <= 124)),
  };
}

/** Count the bars in which each percussion role attacks each sixteenth or swung eighth. */
function measureCell(
  notes: Note[],
  ppq: number,
  duration: number,
  packClip: boolean,
  barQuarters: number,
) {
  const quarterNotes = duration / ppq;
  // A short pack clip may end in silence, as in the 4/4 groove measurement.
  const barCount =
    packClip && quarterNotes >= barQuarters / 2 && quarterNotes < barQuarters
      ? 1
      : Math.floor((quarterNotes + 0.08) / barQuarters);
  const bars: Set<string>[] = Array.from({ length: Math.min(1024, barCount) }, () => new Set());
  const sizes = bars.map(() => 0);
  for (const note of notes) {
    const beats = note.ticks / ppq;
    const index = Math.floor((beats + 0.04) / barQuarters);
    const bar = bars[index];
    if (!bar) continue;
    sizes[index] += 1;
    const role = cellRoles[note.midi];
    if (!role) continue;
    const offset = Math.max(0, beats - barQuarters * index);
    const step = Math.round(offset * 4);
    if (step < barQuarters * 4 && Math.abs(offset * 4 - step) <= 0.24) bar.add(`${role}${step}`);
    else if (Math.abs((offset % 1) - 2 / 3) <= 0.06) bar.add(`${role}S${Math.floor(offset)}`);
  }
  const hits: Record<string, number> = {};
  let active = 0;
  for (const [index, bar] of bars.entries()) {
    if (sizes[index] < 3) continue;
    active += 1;
    for (const key of bar) hits[key] = (hits[key] ?? 0) + 1;
  }
  return active ? { bars: active, hits } : null;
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

function measureKit(notes: Note[], ppq: number, duration: number, packClip: boolean, bass: Note[]) {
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
  const profiles: Record<
    string,
    {
      bars: number;
      hits: Record<string, number>;
      bassBars: number;
      bassAttacks: number;
      pairedAttacks: number;
    }
  > = {};
  const bassByBar = new Map<number, Set<number>>();
  for (const note of bass) {
    const bar = Math.floor((note.ticks / ppq + 0.04) / 4);
    const onsets = bassByBar.get(bar) ?? new Set<number>();
    onsets.add(Math.round((note.ticks * 480) / ppq - 1920 * bar));
    bassByBar.set(bar, onsets);
  }
  const add = (key: string, count = 1) => {
    sums[key] = (sums[key] ?? 0) + count;
  };
  for (const [barIndex, bar] of bars.entries()) {
    if (bar.length < 3) continue;
    const has = new Set<string>();
    const kickBeats = new Set<number>();
    const accentedSnare = new Set<number>();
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
      if (drum === 'snare' && velocity >= 55 && Math.abs(offset - Math.round(offset)) <= 0.06) {
        accentedSnare.add(beat);
      }
      if ((drum === 'hat' || drum === 'ride') && swung) {
        has.add(`${drum}Swing${Math.floor(offset)}`);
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
    if (patternMode && bar.filter((note) => drums[note.midi]).length >= bar.length / 2) {
      const openOffbeats = [2, 6, 10, 14].filter((index) => has.has(`openHat${index}`)).length;
      const hatsOff = [2, 6, 10, 14].filter((index) => has.has(`hat${index}`)).length;
      const swungCymbals = [0, 1, 2, 3].filter(
        (index) => has.has(`hatSwing${index}`) || has.has(`rideSwing${index}`),
      ).length;
      const syncopatedKick = [2, 6, 10, 14].some((index) => has.has(`kick${index}`));
      let category: string | null;
      if (has.has('fourKick')) {
        category = openOffbeats >= 2 ? 'openHatFour' : 'four';
      } else if (has.has('swingRide')) {
        category = 'swingRide';
      } else if (kickBeats.size === 1 && kickBeats.has(2) && accentedSnare.has(2) && hatsOff >= 2) {
        category = 'oneDrop';
      } else if (
        has.has('kick0') &&
        accentedSnare.has(2) &&
        !accentedSnare.has(1) &&
        !accentedSnare.has(3)
      ) {
        category = 'halfTime';
      } else if (has.has('backbeat24') && has.has('kick0')) {
        category =
          swungCymbals >= 2
            ? 'shuffle'
            : has.has('hatSixteenth')
              ? 'sixteenthBackbeat'
              : syncopatedKick && !has.has('kick8')
                ? 'brokenBackbeat'
                : has.has('kick8') && !syncopatedKick
                  ? 'twoBeatBackbeat'
                  : 'backbeat';
      } else {
        category = null;
      }
      if (category) {
        const profile = (profiles[category] ??= {
          bars: 0,
          hits: {},
          bassBars: 0,
          bassAttacks: 0,
          pairedAttacks: 0,
        });
        profile.bars += 1;
        const bassStarts = bassByBar.get(barIndex);
        if (bassStarts?.size) {
          const kickStarts = bar
            .filter((note) => drums[note.midi] === 'kick')
            .map((note) => (note.ticks * 480) / ppq - 1920 * barIndex);
          profile.bassBars += 1;
          profile.bassAttacks += bassStarts.size;
          profile.pairedAttacks += [...bassStarts].filter((onset) =>
            kickStarts.some((kick) => Math.abs(kick - onset) <= 30),
          ).length;
        }
        for (const key of has) {
          if (
            /^(kick|snare|hat|openHat|pedal|ride)\d+$/.test(key) ||
            /^(hat|ride)Swing[0-3]$/.test(key)
          ) {
            profile.hits[key] = (profile.hits[key] ?? 0) + 1;
          }
        }
      }
    }
  }
  return { bars: active.length, sums, ...(patternMode ? { profiles } : {}) };
}

for (const [index, row] of manifest.sample.entries()) {
  if (index % shards !== shard) continue;
  try {
    const result = extract(row);
    if (corpusMode && result.observations) {
      // The corpus database needs aggregate counts only.
      result.observations.sums = {};
    }
    console.log(JSON.stringify({ index, ...result }));
  } catch (error) {
    console.log(
      JSON.stringify({ index, error: error instanceof Error ? error.message : String(error) }),
    );
  }
}
