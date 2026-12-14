# Aventine web

[Leaderboard](https://drlinglong.github.io/remis-aventine/) ·
[Analysis](https://drlinglong.github.io/remis-aventine/?view=analysis) ·
[Methodology](https://drlinglong.github.io/remis-aventine/?view=methodology) ·
[Design and data contract](DESIGN.md)

## Local development

Use Node.js 20.19+ in the 20.x line or Node.js 22.12+. From the repository root run

```sh
cd web
npm ci
npm run dev
```

The React and TypeScript site reads public snapshots from this checkout. It needs
no provider keys, Python environment or live model calls. Inter, Newsreader and
JetBrains Mono ship locally. The build copies their OFL notices to `dist/licenses/`
alongside the public schema in `dist/schemas/`.

## Verify a change

```sh
npm run lint
npm test
npm run build
npm run preview -- --host 127.0.0.1
```

Run the browser checks after building. Install the matching Chromium once if
Playwright cannot find it. The script starts its own temporary preview on
loopback under `/remis-aventine/`, checks the built files and closes the server.

```sh
npx playwright install chromium
npm run check:browser
```

To refresh [repository screenshots and the exported SVG](../docs/assets/site), run
`npm run check:browser -- --screenshots` against the current build. Review the
output at desktop and phone sizes before publishing it. Updating screenshots
does not change benchmark inputs or scores.

## Use and share the site

- `/` and `?view=results` open the combined leaderboard. The date picker also
  offers the [August snapshot](https://drlinglong.github.io/remis-aventine/?view=history).
- `?view=analysis` reads the same saved recipe selection. Add `&cohort=history`
  to use the original snapshot. The efficiency plot exports standalone SVG files.
- `?view=methodology`, `?view=changelog` and `?view=arena` open the protocol,
  release history and separate nine-recipe pilot archive.
- `?model=openai%2Fgpt-6.2-sol&score_version=v0.3-zh-en-anchors-20261125-v1`
  pins a recipe and release. Use **Copy link** in a comparison to share two IDs.
- `lang=en` and `lang=zh-CN` choose a language. Press `/` to search the entire
  catalog. The search field above the table narrows the current selection.

## Public data and publishing

[Public result files](public/data/) follow the [bilingual result schema](../src/remis_aventine/schemas/v03-zh-en-public-result.schema.json).
[Source order](src/data/zhEnSource.ts) and [catalog composition](src/data/zhEnCatalog.ts)
preserve earlier results. See [the release checklist](DESIGN.md#release-checklist)
before adding a snapshot.

Vite uses `base: './'`. [GitHub Pages](../.github/workflows/deploy-pages.yml)
publishes `web/dist` on matching pushes to `main` or the legacy
`codex/aventine-web-redesign` branch, and on manual dispatch. A local build
does not publish the site.
