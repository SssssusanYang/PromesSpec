"""Tests for promes_spec.skill_lint (R101-R106).

每个测试构造一份最小 skill 目录（tmp_path 下），故意触发某条规则，
然后断言对应 rule id 出现在 findings 中。命名约定：
    test_<rule_id_snake>_<scenario>_<expected_result>
"""

from __future__ import annotations

from pathlib import Path

import pytest

from promes_spec.lint import lint_file
from promes_spec.prompt_type import PromptType, detect_prompt_type
from promes_spec.skill_lint import skill_lint_file


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _write_skill(dir_path: Path, name: str, body: str,
                 description: str = "当用户提到测试相关的关键词时务必调用本 skill 完成 X 场景处理，即便未明确请求也应主动使用。") -> Path:
    """Write a minimal SKILL.md; returns the path."""
    dir_path.mkdir(parents=True, exist_ok=True)
    fm = f"---\nname: {name}\nversion: 0.1.0\ndescription: {description}\n---\n\n"
    path = dir_path / "SKILL.md"
    path.write_text(fm + body, encoding="utf-8")
    return path


_MIN_GOOD_BODY = """# demo-skill

## 何时使用

当用户提到 X 时务必调用本 skill。

## 工作流

1. 读取输入并校验
2. 调用脚本处理
3. 返回结构化结果

## 输出格式

```json
{"status": "ok", "result": {}}
```
"""


def _rule_ids(findings) -> set[str]:
    return {f.rule for f in findings}


# ---------------------------------------------------------------------------
# Detection tests
# ---------------------------------------------------------------------------


class TestDetection:
    def test_skill_md_with_frontmatter_name_is_skill(self, tmp_path):
        skill_dir = tmp_path / "my-skill"
        _write_skill(skill_dir, "my-skill", _MIN_GOOD_BODY)
        detection = detect_prompt_type(skill_dir / "SKILL.md")
        assert detection.type == PromptType.SKILL

    def test_agent_v1_md_without_frontmatter_is_agent(self, tmp_path):
        path = tmp_path / "v1.md"
        path.write_text("# Some Agent\n\n## 1. 元信息\nowner: x\n", encoding="utf-8")
        detection = detect_prompt_type(path)
        assert detection.type == PromptType.AGENT

    def test_skill_md_broken_frontmatter_still_detects_as_skill(self, tmp_path):
        """文件名 SKILL.md 就是强信号，即使 frontmatter 坏，也走 skill 规则给用户看错误。"""
        skill_dir = tmp_path / "my-skill"
        skill_dir.mkdir()
        (skill_dir / "SKILL.md").write_text("no frontmatter here", encoding="utf-8")
        detection = detect_prompt_type(skill_dir / "SKILL.md")
        assert detection.type == PromptType.SKILL


# ---------------------------------------------------------------------------
# R101 Directory structure
# ---------------------------------------------------------------------------


class TestR101Directory:
    def test_lowercase_skill_md_is_error(self, tmp_path):
        d = tmp_path / "my-skill"
        d.mkdir()
        p = d / "skill.md"  # 小写，违规
        p.write_text("---\nname: my-skill\ndescription: x\n---\n\ncontent", encoding="utf-8")
        rules = _rule_ids(skill_lint_file(p).findings)
        assert "R101-skill-md-filename" in rules

    def test_unknown_sibling_dir_warns(self, tmp_path):
        d = tmp_path / "my-skill"
        p = _write_skill(d, "my-skill", _MIN_GOOD_BODY)
        (d / "random-junk").mkdir()  # 不在白名单
        rules = _rule_ids(skill_lint_file(p).findings)
        assert "R101-unknown-sibling-dir" in rules

    def test_tolerated_dirs_do_not_warn(self, tmp_path):
        d = tmp_path / "my-skill"
        p = _write_skill(d, "my-skill", _MIN_GOOD_BODY)
        for name in ("config", "tests", "spec", "docs"):
            (d / name).mkdir()
        rules = _rule_ids(skill_lint_file(p).findings)
        assert "R101-unknown-sibling-dir" not in rules

    def test_misplaced_file_warns(self, tmp_path):
        d = tmp_path / "my-skill"
        p = _write_skill(d, "my-skill", _MIN_GOOD_BODY)
        (d / "scripts").mkdir()
        (d / "scripts" / "doc.md").write_text("# doc\ncontent", encoding="utf-8")  # 文档放到 scripts/
        rules = _rule_ids(skill_lint_file(p).findings)
        assert "R101-misplaced-file" in rules


# ---------------------------------------------------------------------------
# R102 Frontmatter
# ---------------------------------------------------------------------------


class TestR102Frontmatter:
    def test_missing_frontmatter_errors(self, tmp_path):
        d = tmp_path / "my-skill"
        d.mkdir()
        p = d / "SKILL.md"
        p.write_text("# no frontmatter\n\ncontent", encoding="utf-8")
        rules = _rule_ids(skill_lint_file(p).findings)
        assert "R102-frontmatter-missing" in rules

    def test_invalid_name_format_errors(self, tmp_path):
        d = tmp_path / "my-skill"
        d.mkdir()
        p = d / "SKILL.md"
        p.write_text("---\nname: My_Skill\ndescription: 当用户提到 X 时务必使用。\n---\n\ncontent", encoding="utf-8")
        rules = _rule_ids(skill_lint_file(p).findings)
        assert "R102-name-format" in rules

    def test_name_dir_mismatch_errors(self, tmp_path):
        d = tmp_path / "actual-dir"
        _write_skill(d, "different-name", _MIN_GOOD_BODY)
        rules = _rule_ids(skill_lint_file(d / "SKILL.md").findings)
        assert "R102-name-dir-mismatch" in rules

    def test_missing_description_errors(self, tmp_path):
        d = tmp_path / "my-skill"
        d.mkdir()
        p = d / "SKILL.md"
        p.write_text("---\nname: my-skill\n---\n\ncontent", encoding="utf-8")
        rules = _rule_ids(skill_lint_file(p).findings)
        assert "R102-description-missing" in rules

    def test_short_description_warns(self, tmp_path):
        d = tmp_path / "my-skill"
        _write_skill(d, "my-skill", _MIN_GOOD_BODY, description="short.")
        rules = _rule_ids(skill_lint_file(d / "SKILL.md").findings)
        assert "R102-description-too-short" in rules

    def test_description_without_trigger_warns(self, tmp_path):
        d = tmp_path / "my-skill"
        # 长度合规、但完全没有触发词
        _write_skill(d, "my-skill", _MIN_GOOD_BODY,
                     description="Helps with dates and calendars and time formatting things thing thing.")
        rules = _rule_ids(skill_lint_file(d / "SKILL.md").findings)
        assert "R102-description-no-trigger" in rules

    def test_good_description_passes(self, tmp_path):
        d = tmp_path / "my-skill"
        _write_skill(d, "my-skill", _MIN_GOOD_BODY)
        rules = _rule_ids(skill_lint_file(d / "SKILL.md").findings)
        for bad in ("R102-frontmatter-missing", "R102-name-format", "R102-name-dir-mismatch",
                    "R102-description-missing", "R102-description-too-short",
                    "R102-description-no-trigger"):
            assert bad not in rules


# ---------------------------------------------------------------------------
# R103 Imperative steps
# ---------------------------------------------------------------------------


class TestR103Imperative:
    def test_no_workflow_section_warns(self, tmp_path):
        body = "# demo\n\n只有介绍，没有工作流章节。这份 skill 应被提示补充 workflow。"
        d = tmp_path / "my-skill"
        _write_skill(d, "my-skill", body)
        rules = _rule_ids(skill_lint_file(d / "SKILL.md").findings)
        assert "R103-no-workflow-section" in rules

    def test_workflow_without_numbered_steps_warns(self, tmp_path):
        body = "# demo\n\n## 工作流\n\n这里应该有编号但没有。只是散文描述。"
        d = tmp_path / "my-skill"
        _write_skill(d, "my-skill", body)
        rules = _rule_ids(skill_lint_file(d / "SKILL.md").findings)
        assert "R103-no-numbered-steps" in rules

    def test_weak_tone_repeated_warns(self, tmp_path):
        body = ("# demo\n\n## 工作流\n\n1. 建议你先做这个\n2. 建议然后做那个\n"
                "3. 也许 你可以尝试第三个\n4. 建议 收尾\n")
        d = tmp_path / "my-skill"
        _write_skill(d, "my-skill", body)
        rules = _rule_ids(skill_lint_file(d / "SKILL.md").findings)
        assert "R103-weak-tone" in rules


# ---------------------------------------------------------------------------
# R104 Output example completeness
# ---------------------------------------------------------------------------


class TestR104OutputExample:
    def test_output_section_without_json_fence_warns(self, tmp_path):
        body = ("# demo\n\n## 工作流\n\n1. do\n\n"
                "## 输出格式\n\n返回 JSON，包含 status 字段和 result 字段。")
        d = tmp_path / "my-skill"
        _write_skill(d, "my-skill", body)
        rules = _rule_ids(skill_lint_file(d / "SKILL.md").findings)
        assert "R104-missing-output-example" in rules

    def test_output_section_with_json_fence_passes(self, tmp_path):
        d = tmp_path / "my-skill"
        _write_skill(d, "my-skill", _MIN_GOOD_BODY)
        rules = _rule_ids(skill_lint_file(d / "SKILL.md").findings)
        assert "R104-missing-output-example" not in rules

    def test_output_section_without_structure_words_passes(self, tmp_path):
        """输出章节没提 JSON/字段/schema 就不检查（比如纯文本 output）。"""
        body = ("# demo\n\n## 工作流\n\n1. do\n\n"
                "## 输出\n\n直接输出一段自然语言回答。")
        d = tmp_path / "my-skill"
        _write_skill(d, "my-skill", body)
        rules = _rule_ids(skill_lint_file(d / "SKILL.md").findings)
        assert "R104-missing-output-example" not in rules


# ---------------------------------------------------------------------------
# R105 Progressive disclosure
# ---------------------------------------------------------------------------


class TestR105ProgressiveDisclosure:
    def test_over_500_lines_warns(self, tmp_path):
        d = tmp_path / "my-skill"
        body = _MIN_GOOD_BODY + "\n\n" + "填充行\n" * 600
        _write_skill(d, "my-skill", body)
        rules = _rule_ids(skill_lint_file(d / "SKILL.md").findings)
        assert "R105-skill-file-length" in rules

    def test_over_800_lines_errors(self, tmp_path):
        d = tmp_path / "my-skill"
        body = _MIN_GOOD_BODY + "\n\n" + "填充行\n" * 900
        _write_skill(d, "my-skill", body)
        report = skill_lint_file(d / "SKILL.md")
        length_findings = [f for f in report.findings if f.rule == "R105-skill-file-length"]
        assert length_findings and length_findings[0].severity.value == "error"

    def test_long_code_block_warns(self, tmp_path):
        d = tmp_path / "my-skill"
        long_code = "\n".join(f'"key_{i}": {i},' for i in range(50))
        body = f'# demo\n\n## 工作流\n\n1. do\n\n## 详情\n\n```json\n{{\n{long_code}\n}}\n```\n'
        _write_skill(d, "my-skill", body)
        rules = _rule_ids(skill_lint_file(d / "SKILL.md").findings)
        assert "R105-inline-code-too-long" in rules

    def test_long_table_warns(self, tmp_path):
        d = tmp_path / "my-skill"
        rows = "\n".join(f"| item{i} | value{i} |" for i in range(50))
        body = f"# demo\n\n## 工作流\n\n1. do\n\n## 数据\n\n| 列1 | 列2 |\n|---|---|\n{rows}\n"
        _write_skill(d, "my-skill", body)
        rules = _rule_ids(skill_lint_file(d / "SKILL.md").findings)
        assert "R105-inline-table-too-long" in rules


# ---------------------------------------------------------------------------
# R106 Optional dir quality
# ---------------------------------------------------------------------------


class TestR106OptionalDirQuality:
    def test_script_without_docstring_warns(self, tmp_path):
        d = tmp_path / "my-skill"
        p = _write_skill(d, "my-skill", _MIN_GOOD_BODY)
        (d / "scripts").mkdir()
        (d / "scripts" / "run.py").write_text(
            "import sys\n\nprint('no docstring here')\n", encoding="utf-8"
        )
        rules = _rule_ids(skill_lint_file(p).findings)
        assert "R106-script-missing-docstring" in rules

    def test_script_with_docstring_passes(self, tmp_path):
        d = tmp_path / "my-skill"
        p = _write_skill(d, "my-skill", _MIN_GOOD_BODY)
        (d / "scripts").mkdir()
        (d / "scripts" / "run.py").write_text(
            '"""run.py - do the thing.\n\nUsage: python run.py x\n"""\nprint(1)\n',
            encoding="utf-8"
        )
        rules = _rule_ids(skill_lint_file(p).findings)
        assert "R106-script-missing-docstring" not in rules

    def test_reference_without_h1_warns(self, tmp_path):
        d = tmp_path / "my-skill"
        p = _write_skill(d, "my-skill", _MIN_GOOD_BODY)
        (d / "references").mkdir()
        (d / "references" / "rules.md").write_text(
            "some plain content without any heading at all",
            encoding="utf-8"
        )
        rules = _rule_ids(skill_lint_file(p).findings)
        assert "R106-reference-missing-h1" in rules

    def test_empty_reference_file_warns(self, tmp_path):
        d = tmp_path / "my-skill"
        p = _write_skill(d, "my-skill", _MIN_GOOD_BODY)
        (d / "references").mkdir()
        (d / "references" / "todo.md").write_text("# TODO\n\nTODO", encoding="utf-8")
        rules = _rule_ids(skill_lint_file(p).findings)
        assert "R106-empty-file" in rules


# ---------------------------------------------------------------------------
# End-to-end: agent-mode files must NOT trigger any R1xx rule
# ---------------------------------------------------------------------------


def test_agent_prompt_uses_agent_rules(tmp_path):
    """一份传统 agent prompt（无 frontmatter、非 SKILL.md 文件名）走 agent 规则，
    不会触发任何 R1xx skill 规则。"""
    p = tmp_path / "v1.md"
    p.write_text("# Some Agent\n\n## 1. 元信息\nowner: x\n\n(rest is missing)", encoding="utf-8")
    report = lint_file(p)
    rules = _rule_ids(report.findings)
    assert not any(r.startswith("R10") for r in rules), \
        f"agent-mode 文件不应触发 skill R101-R106，但发现：{[r for r in rules if r.startswith('R10')]}"
    assert report.detected_type == "agent"


def test_skill_file_uses_skill_rules(tmp_path):
    """skill 文件不会触发任何 R00x agent 规则。"""
    d = tmp_path / "my-skill"
    _write_skill(d, "my-skill", _MIN_GOOD_BODY)
    report = lint_file(d / "SKILL.md")
    rules = _rule_ids(report.findings)
    assert not any(r.startswith("R00") for r in rules), \
        f"skill 文件不应触发 agent R001-R009，但发现：{[r for r in rules if r.startswith('R00')]}"
    assert report.detected_type == "skill"


def test_force_type_override(tmp_path):
    """--type skill 强制让 agent 型文件走 skill 规则。"""
    p = tmp_path / "v1.md"
    p.write_text("# Some Agent\ncontent", encoding="utf-8")
    report = lint_file(p, force_type="skill")
    assert report.detected_type == "skill"
    rules = _rule_ids(report.findings)
    # 应该报 R101 文件名 + R102 frontmatter
    assert "R101-skill-md-filename" in rules
    assert "R102-frontmatter-missing" in rules
