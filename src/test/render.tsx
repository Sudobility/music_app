/**
 * Testing Library's `render`, inside this app's `MusicUiHost`: the editor UI
 * of `@sudobility/music_ui` takes its texts from that host (the app's i18n
 * bundle), so a test of one of its components renders through this, as the
 * app does. A `wrapper` option is kept, inside the host.
 */
import type { ReactElement, ReactNode } from 'react';
import { render as rtlRender, type RenderOptions } from '@testing-library/react';
import { MusicUiHost } from '@/config/musicUi';

export function render(ui: ReactElement, options: RenderOptions = {}) {
  const Inner = options.wrapper;
  const Wrapper = ({ children }: { children: ReactNode }) => (
    <MusicUiHost>{Inner ? <Inner>{children}</Inner> : children}</MusicUiHost>
  );
  return rtlRender(ui, { ...options, wrapper: Wrapper });
}
