"""Smoke tests for promes_spec.lint."""

from __future__ import annotations

from pathlib import Path

import pytest

from promes_spec.lint import lint_file, render_report


def _write(tmp: Path, name: str, content: str) -> Path:
    path = tmp / name
    path.write_text(content, encoding="utf-8")
    return path


GOOD_PROMPT = """# Demo Agent

## 1. 元信息
- agent_id: demo

## 2. 核心目标
做一件事

## 3. 核心角色
执行器

## 4. 允许工具列表

### myTool
- Context: 在 X 时调用
- Capability: 查询
- Constraint: 错误码

## 5. 上下文字段
| 字段 | 类型 |
| --- | --- |
| catalogId | string |

## 6. 执行流程
第1步 ...

## 7. 输出格式
JSON

## 8. 异常终止

| 触发步骤 | failReason 取值 |
| --- | --- |
| 第1步 | MISSING_REQUIRED_CONTEXT |
"""


BAD_PROMPT_FAILREASON_CONCAT = """# Bad Agent
## 8. 异常终止
| 触发步骤 | failReason 取值 |
| --- | --- |
| 第1步 | A 或 B 或 C |

"failReason": "MISSING_REQUIRED_CONTEXT 或 TOOL_FAILED"
"""


BAD_PROMPT_FAILEDED = """# Typo Agent
## 1. 元信息
status: FAILEDED
"""


BAD_PROMPT_NO_3C = """# Half Agent

## 4. 允许工具列表

### myTool
入参 catalogId

## 8. 异常终止
| 触发步骤 | failReason 取值 |
| --- | --- |
| 第1步 | MISSING_REQUIRED_CONTEXT |
"""


def test_good_prompt_passes_required_sections(tmp_path: Path):
    f = _write(tmp_path, "good.md", GOOD_PROMPT)
    report = lint_file(f)
    # 7 of 8 required sections should be found; failReason word appears in section 8
    section_errors = [x for x in report.findings if x.rule == "R001-required-section"]
    assert section_errors == [], "all required sections should be present"


def test_failreason_concat_is_flagged(tmp_path: Path):
    f = _write(tmp_path, "bad.md", BAD_PROMPT_FAILREASON_CONCAT)
    report = lint_file(f)
    rules = {x.rule for x in report.findings}
    assert "R005-failreason-concat" in rules


def test_typo_failed_is_flagged(tmp_path: Path):
    f = _write(tmp_path, "typo.md", BAD_PROMPT_FAILEDED)
    report = lint_file(f)
    rules = {x.rule for x in report.findings}
    assert "R008-typo-FAILEDED" in rules


def test_3c_missing_is_flagged(tmp_path: Path):
    f = _write(tmp_path, "no3c.md", BAD_PROMPT_NO_3C)
    report = lint_file(f)
    rules = [x.rule for x in report.findings]
    assert "R004-3c-tool" in rules


def test_render_report_has_summary(tmp_path: Path):
    f = _write(tmp_path, "good.md", GOOD_PROMPT)
    report = lint_file(f)
    text = render_report(report)
    assert "Summary" in text
