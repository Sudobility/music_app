/**
 * The one place this app plugs into `@sudobility/music_ui` (the editor UI:
 * toolbar, transport, inspector, dialogs, print): the app's i18n handed to the
 * library as its texts, links with the language prefix, React Router
 * navigation and toasts. Mounted once in `App.tsx`, inside the router and
 * after `@/i18n` has initialised.
 *
 * Texts: the library addresses its texts by this app's i18n keys (the music
 * libraries name their labels by key), so the mapping is the whole `app`
 * bundle, regrouped — see `useMusicUiTexts` below. Navigation by route name
 * stays on `NavigatorProvider` (`@/app/navigation`).
 */
import { useMemo, useSyncExternalStore, type ReactNode } from 'react';
import i18next from 'i18next';
import './musicUiServices';
import { useInRouterContext, useLocation, useNavigate } from 'react-router-dom';
import { getInfoService } from '@sudobility/di';
import {
  MusicUiProvider,
  type IconComponent,
  type MusicIconName,
  type MusicTextsOverride,
  type NotifyFn,
} from '@sudobility/music_ui';
import {
  ArrowDownTrayIcon,
  ArrowPathRoundedSquareIcon,
  ArrowUturnLeftIcon,
  ArrowUturnRightIcon,
  ChevronDoubleLeftIcon,
  ChevronDoubleRightIcon,
  Cog6ToothIcon,
  CubeTransparentIcon,
  EllipsisHorizontalIcon,
  ExclamationTriangleIcon,
  MagnifyingGlassMinusIcon,
  MagnifyingGlassPlusIcon,
  PauseIcon,
  PencilIcon,
  PlayIcon,
  PlusIcon,
  QuestionMarkCircleIcon,
  SpeakerWaveIcon,
} from '@heroicons/react/24/solid';
import {
  BookOpenIcon,
  CameraIcon,
  CheckIcon,
  ChevronLeftIcon,
  ClockIcon,
  DocumentArrowDownIcon,
  MusicalNoteIcon,
  PrinterIcon,
  RectangleStackIcon,
  XMarkIcon,
} from '@heroicons/react/24/outline';
import { CONSTANTS } from '@/config/constants';
import { isLanguageSupported } from '@/config/languages';

/**
 * The library's icons, by name: the heroicons this app's bars have always
 * drawn, in the weight each was drawn in (solid on the editing and playback
 * bars and for the app bar's actions, outline for its document glyphs). The
 * library sizes and inks them by class.
 */
const ICONS: Record<MusicIconName, IconComponent> = {
  check: CheckIcon,
  close: XMarkIcon,
  chevronLeft: ChevronLeftIcon,
  chevronDoubleLeft: ChevronDoubleLeftIcon,
  chevronDoubleRight: ChevronDoubleRightIcon,
  plus: PlusIcon,
  pencil: PencilIcon,
  more: EllipsisHorizontalIcon,
  zoomIn: MagnifyingGlassPlusIcon,
  zoomOut: MagnifyingGlassMinusIcon,
  play: PlayIcon,
  pause: PauseIcon,
  loop: ArrowPathRoundedSquareIcon,
  spatial: CubeTransparentIcon,
  speaker: SpeakerWaveIcon,
  warning: ExclamationTriangleIcon,
  undo: ArrowUturnLeftIcon,
  redo: ArrowUturnRightIcon,
  download: ArrowDownTrayIcon,
  exportFile: DocumentArrowDownIcon,
  print: PrinterIcon,
  camera: CameraIcon,
  history: ClockIcon,
  settings: Cog6ToothIcon,
  help: QuestionMarkCircleIcon,
  docs: BookOpenIcon,
  projects: RectangleStackIcon,
  music: MusicalNoteIcon,
};

const NAMESPACE = 'app';
const FALLBACK_LANGUAGE = 'en';

type Bundle = { [key: string]: string | Bundle };

/** One group's texts by the rest of their key (`tab.note`), `{{x}}` as `{x}`. */
function flatten(node: Bundle, prefix: string, into: Record<string, string>) {
  for (const [key, value] of Object.entries(node)) {
    if (typeof value === 'string') {
      into[prefix + key] = value
        // i18next's `defaultVariables`: the app's name is not a translation.
        .replace(/\{\{\s*appName\s*\}\}/g, CONSTANTS.APP_NAME)
        .replace(/\{\{\s*(\w+)\s*\}\}/g, '{$1}');
    } else if (value && typeof value === 'object') {
      flatten(value, `${prefix}${key}.`, into);
    }
  }
}

/** The `app` bundle of each language, fallback first, as the library's groups. */
function bundleTexts(languages: readonly string[]): MusicTextsOverride {
  const texts: Record<string, Record<string, string>> = {};
  for (const language of languages) {
    const bundle = i18next.getResourceBundle(language, NAMESPACE) as Bundle | undefined;
    if (!bundle) continue;
    for (const [group, value] of Object.entries(bundle)) {
      if (!value || typeof value !== 'object') continue;
      flatten(value, '', (texts[group] ??= {}));
    }
  }
  return texts;
}

/** Bumped whenever the language changes or a bundle arrives or changes. */
let version = 0;
function subscribe(onChange: () => void): () => void {
  const bump = () => {
    version += 1;
    onChange();
  };
  i18next.on('languageChanged', bump);
  i18next.on('loaded', bump);
  i18next.store?.on('added', bump);
  i18next.store?.on('removed', bump);
  return () => {
    i18next.off('languageChanged', bump);
    i18next.off('loaded', bump);
    i18next.store?.off('added', bump);
    i18next.store?.off('removed', bump);
  };
}
const getVersion = () => version;

/**
 * The library's texts in the current language: every `app` key this app has,
 * over the English fallback, exactly what `t()` would have answered. Keys the
 * bundle lacks stay on the library's English defaults.
 */
function useMusicUiTexts(): { texts: MusicTextsOverride; language: string } {
  const loaded = useSyncExternalStore(subscribe, getVersion, getVersion);
  const language = i18next.language ?? FALLBACK_LANGUAGE;
  const texts = useMemo(
    () =>
      bundleTexts(
        language === FALLBACK_LANGUAGE ? [FALLBACK_LANGUAGE] : [FALLBACK_LANGUAGE, language],
      ),
    // `loaded` re-maps the texts when a bundle arrives.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [language, loaded],
  );
  return { texts, language };
}

/** The plural category i18next itself picks (`one`, `few`, `other`, …). */
function pluralCategoryFor(language: string): (count: number) => string {
  return (count) => {
    const suffix = i18next.services?.pluralResolver?.getSuffix(language, count);
    const category = typeof suffix === 'string' ? suffix.replace(/^_/, '') : '';
    return category || (count === 1 ? 'one' : 'other');
  };
}

type HostProps = { children: ReactNode };

/** Links and navigation by path: needs the router. */
function RoutedHost({ children }: HostProps) {
  const { texts, language } = useMusicUiTexts();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  // The language is the first path segment (`/:lang/...`); this host sits
  // above the routes, so it reads the location instead of the `:lang` param.
  const segment = pathname.split('/')[1] ?? '';
  const lang = isLanguageSupported(segment)
    ? segment
    : isLanguageSupported(language)
      ? language
      : 'en';
  const href = useMemo(() => (path: string) => `/${lang}${path}`, [lang]);
  const pluralCategory = useMemo(() => pluralCategoryFor(language), [language]);
  return (
    <MusicUiProvider
      texts={texts}
      language={language}
      pluralCategory={pluralCategory}
      href={href}
      navigate={(path) => navigate(href(path))}
      notify={notify}
      icons={ICONS}
    >
      {children}
    </MusicUiProvider>
  );
}

/** Texts and toasts only: a component rendered outside a router (a test). */
function UnroutedHost({ children }: HostProps) {
  const { texts, language } = useMusicUiTexts();
  const pluralCategory = useMemo(() => pluralCategoryFor(language), [language]);
  return (
    <MusicUiProvider
      texts={texts}
      language={language}
      pluralCategory={pluralCategory}
      notify={notify}
      icons={ICONS}
    >
      {children}
    </MusicUiProvider>
  );
}

const notify: NotifyFn = (...args) => getInfoService().show(...args);

export function MusicUiHost({ children }: HostProps) {
  return useInRouterContext() ? (
    <RoutedHost>{children}</RoutedHost>
  ) : (
    <UnroutedHost>{children}</UnroutedHost>
  );
}
