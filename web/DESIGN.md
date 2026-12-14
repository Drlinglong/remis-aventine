# Aventine design and data contract

Aventine is a game localization leaderboard people can bookmark, inspect and cite.
The first screen answers which translation recipes score well, what they cost and
which language directions the numbers cover. The headline gives the work a purpose.
A paper can link to this product. Its narrative and promotion belong with the paper.

## The first screen

Keep the original line “Toward a world without language barriers.” and its
Chinese counterpart “迈向一个没有语言壁垒的世界。” Give the words a clear
two-line rhythm in ink and gold. Pair them with one sentence about choosing a
model and settings for a game by comparing quality, reliability and cost.

Name the leaderboard and link to [Remis](https://drlinglong.github.io/Remis/)
above the headline in both languages. “From Remis” and “源自 Remis” describe
[where the project began](../docs/zh/developer/vision_and_workflow.md).
Aventine keeps its own name and visual identity.

The score distribution shares the opening with the headline on wide screens.
Show the median until a reader points to or focuses a row. Preserve access to
the plot on phones. Check that three complete rows, including cost, are visible
at 1280 × 720 and four at 390 × 844 in the default view.

## Reading order

1. Show the scope, version, release date, visible recipe count and real leading rows
   immediately. Keep scores, USD generation cost and model settings legible together.
   Give readers the original snapshot and the complete catalog without a second site.
2. Put controls close to the rows. Let readers change direction, search, filter, sort,
   open a recipe, select two for comparison and share that pair. The full archive of
   earlier product generations stays reachable. A saved selection applies to both
   the leaderboard and analysis within its edition.
3. Move detailed findings and charts to **Analysis**. Use real examples that connect
   a resource budget to a measured outcome and its evidence. Keep **Methodology**
   close to the ranking, with per-release downloads, sample definitions, judge
   changes, limitations and execution details.
4. Keep archived pilots visually and logically separate. Preserve documented
   observations. The old nine-recipe illustration has 15 explicitly recorded
   pairings out of 36. Never fill a missing cell from rank, model name or position.

## Editorial style

Use the [beacon mark](public/brand/README.md), warm ivory paper, ink type,
fine rules and pale gold. Reserve dark gold or teal for readable accents. In score
bars, gold represents preference and teal represents reliability. Repeat these
encodings on the scoring and detail pages. In paired comparisons the two sides
identify the two recipes. Give each chart its own explicit legend.

Use Newsreader for display type, Inter for controls and prose, JetBrains Mono for
aligned data, and appropriate system fallbacks for Chinese. Leave enough room for
a quantization suffix and a translated label. Keep the first rows above the fold.
Avoid marketing banners, oversized winner blocks, repeated cards and ornamental
gradients. Chart labels and units must survive screenshots. Maintain light and
dark palettes, visible focus, generous hit targets and an equivalent keyboard path.

Animate movement only to help track a recipe or a metric. Key rows by stable IDs,
retain focus and turn off reordering animations and chart transitions under
`prefers-reduced-motion: reduce`. Never use position changes during a sort as
historical deltas. A phone should show name, setting, score, cost and comparison
without horizontal scrolling. Expose secondary metrics in row details and show a
hidden sort measure next to the recipe when selected.

## What a number means

- A row is the evaluated translation recipe, including the recorded configuration.
  Resolve execution settings by identity hash and model ID. An unspecified reasoning
  effort cannot establish whether reasoning was enabled. Keep missing values explicit.
- Use the published `zh_en_score` or the requested direction's `score` before
  rounding. The two directions carry equal weight. Within a direction the score
  combines 60% soft preference and 40% hard reliability. The displayed components
  also give each direction equal weight. Never pool their points to infer the score.
- Coverage counts resolved observations over eligible observations. Distinguish
  model-side observations from unique paired cases, prompts, translated entries,
  generation calls and judge requests. Show both directions' denominators in the
  expanded row. Preserve unresolved cases and do not imply human ground truth.
- Rank within the selected direction and set of recipes. Searching and sorting by
  a secondary metric retain that score rank. Use the latest generation per known
  product line by default. Show all via the selector. The original snapshot and
  combined catalog use different storage keys.
- Append newly seen model IDs in published order. Preserve the first placement and
  keep later rechecks on version-specific detail pages. Expose the original release
  date, source JSON, commit and execution hash. Opponents and judge panels differ.
  Cross-version order and frontiers are exploratory. These aggregates supply no
  confidence intervals, statistical significance or comparable time series.
- Costs, elapsed time and token counts describe the full bilingual generation run,
  even when viewing a single direction. Mark estimates and verified conversions.
  Exclude unrankable costs from frontiers and put them last in both sort directions.
  Keep upper bounds separate from point estimates. Report judge costs across full
  releases, including rechecks, as a lower bound when fees are missing.
- In figures, state the metric, axis units and transforms, sample size, legend,
  cohort, source and limitations. Do not imply unmeasured values are zero. Preserve
  access via a picker when points overlap. On the efficiency plot, label every
  Pareto-optimal recipe with its model and recorded reasoning setting. Recompute
  labels after selection or metric changes. Show the other labels only on hover,
  focus or tap. Keep the frontier labels on SVG exports, using the same points
  and source releases as the interactive figure.

## Release checklist

1. Read the [bilingual slice contract](../examples/v03/README.md) and the
   [fixed-anchor protocol](../docs/zh-en-fixed-anchor-panel-20260925.md). Use only
   reviewed public files from [public/data](public/data/). Keep sealed prompts,
   raw translations, private receipts and experimental outputs outside the site.
   Never run a model or judge to update a view.
2. Register each new version in [the file registry](src/data/zhEnSource.ts),
   [type declarations](src/types/zhEnPreview.ts), [parser](src/data/zhEnPreview.ts)
   and [release notes](src/components/MethodologyView.tsx). Check the
   [schema](../src/remis_aventine/schemas/v03-zh-en-public-result.schema.json)
   and both languages. Fail closed for an incomplete catalog, especially a missing
   original. An unavailable requested version must never silently show another one.
3. Check default generation grouping, product labels, local vendor marks, evidence
   hashes and judge-cost caveats. Preserve `lang`, `model`, `score_version`,
   `view=history`, analysis and comparison links in a relative Pages subdirectory.
4. Follow [the test instructions](README.md#verify-a-change). Update independent
   test expectations from the new public files. Verify every displayed placement,
   both sort directions, filters and reset, reload, row expansion, two-recipe links,
   keyboard focus, touch, long names, missing data, both themes and reduced motion.
   Check English and Chinese at desktop widths and down to 320 CSS pixels.
5. Refresh [the README assets](../docs/assets/site/) via the browser script.
   Inspect the SVG and captures for clipped labels, overlapping marks and visible
   source details. Update the [repository introduction](../README.md) with the
   matching release date, selection counts and links. Check that the Pages build
   includes the public schema and font licenses.
