/**
 * The web host's `ScoreEditorView`: the shared editor view from
 * `@sudobility/music_ui`, with this app's browser/DOM dependencies supplied.
 *
 * The library owns everything geometric and interactive about the score,
 * including the layered canvas surface and the drag-autoscroll geometry (its
 * shared `ScoreSurface`); the parts that touch this app's services stay here
 * and are injected: the dev/e2e `window.__scoresmith` handle (below), the
 * localized **library copy** (`@/i18n/library-copy` — the library ships no
 * strings), the **voice-record** control (`MediaRecorder` + the app's
 * transcription service, `VoiceRecordButton`), and the playback **controller**
 * (the app-wide `playbackController`, defaulted here so callers that drive the
 * app-wide store pass nothing, while the published page passes its own).
 *
 * This is composition, not UI, which is why it lives in the app: every call
 * site keeps the same prop surface the local component had.
 */
import type { ComponentProps } from 'react';
import { ScoreEditorView as LibScoreEditorView } from '@sudobility/music_ui';
import type { ScoreDebugHandle } from '@sudobility/music_ui';
import { playbackController } from '@/app-library';
import type { EditorStoreApi } from '@/app-library';
import { libraryCopy } from '@/i18n/library-copy';
import { VoiceRecordButton } from './VoiceRecordButton';

type LibProps = ComponentProps<typeof LibScoreEditorView>;

export type ScoreEditorViewProps = Omit<
  LibProps,
  | 'scheduler'
  | 'autoscrollDelta'
  | 'libraryCopy'
  | 'renderVoiceRecord'
  | 'controller'
  | 'debugHandle'
> & {
  /** Defaults to the app-wide `playbackController`; the published page passes its own binding. */
  controller?: LibProps['controller'];
};

/*
  Dev/e2e-only introspection handle (`window.__scoresmith`): with no per-glyph
  DOM to query, a browser test resolves note and measure ids to click
  coordinates through the live render result's bbox maps, reads the scroll box
  and moves the playhead. Gated here (the library holds no `import.meta`), so a
  production build publishes nothing.
*/
const E2E_HANDLE = import.meta.env.DEV || import.meta.env.VITE_E2E === '1';
let published: object | null = null;

/** Module-level so its identity is stable: the surface re-registers when it changes. */
function publishScoresmith(handle: ScoreDebugHandle | null): void {
  const w = window as unknown as Record<string, unknown>;
  if (!handle) {
    if (w.__scoresmith === published) delete w.__scoresmith;
    published = null;
    return;
  }
  published = {
    get result() {
      return handle.result;
    },
    get scrollBox() {
      return document.querySelector('[data-testid="score-editor-scroll"]');
    },
    seek: (tick: number) => handle.seek(tick),
  };
  w.__scoresmith = published;
}

export function ScoreEditorView({
  controller = playbackController,
  ...props
}: ScoreEditorViewProps) {
  return (
    <LibScoreEditorView
      {...props}
      {...(E2E_HANDLE ? { debugHandle: publishScoresmith } : {})}
      controller={controller}
      libraryCopy={libraryCopy}
      renderVoiceRecord={({ store, className, iconClassName, onStart, onTranscriptionJob }) => (
        <VoiceRecordButton
          // The toolbar hands back the store it was given: this app's.
          store={store as EditorStoreApi}
          className={className}
          iconClassName={iconClassName}
          onStart={onStart}
          onTranscriptionJob={onTranscriptionJob}
        />
      )}
    />
  );
}
