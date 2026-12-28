import { fileURLToPath } from 'node:url';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

const stub = (name: string) => fileURLToPath(new URL(`./src/stubs/${name}.ts`, import.meta.url));

export default defineConfig({
  plugins: [react()],
  resolve: {
    // Single instance of each of these regardless of how @sudobility/music_lib
    // is resolved. Normally it comes from the registry with no nested copies,
    // but a local `bun link` during cross-repo development exposes music_lib's
    // own dev-installed react/zustand — two React instances then break every
    // hook ("Cannot read properties of null (reading 'useCallback')").
    // `three` joins the list for the same reason: `@sudobility/music_spatial`/
    // `music_spatial_core` bring their own dev-installed `three` too, and
    // `@react-three/fiber` breaks the same way on two instances of it.
    dedupe: [
      'react',
      'react-dom',
      'zustand',
      'three',
      // building_blocks is bun-linked (a symlink) in local dev; without these
      // its own imports resolve into the sibling's node_modules (a 2nd copy).
      '@sudobility/building_blocks',
      '@sudobility/components',
      '@sudobility/di_web',
      '@sudobility/di',
      '@sudobility/types',
    ],
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
      // Stub out @sudobility/building_blocks' optional peer deps we don't
      // install (sudobility landing "stubs system" — see its CLAUDE.md).
      '@sudobility/components/subscription': stub('subscription-components'),
      '@sudobility/components/devops': stub('devops-components'),
      '@sudobility/subscription_lib': stub('subscription_lib'),
    },
  },
  server: {
    port: 5039,
  },
  build: {
    // Never inline the Resources page's site icons.
    //
    // Vite base64s any asset under 4KB into the JS, and most of these are 16
    // or 32px favicons that fall well under it — 25 of the 38 did, adding
    // ~49KB to the main bundle. As emitted files they are fetched only by the
    // page that shows them, and cached separately from the app.
    assetsInlineLimit: (filePath: string) =>
      filePath.includes('resource-icons') ? false : undefined,
    rollupOptions: {
      output: {
        /*
          Automatic vendor chunking — one chunk per npm package, derived from
          the path, so there is no hand-maintained list to rot. Route-level
          code (lazy `import()` in `router.tsx`) already splits into its own
          chunks; this keeps third-party code out of them and in stable,
          separately-cached per-package chunks. The React runtime is the one
          grouping (react + react-dom + scheduler must load as a unit).
        */
        manualChunks(id) {
          if (!id.includes('node_modules')) return undefined;
          const after = id.split('node_modules/').pop();
          if (!after) return undefined;
          const seg = after.split('/');
          const pkg = seg[0].startsWith('@') ? `${seg[0]}/${seg[1]}` : seg[0];
          if (pkg === 'react' || pkg === 'react-dom' || pkg === 'scheduler') {
            return 'react';
          }
          return `vendor-${pkg.replace(/^@/, '').replace(/\//g, '-')}`;
        },
      },
    },
  },
  // Exclude music_lib from dev-mode dep pre-bundling: esbuild's prebundle
  // doesn't process the lib's `new Worker(new URL(...))` calls, breaking the
  // MIDI/quantize workers in dev (prod builds handle them fine). Excluding
  // lets Vite transform the package per-module so worker URLs resolve; its
  // CJS deps are pre-bundled explicitly instead.
  optimizeDeps: {
    // esbuild's dep pre-bundler does not handle `new Worker(new URL(...))`,
    // which music_lib uses for MIDI import and quantize.
    exclude: [
      // This app consumes freshly rebuilt local music_editing exports during
      // development; keep Vite from serving a stale prebundle after package
      // rebuilds add or change named exports.
      '@sudobility/music_editing',
      '@sudobility/music_lib',
      '@sudobility/music_io',
      '@sudobility/music_player',
      // music_synth for the same stale-prebundle reason and one of its own: it
      // lazily `import('js-synthesizer')`, and the pre-bundler resolves that
      // eagerly into a chunk whose worklet asset URLs no longer point where the
      // app serves them. (This concern moved here from music_player when the web
      // synth was extracted into music_synth.)
      '@sudobility/music_synth',
    ],
    // No `dexie`: it went with the IndexedDB persistence the server-backed
    // store replaced, and naming an uninstalled package here makes Vite log a
    // resolve failure on every dev start.
    // No `tone`: the soundfont engine replaced Tone.js and the dependency is
    // gone. Vite only re-resolves this list when the lockfile changes, so a
    // stale entry here sits harmless for weeks and then fails a dev start that
    // has nothing to do with whatever changed. `@tonejs/midi` is unrelated to
    // `tone` and is still a real dependency.
    include: ['@tonejs/midi', 'immer', 'zustand', 'vexflow', 'zod'],
  },
  test: {
    environment: 'jsdom',
    // jsdom only exposes localStorage for a document with a real origin.
    // Node's newer localStorage warning is otherwise surfaced as an undefined
    // window.localStorage in tests that exercise device preferences.
    environmentOptions: {
      jsdom: {
        url: 'http://localhost/',
      },
    },
    /*
      Worker startup, not test speed, is what made this suite unreliable.

      Vitest's `forks` pool sizes itself from the core count, and each worker
      here is a jsdom document plus a whole editor. On an 8-core machine that
      is enough concurrent heavyweight processes that some never finish
      starting, and the run dies with

          [vitest-pool]: Failed to start forks worker for <file>
          Caused by: Timeout waiting for worker to respond

      — which surfaces as an arbitrary test "failing" and passing on a rerun.
      It cost a release: `push_all` stopped on music_app with `Tests failed`
      while every file passed in isolation.

      Capped at half the cores so a build or a second suite running alongside
      still has room. It costs some wall-clock and buys a suite whose green is
      worth believing.
    */
    pool: 'forks',
    maxWorkers: 4,
    /*
      Generous, but not the fix for the above: the generation specs drive a job
      through several poll intervals with real user typing, and a whole editor
      mounts to do it. A slow test is cheaper to keep than a quietly unreliable
      one, and 30s still fails a genuine hang as a hang.
    */
    testTimeout: 30000,
    hookTimeout: 30000,
    globals: true,
    setupFiles: ['./src/test/setup.ts'],
    css: true,
    exclude: ['node_modules', 'dist', 'e2e'],
    // Two reasons to inline, both the same shape: Node's ESM loader is
    // stricter than what these packages are built for.
    //
    // music_lib ships ESM that imports CJS deps (@tonejs/midi), whose named
    // imports Node cannot interop. consumables_client is compiled by tsc with
    // extensionless relative imports, which Node rejects as
    // ERR_UNSUPPORTED_DIR_IMPORT. The browser never sees this issue, because
    // Vite resolves it; only vitest, which hands bare dependencies to Node,
    // does.
    //
    // consumables_pages needs no entry: it is Vite-bundled like entity_pages,
    // so its output has no relative imports at all.
    //
    // music_spatial (matches music_spatial_core too, as a substring) is the
    // extensionless-relative-import case again -- it and music_spatial_core
    // share music_editing's own tsc/tsconfig conventions, extensionless
    // relative imports included, and hit the identical
    // "Cannot find module '.../dist/SpatialView'" failure without this.
    server: {
      deps: {
        inline: true,
      },
    },
    coverage: {
      provider: 'v8',
      reporter: ['text', 'html', 'lcov'],
      exclude: ['node_modules/', 'e2e/', 'src/test/'],
    },
  },
});
