import re
from base64 import b64encode
from hashlib import sha256

from remis_aventine.six_axis_html import render_six_axis_html

AXES = ("semantic", "style", "format", "context", "terminology", "repair")


def _group(total=83.4125, *, missing=()):
    return {
        "total": total,
        "axes": {
            axis: {"score": None if axis in missing else 75.125, "planned": 3, "resolved": 2}
            for axis in AXES
        },
        "repair": {
            "rescued": 2,
            "broken": 1,
            "regressed": 1,
            "valid": 4,
            "whitespace_only": 3,
            "fixed": 2,
            "fixed_passed": 1,
            "self_check": 5,
        },
    }


def _report():
    return {
        "dataset_id": "demo",
        "protocol": "trial-v1",
        "anchor_id": "reference",
        "weights": dict(zip(AXES, (35, 15, 15, 15, 10, 10), strict=True)),
        "directions": ["zh-en", "en-zh"],
        "recipes": [
            {
                "id": "demo-a",
                "overall": _group(),
                "directions": {"zh-en": _group(), "en-zh": _group(47.125)},
                "evidence": [
                    {
                        "id": "zh-item-a",
                        "family": "demo-format",
                        "direction": "zh-en",
                        "axis": "repair",
                        "source": "demo-source",
                        "outcome": "rescued",
                        "points": 1,
                        "whitespace_only": True,
                    },
                    {
                        "id": "en-item-a",
                        "family": "demo-pair",
                        "direction": "en-zh",
                        "axis": "semantic",
                        "source": None,
                        "outcome": "unresolved",
                        "points": None,
                    },
                ],
            },
            {
                "id": "demo-b",
                "overall": _group(None, missing=("style", "repair")),
                "directions": {
                    "zh-en": _group(None, missing=("style", "repair")),
                    "en-zh": _group(0),
                },
                "evidence": [],
            },
        ],
    }


def test_preview_keeps_report_scores_coverage_and_direction_evidence():
    page = render_six_axis_html(_report())
    overall, zh, en = re.split(r'<div data-scope="[0-2]"(?: hidden)?>', page)[1:]

    assert "83.4125" in overall
    assert "75.125<small>2 / 3</small>" in overall
    assert "—<small>2 / 3</small>" in overall
    assert '<td data-recipe="1" class="tone-1">—</td>' in overall
    assert '<td data-recipe="1" class="tone-1">0</td>' in en
    assert 'option value="1">中译英' in page
    assert 'option value="2">英译中' in page
    assert 'id="text-type"' not in page
    assert "zh-item-a" in overall and "en-item-a" in overall
    assert "zh-item-a" in zh and "en-item-a" not in zh
    assert "en-item-a" in en and "zh-item-a" not in en
    assert "仅空白</dt><dd>3</dd>" in zh
    assert '<span class="badge">仅空白</span>' in zh
    assert "此范围暂无逐条证据" in zh


def test_text_type_and_direction_select_the_given_group_and_its_evidence():
    report = _report()
    report["text_types"] = ["界面", "剧情 <试验>"]
    empty = _group(None)
    empty["axes"] = {}
    for recipe in report["recipes"]:
        recipe["by_text_type"] = {
            "界面": {
                "overall": _group(61.25),
                "directions": {"zh-en": _group(52.75), "en-zh": _group(69.75)},
            },
            "剧情 <试验>": {
                "overall": _group(73.25),
                "directions": {"zh-en": _group(73.75), "en-zh": empty},
            },
        }
    evidence = report["recipes"][0]["evidence"]
    for row in evidence:
        row["text_type"] = "界面"
    evidence.append({**evidence[0], "id": "zh-story", "text_type": "剧情 <试验>"})
    page = render_six_axis_html(report)
    panels = re.split(r'<div data-scope="([\d-]+)"(?: hidden)?>', page)
    panels = dict(zip(panels[1::2], panels[2::2], strict=True))

    assert 'id="text-type"' in page
    assert 'option value="0">全部类型' in page
    assert 'option value="2">剧情 &lt;试验&gt;' in page
    assert "61.25" in panels["0-1"]
    assert "zh-item-a" in panels["0-1"] and "en-item-a" in panels["0-1"]
    assert "52.75" in panels["1-1"]
    assert "<small>2 / 3</small>" in panels["1-1"]
    assert "zh-item-a" in panels["1-1"]
    assert "en-item-a" not in panels["1-1"] and "zh-story" not in panels["1-1"]
    assert "剧情 &lt;试验&gt;" in panels["1-2"] and "zh-story" in panels["1-2"]
    assert "73.75" in panels["1-2"] and "zh-item-a" not in panels["1-2"]
    assert panels["2-2"].count('<td data-recipe="0" class="tone-0">—</td>') == 7
    assert 'class="point"' not in panels["2-2"]
    assert "此范围暂无逐条证据" in panels["2-2"]


def test_radar_breaks_missing_axes_without_filling_them():
    page = render_six_axis_html(_report())
    radar = page.split("</svg>", 1)[0]
    complete, partial = radar.split('<g data-recipe="1"')
    assert complete.count('class="point"') == 6
    assert complete.count('class="series area"') == 1
    assert partial.count('class="point"') == 4
    assert partial.count('class="series"') == 2
    assert 'class="series area"' not in partial
    assert 'cx="200.00" cy="151.00"' not in partial


def test_preview_escapes_all_report_text_and_keeps_source_as_text():
    attack = '"><img src=x onerror=alert(1)></script><script>pollute()</script>'
    report = _report()
    report["dataset_id"] = attack
    report["recipes"][0]["id"] = attack
    report["recipes"][0]["evidence"][0].update(
        {
            "id": attack,
            "source": "javascript:alert(1)",
            "outcome": attack,
            "private_raw": "never include this output",
        }
    )
    page = render_six_axis_html(report)

    assert attack not in page
    assert "&lt;img src=x onerror=alert(1)&gt;" in page
    assert "<small>javascript:alert(1)</small>" in page
    assert "never include this output" not in page
    assert page.count("<script>") == 1
    assert not re.search(r"<[a-z]+[^>]+(?:src|href)=", page)
    script = page.split("<script>", 1)[1].split("</script>", 1)[0]
    digest = b64encode(sha256(script.encode("utf-8")).digest()).decode("ascii")
    assert f"script-src 'sha256-{digest}'" in page
