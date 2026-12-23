"""Tests for promes_spec.status state-machine reporter.

Each test builds a fresh workspace under tmp_path with exactly the artefacts
needed to trigger a specific stage, then asserts compute_status() returns
the expected `stage` and `next_action.skill`.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from promes_spec.status import compute_status


GOOD_PROMPT = """# Demo Agent

## 1. 元信息
- agent_id: demo
- owner: tester
- created_at: 2026-01-01

## 2. 核心目标（30 字以内主线）
听用户问 → 查目录 → 回复

## 3. 核心角色
执行器，按规约处理用户问题，保守、可解释

## 4. 允许工具列表

### myTool
- Context: 在 X 时调用
- Capability: 查询书目
- Constraint: 失败抛 MISSING_REQUIRED_CONTEXT

## 5. 上下文字段
| 字段 | 类型 |
| --- | --- |
| catalogId | string |

## 6. 执行流程
第1步 接收输入 → 第2步 查工具 → 第3步 出答案

## 7. 输出格式
JSON 字符串，含 status / answer / failReason

## 8. 异常终止
| 触发步骤 | failReason 取值 |
| --- | --- |
| 第1步 | MISSING_REQUIRED_CONTEXT |
"""

SKELETON_PROMPT = """# Demo Agent
## 1. 元信息
TODO
## 2. 核心目标
TODO
## 3. 核心角色
TODO
## 4. 允许工具列表
TODO
## 5. 上下文字段
TODO
## 6. 执行流程
TODO
## 7. 输出格式
TODO
## 8. 异常终止
TODO
"""


def _scaffold(root: Path) -> None:
    for sub in ("specs", "skills", "registry", "cases", "tools"):
        (root / sub).mkdir(parents=True, exist_ok=True)


def _write_prompt(root: Path, agent_id: str, version: str, body: str) -> None:
    d = root / "registry" / "prompts" / agent_id
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{version}.md").write_text(body, encoding="utf-8")


def _write_eval(root: Path, agent_id: str, name: str, payload: dict) -> None:
    d = root / "registry" / "eval-results" / agent_id
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def _write_alias(root: Path, agent_id: str, alias: str, version: str) -> None:
    p = root / "registry" / "aliases.yaml"
    p.write_text(
        f"schema_version: 1\naliases:\n  {agent_id}:\n    {alias}: {version}\n",
        encoding="utf-8",
    )


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ----------------------------- tests --------------------------------------


def test_empty_agent_recommends_bootstrap(tmp_path: Path) -> None:
    _scaffold(tmp_path)
    r = compute_status(tmp_path, "demo")
    assert r.stage == "empty"
    assert r.next_action and r.next_action["skill"] == "/bootstrap"


def test_skeleton_only_recommends_generate(tmp_path: Path) -> None:
    _scaffold(tmp_path)
    _write_prompt(tmp_path, "demo", "v1", SKELETON_PROMPT)
    r = compute_status(tmp_path, "demo")
    assert r.stage == "has_spec"
    assert r.next_action and r.next_action["skill"] == "/generate"


def test_lint_fail_blocks_judge(tmp_path: Path) -> None:
    _scaffold(tmp_path)
    # well-filled draft with an injected R005 failReason concat (JSON form
    # that the lint rule reliably matches)
    bad = GOOD_PROMPT + (
        '\n## 9. 示例\n'
        '```json\n'
        '{"status": "fail", "failReason": "MISSING_REQUIRED_CONTEXT 或 TOOL_FAILED"}\n'
        '```\n'
    )
    _write_prompt(tmp_path, "demo", "v1", bad)
    r = compute_status(tmp_path, "demo")
    assert r.stage == "has_draft"
    assert r.next_action and "lint" in r.next_action["skill"].lower()
    assert any("lint" in b.lower() for b in r.blocked_by)


def test_lint_pass_recommends_judge(tmp_path: Path) -> None:
    _scaffold(tmp_path)
    _write_prompt(tmp_path, "demo", "v1", GOOD_PROMPT)
    r = compute_status(tmp_path, "demo")
    assert r.stage == "lint_pass"
    assert r.next_action and r.next_action["skill"] == "/judge"


def test_low_judge_score_recommends_optimize(tmp_path: Path) -> None:
    _scaffold(tmp_path)
    _write_prompt(tmp_path, "demo", "v1", GOOD_PROMPT)
    _write_eval(
        tmp_path,
        "demo",
        "v1-judge.json",
        {"quality_assessment": {"overall_score": 0.62}, "judged_at": _now_iso()},
    )
    r = compute_status(tmp_path, "demo")
    assert r.stage == "has_judge"
    assert r.next_action and r.next_action["skill"] == "/optimize"
    assert any("0.62" in b or "judge" in b.lower() for b in r.blocked_by)


def test_judge_pass_no_regression_recommends_regression(tmp_path: Path) -> None:
    _scaffold(tmp_path)
    _write_prompt(tmp_path, "demo", "v1", GOOD_PROMPT)
    _write_eval(
        tmp_path,
        "demo",
        "v1-judge.json",
        {"quality_assessment": {"overall_score": 0.92}, "judged_at": _now_iso()},
    )
    r = compute_status(tmp_path, "demo")
    assert r.stage == "judge_pass"
    assert r.next_action and r.next_action["skill"] == "/regression-test"


def test_full_pass_unpublished_recommends_publish(tmp_path: Path) -> None:
    _scaffold(tmp_path)
    _write_prompt(tmp_path, "demo", "v1", GOOD_PROMPT)
    now = _now_iso()
    _write_eval(
        tmp_path,
        "demo",
        "v1-judge.json",
        {"quality_assessment": {"overall_score": 0.92}, "judged_at": now},
    )
    _write_eval(
        tmp_path,
        "demo",
        "v1-regression.json",
        {"gate_decision": "PASS", "tested_at": now},
    )
    r = compute_status(tmp_path, "demo")
    assert r.stage == "regression_pass"
    assert r.next_action and r.next_action["skill"] == "/publish"


def test_stale_evaluation_recommends_rejudge(tmp_path: Path) -> None:
    _scaffold(tmp_path)
    _write_prompt(tmp_path, "demo", "v1", GOOD_PROMPT)
    stale = "2024-01-01T00:00:00+00:00"
    _write_eval(
        tmp_path,
        "demo",
        "v1-judge.json",
        {"quality_assessment": {"overall_score": 0.92}, "judged_at": stale},
    )
    _write_eval(
        tmp_path,
        "demo",
        "v1-regression.json",
        {"gate_decision": "PASS", "tested_at": stale},
    )
    r = compute_status(tmp_path, "demo")
    assert r.stage == "regression_pass"
    assert r.next_action and r.next_action["skill"] == "/judge"
    assert any("stale" in b.lower() for b in r.blocked_by)


def test_published_terminal_state(tmp_path: Path) -> None:
    _scaffold(tmp_path)
    _write_prompt(tmp_path, "demo", "v1", GOOD_PROMPT)
    now = _now_iso()
    _write_eval(
        tmp_path,
        "demo",
        "v1-judge.json",
        {"quality_assessment": {"overall_score": 0.92}, "judged_at": now},
    )
    _write_eval(
        tmp_path,
        "demo",
        "v1-regression.json",
        {"gate_decision": "PASS", "tested_at": now},
    )
    _write_alias(tmp_path, "demo", "production", "v1")
    r = compute_status(tmp_path, "demo")
    assert r.stage == "published"
    assert r.aliases == {"production": "v1"}
    assert r.next_action and r.next_action["skill"] == "—"


def test_latest_version_picks_highest_v_number(tmp_path: Path) -> None:
    _scaffold(tmp_path)
    _write_prompt(tmp_path, "demo", "v1", GOOD_PROMPT)
    _write_prompt(tmp_path, "demo", "v3", GOOD_PROMPT)
    _write_prompt(tmp_path, "demo", "v2", GOOD_PROMPT)
    r = compute_status(tmp_path, "demo")
    assert r.version == "v3"
