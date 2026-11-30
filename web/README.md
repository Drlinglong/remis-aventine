# Aventine web

The React and TypeScript site displays the published Simplified Chinese ↔ English benchmark.
The live site is linked from the [project README](../README.md).

## Local development

Use Node.js 20.19+ in the 20.x line or Node.js 22.12+.

```sh
cd web
npm ci
npm run dev
```

Run `npm run lint` and `npm test` to check changes. Run `npm run build` to generate
`dist/`, including the public schemas, and `npm run preview` to serve that build locally.

## Public data

[`public/data/`](public/data) contains the original `v03-zh-en-results.json` snapshot,
dated `v03-zh-en-anchors-*.json` result files, and execution settings. The site combines
the snapshots into a model catalog. Each row keeps its scoring version and source commit.
The [result schema](../src/remis_aventine/schemas/v03-zh-en-public-result.schema.json)
defines the published result format.

GitHub Pages deploys `web/dist` through the [deploy workflow](../.github/workflows/deploy-pages.yml)
when relevant changes land on `main`. The workflow also supports manual runs.
