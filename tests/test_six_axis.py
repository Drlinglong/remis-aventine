import json
from copy import deepcopy

import pytest

from remis_aventine.cli import main
from remis_aventine.six_axis import INPUT_PROTOCOL, WEIGHTS, SixAxisError, score_six_axis
from remis_aventine.six_axis_openai import OpenAIJudge, OpenAIJudgeError
from remis_aventine.six_axis_run import run_six_axis_jobs, score_bundle


def sample():
    checks, evidence = [], []
    for axis in WEIGHTS:
        check = dict(
            id=axis,
            family="synthetic",
            axis=axis,
            requirement=axis,
            case_id="example",
            direction="en->zh-CN",
            text_type="dialogue",
        )
        record = dict(id=axis, source="synthetic check")
        if axis == "style":
            record.update(anchor_id="anchor", ab="a", ba="b")
        elif axis == "repair":
            check.update(mode="fixed")
            record.update(draft_id="fixed", before=False, after=True, change="other")
        else:
            record.update(outcome="pass")
        checks.append(check)
        evidence.append(record)
    return dict(
        schema_version=1,
        protocol=INPUT_PROTOCOL,
        dataset_id="synthetic",
        directions=["en->zh-CN"],
        anchor_id="anchor",
        checks=checks,
        recipes=[dict(id="candidate", evidence=evidence)],
    )


def profile(manifest):
    return score_six_axis(manifest)["recipes"][0]["overall"]


def test_scoring_keeps_style_separate_from_format_and_uses_declared_weights():
    data = sample()
    records = data["recipes"][0]["evidence"]
    assert profile(data)["total"] == 100
    records[2]["outcome"] = "fail"
    assert profile(data)["total"] == 80
    assert profile(data)["axes"]["style"]["score"] == 100
    records[1].update(ab="tie", ba="tie")
    assert profile(data)["total"] == 70
    records[1].update(ab="neither", ba="neither")
    assert profile(data)["total"] == 60
    records[1].update(ab="b", ba="a")
    assert profile(data)["axes"]["style"]["outcomes"] == {"loss": 1}
    records[1]["ab"] = "a"
    assert profile(data)["axes"]["style"]["outcomes"] == {"position_inconsistent": 1}
    records[1]["ab"] = "uncertain"
    assert profile(data)["axes"]["style"]["outcomes"] == {"unresolved": 1}
    assert profile(data)["total"] is None


def test_directions_equal_weight_and_type_filters_recompute_on_their_own_scope():
    data = sample()
    data["directions"].append("zh-CN->en")
    records = data["recipes"][0]["evidence"]
    for check, row in zip(list(data["checks"]), list(records), strict=True):
        key = check["id"] + "-reverse"
        data["checks"].append(dict(check, id=key, direction="zh-CN->en", text_type="history"))
        records.append(dict(row, id=key))
    data["checks"].append(dict(data["checks"][0], id="extra", case_id="second"))
    records.append(dict(records[0], id="extra"))
    records[6]["outcome"] = "fail"
    report = score_six_axis(data)
    recipe = report["recipes"][0]
    assert report["text_types"] == ["dialogue", "history"]
    assert recipe["directions"]["zh-CN->en"]["total"] == 75
    assert recipe["overall"]["total"] == 87.5
    assert recipe["overall"]["axes"]["semantic"]["score"] == 50
    by_type = recipe["by_text_type"]["dialogue"]
    assert by_type["overall"]["total"] is None
    assert by_type["directions"]["en->zh-CN"]["total"] == 100
    assert by_type["directions"]["zh-CN->en"]["axes"]["semantic"]["score"] is None
    records.pop()
    partial = profile(data)
    assert partial["axes"]["semantic"]["resolved"] == 2
    assert partial["axes"]["semantic"]["planned"] == 3
    assert partial["total"] is None
    records[0].update(outcome="unresolved", reason="judge_failed")
    assert profile(data)["axes"]["semantic"]["score"] is None


def test_many_requirements_on_one_family_do_not_dominate_a_shorter_family():
    data = sample()
    checks = data["checks"]
    records = data["recipes"][0]["evidence"]
    checks.append(dict(checks[0], id="extra", requirement="second clause"))
    records.append(dict(records[0], id="extra"))
    checks.append(dict(checks[0], id="short", case_id="other", family="second"))
    records.append(dict(records[0], id="short", outcome="fail"))
    assert profile(data)["axes"]["semantic"]["score"] == 50
    assert profile(data)["total"] == 87.5
    checks[-2]["family"] = "split"
    with pytest.raises(SixAxisError, match="family"):
        profile(data)


def test_repair_scores_final_acceptance_and_reports_rescue_and_regression_separately():
    data = sample()
    for index, (before, after, change) in enumerate(
        [(True, False, "other"), (True, True, "whitespace"), (False, False, "unchanged")]
    ):
        key = f"self-{index}"
        data["checks"].append(dict(data["checks"][-1], id=key, case_id=key, mode="self_check"))
        data["recipes"][0]["evidence"].append(
            dict(
                id=key, source="synthetic", draft_id=key, before=before, after=after, change=change
            )
        )
    group = profile(data)
    assert group["total"] == 95
    assert group["repair"] == dict(
        rescued=0,
        broken=1,
        regressed=1,
        valid=2,
        whitespace_only=1,
        fixed=1,
        fixed_passed=1,
        self_check=3,
    )
    assert group["axes"]["repair"]["score"] == 50
    data["recipes"][0]["evidence"][-1]["after"] = True
    with pytest.raises(SixAxisError, match="unchanged"):
        profile(data)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d, c, r: d.update(schema_version=2), "Invalid"),
        (lambda d, c, r: d.update(anchor_id="candidate"), "anchor"),
        (lambda d, c, r: c[1].update(direction="en->fr"), "directions"),
        (lambda d, c, r: c[2].update(text_type="other"), "text type"),
        (lambda d, c, r: c[2].update(requirement="semantic"), "twice"),
        (lambda d, c, r: c.append(c[0]), "Duplicate"),
        (lambda d, c, r: r.append(r[0]), "Duplicate"),
        (lambda d, c, r: r[0].update(id="outside"), "outside"),
        (lambda d, c, r: r[1].update(anchor_id="impostor"), "anchor"),
        (lambda d, c, r: r[-1].update(before=True), "fixed repair"),
        (lambda d, c, r: r[1].update(outcome="pass"), "Invalid"),
        (lambda d, c, r: r[3].update(credit=1), "Invalid"),
        (lambda d, c, r: r[0].update(outcome="unresolved"), "Invalid"),
        (lambda d, c, r: r.__setitem__(5, dict(id="repair", source="x", outcome="pass")), "paired"),
        (lambda d, c, r: r.__setitem__(0, dict(r[1], id="semantic")), "binary"),
    ],
)
def test_rejects_mislabelled_or_duplicate_evidence(change, message):
    data = sample()
    change(data, data["checks"], data["recipes"][0]["evidence"])
    with pytest.raises(SixAxisError, match=message):
        profile(data)


def test_plans_pin_the_draft_and_require_consistent_tags():
    data = sample()
    other = deepcopy(data["recipes"][0])
    other["id"] = "other"
    data["recipes"].append(other)
    other["evidence"][-1]["draft_id"] = "different"
    with pytest.raises(SixAxisError, match="same fixed draft"):
        profile(data)
    data["checks"][0].update(case_id="other")
    del data["checks"][0]["text_type"]
    with pytest.raises(SixAxisError, match="throughout"):
        profile(data)
    for check in data["checks"]:
        check.pop("text_type", None)
    other["evidence"].clear()
    assert score_six_axis(data)["text_types"] == []


def bundle():
    manifest = sample()
    del manifest["recipes"][0]["evidence"][:2]
    jobs = []
    for order, payload in [
        ("single", dict(candidate=["one"])),
        ("ab", dict(candidate_a=["one"], candidate_b=["two"])),
        ("ba", dict(candidate_a=["two"], candidate_b=["one"])),
    ]:
        axis = "semantic" if order == "single" else "style"
        jobs.append(
            dict(
                axis=axis,
                recipe_id="candidate",
                check_id=axis,
                order=order,
                input=dict(
                    source_language="en", target_language="zh-CN", source=["text"], **payload
                ),
            )
        )
    return {"manifest": manifest, "jobs": jobs}


class LocalJudge:
    configuration = {"model": "synthetic", "prompt_revision": "synthetic-v1"}

    def __init__(self):
        self.calls = []
        self.fail = False

    def check_credentials(self):
        pass

    def __call__(self, job):
        self.calls.append(job["order"])
        if self.fail:
            raise OpenAIJudgeError("synthetic failure")
        return dict(
            verdict={"single": "pass", "ab": "a", "ba": "b"}[job["order"]],
            input_tokens=10,
            output_tokens=5,
            model="synthetic",
        )


def aligned():
    return {
        "manifest": bundle()["manifest"],
        "drafts": [
            dict(
                case_id="example",
                direction="en->zh-CN",
                source=["text"],
                translations={"candidate": ["one"], "anchor": ["two"]},
            )
        ],
    }


def test_drafts_expand_to_the_same_plan_and_skip_only_missing_evidence(tmp_path):
    data = aligned()
    run, judge = tmp_path / "run", LocalJudge()
    assert run_six_axis_jobs(data, run, judge) == run_six_axis_jobs(bundle(), run, judge)
    data["manifest"]["recipes"][0]["evidence"][0]["outcome"] = "fail"
    data["drafts"][0]["context"] = ["narration"]
    before = deepcopy(data)
    run_six_axis_jobs(data, run, judge, execute=True, max_calls=3)
    assert judge.calls == ["single", "ab", "ba"]
    assert score_bundle(data, run)["recipes"][0]["overall"]["total"] == 80
    assert data == before
    del data["drafts"][0]["translations"]["anchor"]
    assert run_six_axis_jobs(data, tmp_path / "new", judge)["requests"] == {"semantic": 1}
    assert score_bundle(data)["recipes"][0]["evidence"][1]["reason"] == "no_anchor"
    data["drafts"].clear()
    assert score_bundle(data)["recipes"][0]["evidence"][0]["reason"] == "no_candidate"


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d, t: d.update(drafts={}),
        lambda d, t: d["drafts"].append(t),
        lambda d, t: t.update(case_id=[]),
        lambda d, t: t.update(other=True),
        lambda d, t: t["translations"].update(impostor=["surprise"]),
        lambda d, t: d["manifest"]["checks"].append(
            dict(d["manifest"]["checks"][0], id="again", requirement="duplicate vote")
        ),
    ],
)
def test_rejects_invalid_draft_plans_before_dispatch(tmp_path, mutate):
    data = aligned()
    mutate(data, data["drafts"][0])
    judge = LocalJudge()
    with pytest.raises(SixAxisError):
        run_six_axis_jobs(data, tmp_path / "run", judge, execute=True, max_calls=3)
    assert not judge.calls


def test_preview_and_lifetime_limit_then_resume_without_rebilling(tmp_path):
    judge = LocalJudge()
    data = bundle()
    before = deepcopy(data)
    run = tmp_path / "run"
    assert run_six_axis_jobs(data, run, judge)["planned"] == 3
    assert not run.exists() and not judge.calls
    assert score_bundle(data)["recipes"][0]["overall"]["total"] is None
    with pytest.raises(SixAxisError, match="max-calls"):
        run_six_axis_jobs(data, run, judge, execute=True)
    first = run_six_axis_jobs(data, run, judge, execute=True, max_calls=2)
    assert first["completed"] == 2
    partial = score_bundle(data, run)
    assert partial["recipes"][0]["evidence"][1]["reason"] == "not_submitted"
    full = run_six_axis_jobs(data, run, judge, execute=True, max_calls=3)
    assert full["completed"] == 3 and full["input_tokens"] == 30
    assert score_bundle(data, run)["recipes"][0]["overall"]["total"] == 100
    assert judge.calls == ["single", "ab", "ba"]
    assert data == before
    judge.configuration = {"model": "other"}
    with pytest.raises(SixAxisError, match="different"):
        run_six_axis_jobs(data, run, judge, execute=True, max_calls=4)
    first_path = run / "call-000000.json"
    row = json.loads(first_path.read_text(encoding="utf-8"))
    row["verdict"] = "uncertain"
    first_path.write_text(json.dumps(row), encoding="utf-8")
    assert score_bundle(data, run)["recipes"][0]["evidence"][0]["reason"] == "uncertain"
    row["verdict"] = "tie"
    first_path.write_text(json.dumps(row), encoding="utf-8")
    with pytest.raises(SixAxisError, match="recorded verdict"):
        score_bundle(data, run)


def test_interrupted_or_failed_attempts_are_not_retried(tmp_path):
    judge = LocalJudge()
    judge.fail = True
    data = bundle()
    run = tmp_path / "run"
    with pytest.raises(SixAxisError, match="No automatic retry"):
        run_six_axis_jobs(data, run, judge, execute=True, max_calls=3)
    assert score_bundle(data, run)["recipes"][0]["evidence"][0]["reason"] == "judge_failed"
    with pytest.raises(SixAxisError, match="interrupted"):
        run_six_axis_jobs(data, run, judge, execute=True, max_calls=3)
    assert judge.calls == ["single"]
    (run / "call-000000.json").write_text("{}", encoding="utf-8")
    with pytest.raises(SixAxisError, match="Invalid"):
        score_bundle(data, run)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d.update(extra=True),
        lambda d: d.update(jobs=None),
        lambda d: d["jobs"].pop(),
        lambda d: d["jobs"].append(d["jobs"][0]),
        lambda d: d["jobs"][0].update(recipe_id="unknown"),
        lambda d: d["jobs"][0].update(check_id="format"),
        lambda d: d["jobs"][0]["input"].update(target_language="fr"),
        lambda d: d["jobs"][1]["input"].update(source=["other"]),
        lambda d: d["jobs"][1]["input"].update(candidate_a=["wrong"]),
        lambda d: d["jobs"][2]["input"].update(candidate_a=["wrong"]),
    ],
)
def test_invalid_batches_cannot_start_paid_attempts(tmp_path, mutate):
    data = bundle()
    mutate(data)
    judge = LocalJudge()
    with pytest.raises(SixAxisError):
        run_six_axis_jobs(data, tmp_path / "run", judge, execute=True, max_calls=3)
    assert not judge.calls


def test_offline_cli_never_uses_credentials_or_overwrites_outputs(tmp_path, capsys, monkeypatch):
    def never(*args):
        raise AssertionError("Unexpected credential access or request")

    monkeypatch.setattr(OpenAIJudge, "check_credentials", never)
    monkeypatch.setattr(OpenAIJudge, "__call__", never)
    source, out, html = (tmp_path / name for name in ("in.json", "out.json", "out.html"))
    source.write_text(json.dumps(bundle()), encoding="utf-8")
    preview = [
        "judge-six-axis",
        str(source),
        str(tmp_path / "run"),
        "--model",
        "synthetic",
        "--json",
    ]
    assert main(preview) == 0
    assert json.loads(capsys.readouterr().out)["preview"] is True
    assert main([*preview, "--execute"]) == 2
    assert "max-calls" in capsys.readouterr().err
    score = ["score-six-axis", str(source), str(out), "--html", str(html), "--json"]
    assert main(score) == 0
    assert "六维" in html.read_text(encoding="utf-8")
    assert json.loads(out.read_text(encoding="utf-8"))["recipes"][0]["overall"]["total"] is None
    assert main(score) == 2
    source.write_text(json.dumps(sample()), encoding="utf-8")
    assert main(["score-six-axis", str(source), str(tmp_path / "complete.json")]) == 0
