"""Print synthetic check records for the offline viewer. No real translation data."""

import json


def example() -> dict:
    axes = ["semantic", "style", "format", "context", "terminology", "repair"]
    recipes = [{"id": name, "evidence": []} for name in ("示例甲", "示例乙", "示例丙")]
    checks = []
    directions = ["en->zh-CN", "zh-CN->en"]
    for d, direction in enumerate(directions):
        for a, axis in enumerate(axes):
            for i in range(4):
                key = f"sample-{d}-{axis}-{i}"
                check = {
                    "id": key,
                    "direction": direction,
                    "axis": axis,
                    "requirement": axis,
                    "case_id": f"sample-{d}-{i}",
                    "family": f"group-{i // 2 + 1}",
                    "text_type": "历史事件与外交" if i < 2 else "角色对白",
                }
                if axis == "repair":
                    check["mode"] = "fixed" if i == 0 else "self_check"
                checks.append(check)
                for j, recipe in enumerate(recipes):
                    if j == 2 and axis == "terminology" and d == 1:
                        continue
                    record = {"id": key, "source": f"synthetic/{j}/{key}"}
                    success = (a * 2 + j + d + i) % (3 + (j + a) % 3) != 0
                    if axis == "style":
                        ab, ba = ("a", "b") if success else ("b", "a")
                        if i == j:
                            ab = ba = "tie"
                        record.update(anchor_id="示例锚稿", ab=ab, ba=ba)
                    elif axis == "repair":
                        record.update(
                            draft_id=key if i == 0 else f"{key}-{j}",
                            before=i > 1,
                            after=success,
                            change="whitespace" if i == 3 else "other",
                        )
                    else:
                        record.update(outcome="pass" if success else "fail")
                    recipe["evidence"].append(record)
    return {
        "schema_version": 1,
        "protocol": "aventine-six-axis-input-v1",
        "dataset_id": "合成示例 · 不含真实模型成绩",
        "anchor_id": "示例锚稿",
        "checks": checks,
        "directions": directions,
        "recipes": recipes,
    }


if __name__ == "__main__":
    print(json.dumps(example(), indent=2))
