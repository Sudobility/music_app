/**
 * This app's platform services for `@sudobility/music_ui`.
 *
 * The library is one source for web and React Native and holds no browser
 * code; what its components need from the browser is registered here once
 * (`setMusicServices`), at module load, before anything renders: the OS
 * colour scheme and reduced motion (media queries), whether the tab is in
 * front, the audio output devices (`mediaDevices` + the player's
 * `setSinkId`) and the groove audition (a synthesised `AudioContext`).
 *
 * Three more hosts are registered beside it, each a seam of one library area:
 * whether keyboard focus is inside an open dialog (the editor's shortcuts
 * stand down there), the import flows' file chooser (a real, named
 * `<input type="file">`, which the end-to-end tests hand files to) and the
 * print page's browser services (`<style>` rules, one DOM canvas per system
 * at print resolution, `window.print()`, the browser's languages).
 *
 * No JSX here (`createElement`), so the file stays a plain module of services.
 * Imported for its side effect by `./musicUi.tsx` and by the vitest setup
 * (`src/test/setup.ts`), so components rendered without the host still have
 * the services.
 */
import { createElement, forwardRef, useEffect, useImperativeHandle, useRef } from 'react';
import type { ChangeEvent } from 'react';
import { getMusicPlayerIfInitialized } from '@sudobility/music_player/core';
import { groovePreviewSchedule } from '@sudobility/music_lib';
import type { GroovePreview } from '@sudobility/music_lib';
import type { ForegroundPort } from '@sudobility/music_client';
import type { DrawingContext2D } from '@sudobility/music_drawing';
import type { PickedFile } from '@sudobility/ui/components';
import {
  setFileChooser,
  setKeyboardFocusInDialog,
  setMusicServices,
  setPrintPageHost,
  type AudioOutputs,
  type FileChooserComponent,
  type FileChooserHandle,
  type FileChooserProps,
  type PrintPageHost,
  type PrintSurfaceProps,
  type MusicServices,
  type StartGrooveAudition,
  type SystemAppearance,
  type SystemColorScheme,
} from '@sudobility/music_ui';

const PREFERS_DARK_QUERY = '(prefers-color-scheme: dark)';
const PREFERS_REDUCED_MOTION_QUERY = '(prefers-reduced-motion: reduce)';

/** `null` where there is no `matchMedia` (SSR, older jsdom). */
function prefersDarkQuery(): MediaQueryList | null {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return null;
  return window.matchMedia(PREFERS_DARK_QUERY);
}

export const getSystemColorScheme: SystemAppearance['getSystemColorScheme'] =
  (): SystemColorScheme => (prefersDarkQuery()?.matches ? 'dark' : 'light');

export const subscribeSystemColorScheme: SystemAppearance['subscribeSystemColorScheme'] = (
  onChange,
) => {
  const media = prefersDarkQuery();
  if (!media) return () => undefined;
  media.addEventListener('change', onChange);
  return () => media.removeEventListener('change', onChange);
};

export const prefersReducedMotion: SystemAppearance['prefersReducedMotion'] = () => {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return false;
  try {
    return window.matchMedia(PREFERS_REDUCED_MOTION_QUERY).matches;
  } catch {
    return false;
  }
};

export const APP_FOREGROUND: ForegroundPort = {
  isForeground: () => !document.hidden,
  subscribe: (onForeground) => {
    const handler = (): void => {
      if (!document.hidden) onForeground();
    };
    document.addEventListener('visibilitychange', handler);
    return () => document.removeEventListener('visibilitychange', handler);
  },
};

type OutputPlayer = {
  setAudioOutputDevice?: (deviceId: string) => Promise<void>;
  getAudioOutputDeviceId?: () => string;
};
type SelectableMediaDevices = MediaDevices & {
  selectAudioOutput?: () => Promise<MediaDeviceInfo>;
};

/** The system default: the player's is the empty device id. */
const DEFAULT_DEVICE = '__default_audio_output__';

function outputPlayer(): OutputPlayer | null {
  return getMusicPlayerIfInitialized() as OutputPlayer | null;
}

function mediaDevices(): SelectableMediaDevices | undefined {
  return typeof navigator === 'undefined'
    ? undefined
    : (navigator.mediaDevices as SelectableMediaDevices | undefined);
}

export const audioOutputs: AudioOutputs = {
  supported: () =>
    typeof AudioContext !== 'undefined' &&
    'setSinkId' in AudioContext.prototype &&
    !!mediaDevices() &&
    !!outputPlayer()?.setAudioOutputDevice,
  list: async () => {
    const devices = mediaDevices();
    // A browser that refuses to list still has its default to offer.
    const found = devices
      ? await devices.enumerateDevices().catch(() => [] as MediaDeviceInfo[])
      : [];
    return [
      { id: DEFAULT_DEVICE, name: '', isDefault: true },
      ...found
        .filter(
          (device) =>
            device.kind === 'audiooutput' && !!device.deviceId && device.deviceId !== 'default',
        )
        .map((device) => ({ id: device.deviceId, name: device.label })),
    ];
  },
  selected: () => outputPlayer()?.getAudioOutputDeviceId?.() || DEFAULT_DEVICE,
  select: async (id) => {
    const player = outputPlayer();
    if (!player?.setAudioOutputDevice) throw new Error('no audio output');
    await player.setAudioOutputDevice(id === DEFAULT_DEVICE ? '' : id);
  },
  canChoose: () => !!mediaDevices()?.selectAudioOutput,
  choose: async () => {
    const chosen = await mediaDevices()?.selectAudioOutput?.();
    return chosen ? chosen.deviceId : null;
  },
  onDevicesChange: (listener) => {
    const devices = mediaDevices();
    if (!devices) return () => undefined;
    devices.addEventListener?.('devicechange', listener);
    return () => devices.removeEventListener?.('devicechange', listener);
  },
  reportFailure: () => undefined,
};

/** Schedules the groove on `context`; answers how long it sounds, in ms. */
export async function playGroovePreview(
  context: AudioContext,
  groove: GroovePreview,
  bpm: number,
): Promise<number> {
  if (context.state === 'suspended') await context.resume();
  const { hits, durationMs } = groovePreviewSchedule(groove, bpm);
  const time = context.currentTime + 0.04;
  const noise = context.createBuffer(1, Math.ceil(context.sampleRate / 5), context.sampleRate);
  const samples = noise.getChannelData(0);
  for (let i = 0; i < samples.length; i++) samples[i] = Math.random() * 2 - 1;
  for (const { midi, atMs } of hits) {
    const at = time + atMs / 1000;
    const gain = context.createGain();
    gain.connect(context.destination);
    const kick = midi === 36;
    const snare = midi === 38;
    gain.gain.setValueAtTime(kick ? 0.16 : snare ? 0.1 : 0.045, at);
    gain.gain.exponentialRampToValueAtTime(0.001, at + 0.12);
    if (kick) {
      const tone = context.createOscillator();
      tone.frequency.setValueAtTime(110, at);
      tone.frequency.exponentialRampToValueAtTime(48, at + 0.09);
      tone.connect(gain);
      tone.start(at);
      tone.stop(at + 0.13);
    } else {
      const sound = context.createBufferSource();
      sound.buffer = noise;
      const filter = context.createBiquadFilter();
      filter.type = 'highpass';
      filter.frequency.value = snare ? 900 : 5200;
      sound.connect(filter).connect(gain);
      sound.start(at);
      sound.stop(at + 0.13);
    }
  }
  return Math.ceil(durationMs + 200);
}

export const startGrooveAudition: StartGrooveAudition = (groove, { bpm, onFinish }) => {
  const context = new AudioContext();
  let timer: ReturnType<typeof setTimeout> | null = null;
  let cancelled = false;
  const close = (): void => {
    if (context.state !== 'closed') void context.close();
  };
  const ready = playGroovePreview(context, groove, bpm).then(
    (duration) => {
      if (cancelled) return;
      timer = setTimeout(() => {
        timer = null;
        close();
        onFinish();
      }, duration);
    },
    (error) => {
      close();
      throw error;
    },
  );
  return {
    ready,
    cancel: () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
      timer = null;
      close();
    },
  };
};

export const WEB_MUSIC_SERVICES: MusicServices = {
  appearance: {
    getSystemColorScheme,
    subscribeSystemColorScheme,
    prefersReducedMotion,
  },
  foreground: APP_FOREGROUND,
  audioOutputs,
  startGrooveAudition,
};

/** A picked file that still carries the browser's own `File` (for an upload). */
export type WebPickedFile = PickedFile & { readonly file: File };

export function webPickedFile(file: File): WebPickedFile {
  return {
    name: file.name,
    mime: file.type,
    size: file.size,
    file,
    bytes: async () => new Uint8Array(await file.arrayBuffer()),
    text: () => file.text(),
  };
}

/**
 * The browser's own `File` behind a picked file. `WebFileChooser` (below) is
 * the only chooser this app registers, so every file the import flows hand up
 * carries one.
 */
export function browserFile(picked: PickedFile): File {
  const file = (picked as Partial<WebPickedFile>).file;
  if (!file) throw new Error('The picked file has no browser File');
  return file;
}

/**
 * The import flows' file chooser: a real `<input type="file">` that stays in
 * the document while an import flow is open, named for assistive technology
 * and for the end-to-end tests that hand it a file.
 */
export const WebFileChooser: FileChooserComponent = forwardRef<FileChooserHandle, FileChooserProps>(
  function WebFileChooser({ id, accept, label, disabled, onFiles, onCancel }, ref) {
    const input = useRef<HTMLInputElement>(null);
    useImperativeHandle(ref, () => ({ open: () => input.current?.click() }), []);

    // The browser's `cancel` event (Chrome 113+, Firefox 106+, Safari 16.4+):
    // the chooser was dismissed without a choice. React has no prop for it.
    const cancel = useRef(onCancel);
    cancel.current = onCancel;
    useEffect(() => {
      const element = input.current;
      if (!element) return;
      const handleCancel = (): void => cancel.current();
      element.addEventListener('cancel', handleCancel);
      return () => element.removeEventListener('cancel', handleCancel);
    }, []);

    const handleChange = (event: ChangeEvent<HTMLInputElement>): void => {
      const files = Array.from(event.target.files ?? []);
      // Cleared so picking the *same* file again still fires a change event,
      // which is what happens after a failed read, when retrying the same file
      // is the obvious thing to try.
      event.target.value = '';
      if (files.length > 0) onFiles(files.map(webPickedFile));
    };

    return createElement('input', {
      ref: input,
      id,
      type: 'file',
      accept,
      className: 'sr-only',
      'aria-label': label,
      disabled,
      onChange: handleChange,
    });
  },
);

function WebPrintSurface({ pixelWidth, pixelHeight, paint, onPainted }: PrintSurfaceProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    // Drawn far larger than it is displayed: the CSS width is the page, the
    // backing store is print resolution.
    canvas.width = pixelWidth;
    canvas.height = pixelHeight;
    const ctx = canvas.getContext('2d');
    if (ctx) paint(ctx as unknown as DrawingContext2D);
    onPainted();
  }, [pixelWidth, pixelHeight, paint, onPainted]);
  return createElement('canvas', {
    ref: canvasRef,
    style: { width: '100%', display: 'block' },
  });
}

/** The print page's browser services (`PrintView`). */
export const WEB_PRINT_PAGE_HOST: PrintPageHost = {
  Style: ({ css }) => createElement('style', null, css),
  Surface: WebPrintSurface,
  print: () => window.print(),
  languages: () => (typeof navigator === 'undefined' ? [] : navigator.languages),
};

/** Whether keyboard focus is inside an open dialog: the editor's keys stand down there. */
export const keyboardFocusInDialog = (): boolean =>
  !!document.activeElement?.closest('[role="dialog"]');

setMusicServices(WEB_MUSIC_SERVICES);
setKeyboardFocusInDialog(keyboardFocusInDialog);
setFileChooser(WebFileChooser);
setPrintPageHost(WEB_PRINT_PAGE_HOST);
