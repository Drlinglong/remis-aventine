"""Render a standalone, offline preview of a six-axis trial report."""

from __future__ import annotations

from base64 import b64encode
from hashlib import sha256
from html import escape
from math import cos, radians, sin

AXES = {
    "semantic": "语义准确",
    "style": "文学表现",
    "format": "格式可靠",
    "context": "上下文理解",
    "terminology": "术语遵循",
    "repair": "校对修复",
}
DIRECTIONS = {
    "en->zh-CN": "英译中",
    "zh-CN->en": "中译英",
    "zh-en": "中译英",
    "en-zh": "英译中",
    "zh_to_en": "中译英",
    "en_to_zh": "英译中",
}
REPAIR_COUNTS = {
    "fixed": "固定错稿通过",
    "self_check": "自查稿",
    "whitespace_only": "仅空白",
}
OUTCOMES = {
    "pass": "通过",
    "fail": "失败",
    "win": "胜",
    "loss": "负",
    "tie": "平",
    "neither": "双败",
    "unresolved": "未决",
    "missing": "缺失",
    "position_inconsistent": "换位判定不一致",
    "rescued": "救回",
    "broken": "改坏",
    "regressed": "改坏",
    "retained": "保持",
    "unfixed": "未修复",
}
ANGLES = tuple(radians(-90 + index * 60) for index in range(len(AXES)))


def _label(value: object) -> str:
    return "—" if value is None else escape(str(value))


def _point(angle: float, score: float) -> str:
    radius = 1.1 * score
    return f"{200 + radius * cos(angle):.2f},{151 + radius * sin(angle):.2f}"


def _recipe_attr(index: int) -> str:
    return f'data-recipe="{index}" class="tone-{index % 3}"'


def _radar(scope: str, groups: list[dict]) -> str:
    chart = [
        f'<svg viewBox="0 0 400 302" role="img" aria-labelledby="chart-{scope}">',
        f'<title id="chart-{scope}">六维雷达图，各轴共用 0–100 分刻度。缺分处断开连线。</title>',
        '<g class="chart-grid">',
    ]
    for level in (25, 50, 75, 100):
        ring = " ".join(_point(angle, level) for angle in ANGLES)
        chart.append(f'<polygon points="{ring}"/>')
    for angle in ANGLES:
        x, y = _point(angle, 100).split(",")
        chart.append(f'<line x1="200" y1="151" x2="{x}" y2="{y}"/>')
    chart.append("</g>")
    for index, group in enumerate(groups):
        scores = [group["axes"].get(axis, {}).get("score") for axis in AXES]
        points = [
            _point(angle, score) if score is not None else None
            for angle, score in zip(ANGLES, scores, strict=True)
        ]
        chart.append(f"<g {_recipe_attr(index)}>")
        if all(point is not None for point in points):
            shape = " ".join(point for point in points if point is not None)
            chart.append(f'<polygon class="series area" points="{shape}"/>')
        else:
            for start, end in zip(points, points[1:] + points[:1], strict=True):
                if start is not None and end is not None:
                    chart.append(f'<polyline class="series" points="{start} {end}"/>')
        for point in points:
            if point is not None:
                x, y = point.split(",")
                chart.append(f'<circle class="point" cx="{x}" cy="{y}" r="3.7"/>')
        chart.append("</g>")

    chart.append('<g class="chart-ticks">')
    for level in (0, 25, 50, 75, 100):
        chart.append(f'<text x="208" y="{155 - 1.1 * level:g}">{level}</text>')
    chart.append('</g><g class="chart-labels">')
    labels = (
        (200, 22, "middle"),
        (304, 88, "start"),
        (304, 223, "start"),
        (200, 289, "middle"),
        (96, 223, "end"),
        (96, 88, "end"),
    )
    for (x, y, anchor), axis in zip(labels, AXES.values(), strict=True):
        chart.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}">{axis}</text>')
    chart.append("</g></svg>")
    return "".join(chart)


def _scores(recipes: list[dict], weights: dict, groups: list[dict]) -> str:
    cells = ['<table><thead><tr><th scope="col">维度</th>']
    cells.extend(
        f'<th scope="col" {_recipe_attr(index)}><span class="swatch"></span>'
        f"{_label(recipe['id'])}</th>"
        for index, recipe in enumerate(recipes)
    )
    cells.append('</tr></thead><tbody><tr class="total"><th scope="row">试算总分</th>')
    cells.extend(
        f"<td {_recipe_attr(index)}>{_label(group['total'])}</td>"
        for index, group in enumerate(groups)
    )
    cells.append("</tr>")
    for axis, title in AXES.items():
        weight = _label(weights[axis])
        cells.append(f'<tr><th scope="row">{title}<small>权重 {weight}%</small></th>')
        for index, group in enumerate(groups):
            counts = group["axes"].get(axis)
            metric = "—"
            if counts is not None:
                score = _label(counts["score"])
                coverage = f"{_label(counts['resolved'])} / {_label(counts['planned'])}"
                metric = f"{score}<small>{coverage}</small>"
            cells.append(f"<td {_recipe_attr(index)}>{metric}</td>")
        cells.append("</tr>")
    cells.append("</tbody></table>")
    return "".join(cells)


def _repair(recipes: list[dict], groups: list[dict]) -> str:
    cards = []
    for index, (recipe, group) in enumerate(zip(recipes, groups, strict=True)):
        counts = group["repair"]
        rescued = f"{counts['rescued']} / {counts['broken']}" if counts["broken"] else "—"
        regressed = f"{counts['regressed']} / {counts['valid']}" if counts["valid"] else "—"
        fields = (
            f"<div><dt>自查救回 / 原不合格</dt><dd>{_label(rescued)}</dd></div>"
            f"<div><dt>自查改坏 / 原合格</dt><dd>{_label(regressed)}</dd></div>"
        )
        fixed = counts["fixed"]
        counts = {
            **counts,
            "fixed": f"{counts['fixed_passed']} / {fixed}" if fixed else "—",
        }
        fields += "".join(
            f"<div><dt>{title}</dt><dd>{_label(counts[key])}</dd></div>"
            for key, title in REPAIR_COUNTS.items()
        )
        cards.append(
            f'<article {_recipe_attr(index)}><h3><span class="swatch"></span>'
            f"{_label(recipe['id'])}</h3><dl>{fields}</dl></article>"
        )
    return '<div class="repair-grid">' + "".join(cards) + "</div>"


def _evidence(recipes: list[dict], direction: str | None, text_type: str | None) -> str:
    groups = []
    for index, recipe in enumerate(recipes):
        evidence = [
            row
            for row in recipe["evidence"]
            if (direction is None or row["direction"] == direction)
            and (text_type is None or row.get("text_type") == text_type)
        ]
        rows = []
        for row in evidence:
            direction_label = _label(DIRECTIONS.get(row["direction"], row["direction"]))
            axis = _label(AXES.get(row["axis"], row["axis"]))
            outcome = _label(OUTCOMES.get(row["outcome"], row["outcome"]))
            whitespace = '<span class="badge">仅空白</span>' if row.get("whitespace_only") else ""
            evidence_type = row.get("text_type")
            qualifier = f" · {_label(evidence_type)}" if evidence_type is not None else ""
            votes = ""
            if "ab" in row and "ba" in row:
                votes = f"<small>AB {_label(row['ab'])} · BA {_label(row['ba'])}</small>"
            rows.append(
                f"<li><div><code>{_label(row['id'])}</code>"
                f"<small>{direction_label} · {axis}{qualifier}</small></div>"
                f"<div><small>题族 / 来源</small>{_label(row['family'])}"
                f"<small>{_label(row['source'])}</small></div>"
                f"<div><small>结果 / 计分</small>{outcome} · {_label(row['points'])}"
                f"{whitespace}{votes}<small>{_label(row.get('reason', ''))}</small></div></li>"
            )
        body = (
            '<ul class="evidence-list">' + "".join(rows) + "</ul>"
            if rows
            else '<p class="empty-evidence">此范围暂无逐条证据。</p>'
        )
        groups.append(
            f'<details {_recipe_attr(index)}><summary><span class="swatch"></span>'
            f"{_label(recipe['id'])} <small>{len(evidence)} 条</small></summary>{body}</details>"
        )
    return "".join(groups)


def _panel(report: dict, scope: str, direction: str | None, text_type: str | None) -> str:
    recipes = report["recipes"]
    slices = [
        recipe if text_type is None else recipe["by_text_type"][text_type] for recipe in recipes
    ]
    groups = [
        result["overall"] if direction is None else result["directions"][direction]
        for result in slices
    ]
    hidden = "" if scope == "0" else " hidden"
    return (
        f'<div data-scope="{scope}"{hidden}>'
        '<p class="empty-selection" hidden>勾选至少一个配方即可查看对照。</p>'
        '<div class="comparison" data-content>'
        '<section class="radar"><h2>六维轮廓</h2>'
        f"{_radar(scope, groups)}</section>"
        '<section class="scores"><h2>分数与覆盖</h2>'
        '<p class="note">分数下方为已判定数 / 计划数。缺项用 — 标出，六维证据齐全后才计算总分。</p>'
        f"{_scores(recipes, report['weights'], groups)}</section></div>"
        '<section class="repair" data-content><h2>修复后，哪些稿件通过了验收？</h2>'
        '<p class="note">只统计前后都有判据的稿件。没有对应初稿时，比例显示为 —。</p>'
        f"{_repair(recipes, groups)}</section>"
        '<section class="evidence" data-content><h2>逐条证据</h2>'
        f"{_evidence(recipes, direction, text_type)}</section></div>"
    )


def _options(labels: list[str]) -> str:
    return "".join(
        f'<option value="{index}">{_label(label)}</option>' for index, label in enumerate(labels)
    )


def render_six_axis_html(report: dict) -> str:
    """Render existing scores and allowed evidence fields as a standalone page."""
    directions = report["directions"]
    text_types = report.get("text_types", [])
    direction_labels = [DIRECTIONS.get(direction, direction) for direction in directions]
    options = _options(["全部方向", *direction_labels])
    type_filter = ""
    if text_types:
        type_filter = (
            '<label class="filter-field">文本类型<select id="text-type">'
            f"{_options(['全部类型', *text_types])}</select></label>"
        )
    panels = "".join(
        _panel(
            report,
            f"{direction_index}-{type_index}" if type_index else str(direction_index),
            direction,
            text_type,
        )
        for type_index, text_type in enumerate([None, *text_types])
        for direction_index, direction in enumerate([None, *directions])
    )
    toggles = "".join(
        f'<label class="tone-{index % 3}"><input type="checkbox" value="{index}" checked>'
        f'<span class="swatch"></span>{_label(recipe["id"])}</label>'
        for index, recipe in enumerate(report["recipes"])
    )
    script_hash = b64encode(sha256(_SCRIPT.encode("utf-8")).digest()).decode("ascii")
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy"
  content="default-src 'none'; style-src 'unsafe-inline'; script-src 'sha256-{script_hash}';
  base-uri 'none'; form-action 'none'">
<title>翻译质量六维试算 · Aventine</title>
<style>{_STYLE}</style>
</head>
<body>
<main>
<header>
  <p class="brand">Aventine <span>评测预览</span></p>
  <h1>翻译质量六维试算</h1>
  <p class="lead">同一维度先按题族平均，再按翻译方向等权汇总。权重仅供试算。</p>
  <dl class="metadata">
    <div><dt>题集</dt><dd>{_label(report["dataset_id"])}</dd></div>
    <div><dt>口径</dt><dd>{_label(report["protocol"])}</dd></div>
    <div><dt>锚点</dt><dd>{_label(report["anchor_id"])}</dd></div>
  </dl>
</header>
<div id="filters" hidden>
  <label class="filter-field">语言方向<select id="direction">{options}</select></label>
  {type_filter}
  <fieldset><legend>配方</legend><div class="choices">{toggles}</div></fieldset>
</div>
{panels}
</main>
<script>{_SCRIPT}</script>
</body>
</html>
"""


_STYLE = """
:root {
  color-scheme: light dark;
  --paper: #fbf7ee;
  --surface: #fffcf5;
  --ink: #27261f;
  --muted: #625c4d;
  --rule: #d7cdb9;
  --gold: #805413;
  --series-0: #96651b;
  --series-1: #1d7269;
  --series-2: #7d4b73;
  font: 16px/1.55 "Microsoft YaHei", "PingFang SC", system-ui, sans-serif;
}
@media (prefers-color-scheme: dark) {
  :root {
    --paper: #1e1c18;
    --surface: #27231d;
    --ink: #f4ebd8;
    --muted: #cabda3;
    --rule: #554b3b;
    --gold: #e8be77;
    --series-0: #e8be77;
    --series-1: #73c7b9;
    --series-2: #e2a4cf;
  }
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body { margin: 0; color: var(--ink); background: var(--paper); }
:focus-visible { outline: 2px solid var(--gold); outline-offset: 4px; }
main { max-width: 1140px; margin: auto; padding: 34px clamp(14px, 4vw, 48px) 60px; }
header { border-top: 2px solid var(--ink); padding: 16px 0 23px; }
.brand { color: var(--gold); font: bold 1.15rem Georgia, serif; margin: 0; }
.brand span { border-left: 1px solid var(--rule); padding-left: 10px; margin-left: 5px;
  font: 600 .75rem/1.4 system-ui, sans-serif; }
h1 { font: 650 clamp(1.8rem, 5vw, 3.2rem)/1.18 Georgia, "Songti SC", SimSun, serif;
  letter-spacing: -.025em; margin: 12px 0 8px; }
h2 { font-size: 1.05rem; margin: 0 0 7px; }
h3 { font-size: .85rem; overflow-wrap: anywhere; margin: 0 0 10px; }
.lead { margin: 0; color: var(--muted); }
.metadata { display: flex; flex-wrap: wrap; gap: 4px 20px; font-size: .78rem; margin: 12px 0 0; }
.metadata div { display: flex; gap: 7px; min-width: 0; }
.metadata dt { color: var(--muted); white-space: nowrap; }
.metadata dd { margin: 0; overflow-wrap: anywhere; }
#filters { display: flex; flex-wrap: wrap; align-items: start; gap: 10px 22px;
  border-block: 1px solid var(--rule); padding: 12px 0 13px; margin-bottom: 20px; }
.filter-field, legend { color: var(--muted); font-size: .76rem; font-weight: 600; }
.filter-field { min-width: 0; max-width: 100%; }
select { display: block; min-height: 40px; margin-top: 3px; max-width: 100%;
  border: 1px solid var(--rule); border-radius: 4px; padding: 4px 8px; background: var(--surface);
  color: var(--ink); font: inherit; font-size: .9rem; }
fieldset { min-inline-size: 0; padding: 0; margin: 0; border: 0; }
legend { padding: 0; }
.choices { display: flex; flex-wrap: wrap; gap: 5px 8px; margin-top: 3px; }
.choices label { display: flex; align-items: center; min-height: 40px; gap: 7px;
  border: 1px solid var(--rule); border-radius: 4px; padding: 4px 8px;
  overflow-wrap: anywhere; background: var(--surface); font-size: .85rem; cursor: pointer; }
.choices input { accent-color: var(--series); margin: 0; }
.tone-0 { --series: var(--series-0); --dash: none; }
.tone-1 { --series: var(--series-1); --dash: 7 3; }
.tone-2 { --series: var(--series-2); --dash: 2 3; }
.swatch { display: inline-block; width: 11px; height: 5px; border-radius: 1px;
  background: var(--series); margin-inline-end: 5px; vertical-align: .2em; flex-shrink: 0; }
.choices .swatch { margin: 0; }
.comparison { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.04fr);
  gap: clamp(14px, 3vw, 36px); padding: 18px clamp(10px, 2vw, 24px);
  background: var(--surface); border-block: 1px solid var(--rule); }
.radar svg { display: block; width: min(100%, 440px); margin-inline: auto; }
.chart-grid { fill: none; stroke: var(--rule); stroke-width: 1; }
.series { fill: none; stroke: var(--series); stroke-width: 2.3; stroke-dasharray: var(--dash); }
.area { fill: var(--series); fill-opacity: .11; }
.point { fill: var(--series); stroke: var(--surface); stroke-width: 1.3; }
.chart-labels { fill: var(--ink); font-size: 15px; }
.chart-ticks { fill: var(--muted); font-size: 11px; paint-order: stroke;
  stroke: var(--surface); stroke-width: 3; }
.note, .empty-selection, .empty-evidence, small { color: var(--muted); }
.note { font-size: .78rem; margin: 0 0 8px; }
table { border-collapse: collapse; width: 100%; table-layout: fixed; }
th, td { border-bottom: 1px solid var(--rule); padding: 5px 4px; overflow-wrap: anywhere; }
th { font-size: .83rem; text-align: start; font-weight: 630; }
thead th:first-child { width: 28%; }
thead th:not(:first-child), td { text-align: center; }
td { font-size: .95rem; font-variant-numeric: tabular-nums; }
td small, th small { display: block; font-size: .7rem; font-weight: 400; }
.total { color: var(--gold); }
.total td { font-weight: 700; }
.repair, .evidence { margin-top: 24px; }
.repair-grid { display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 228px), 1fr));
  gap: 8px 22px; }
.repair article { border-top: 1px solid var(--rule); padding: 10px 0; }
.repair dl { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr));
  margin: 0; gap: 8px; }
.repair dl div { grid-column: span 2; }
.repair dl div:nth-child(-n+2) { grid-column: span 3; }
.repair dt { font-size: .74rem; color: var(--muted); }
.repair dd { margin: 0; font-variant-numeric: tabular-nums; }
details { border-top: 1px solid var(--rule); }
details:last-child { border-bottom: 1px solid var(--rule); }
summary { padding: 10px 4px; cursor: pointer; overflow-wrap: anywhere; }
summary small { margin-inline-start: 4px; }
.evidence-list { list-style: none; margin: 0 0 10px; padding: 0; }
.evidence-list li { display: grid; grid-template-columns: minmax(0, 1.35fr) 1fr 1fr;
  gap: 6px 10px; padding: 7px 10px; font-size: .8rem; overflow-wrap: anywhere; }
.evidence-list li:nth-child(odd) { background: var(--surface); }
.evidence-list small { display: block; }
.badge { display: inline-block; color: var(--gold); margin-inline-start: 6px; }
@media (max-width: 760px) {
  main { padding-top: 20px; }
  .comparison { grid-template-columns: minmax(0, 1fr); }
  .scores { border-top: 1px solid var(--rule); padding-top: 12px; }
}
@media (max-width: 380px) {
  .evidence-list li { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); }
  .evidence-list li div:first-child { grid-column: 1 / -1; }
}
"""


_SCRIPT = """
const filters = document.querySelector('#filters');
const direction = document.querySelector('#direction');
const textType = document.querySelector('#text-type');
const recipes = [...filters.querySelectorAll('input[type="checkbox"]')];
const panels = [...document.querySelectorAll('[data-scope]')];

function update() {
  const visible = new Set(recipes.filter(input => input.checked).map(input => input.value));
  const scope = textType && textType.value !== '0'
    ? direction.value + '-' + textType.value
    : direction.value;
  for (const panel of panels) {
    panel.hidden = panel.dataset.scope !== scope;
    for (const item of panel.querySelectorAll('[data-recipe]')) {
      item.toggleAttribute('hidden', !visible.has(item.dataset.recipe));
    }
    for (const content of panel.querySelectorAll('[data-content]')) {
      content.hidden = visible.size === 0;
    }
    panel.querySelector('.empty-selection').hidden = visible.size > 0;
  }
}

filters.addEventListener('change', update);
filters.hidden = false;
update();
"""
