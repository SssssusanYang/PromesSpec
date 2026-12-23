"""promes-spec lint <prompt_file> - static checks based on PromesSpec specs.

Implements the lint rules referenced in:
- specs/00-principles.md (Section 12 checklist)
- specs/02-3c-tool-template.md (3C tool description)
- specs/03-output-schema.md (output schema)
- specs/04-failreason-enum.md (failReason enum)
- specs/06-eval-gate-policy.md (Gate 1)
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

import click


class Severity(str, Enum):
    ERROR = "error"
    WARN = "warn"
    INFO = "info"


@dataclass
class LintFinding:
    rule: str
    severity: Severity
    line: int | None
    message: str


@dataclass
class LintReport:
    file: Path
    findings: list[LintFinding] = field(default_factory=list)
    # 检测出的 prompt 类型（"agent" | "skill"），用于 render 时提示走了哪套规则集
    detected_type: str = "agent"
    detection_reasons: list[str] = field(default_factory=list)

    @property
    def error_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == Severity.ERROR)

    @property
    def warn_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == Severity.WARN)

    @property
    def passed(self) -> bool:
        return self.error_count == 0


# ----------------------- individual lint rules -----------------------------


REQUIRED_SECTIONS = (
    "核心目标",
    "核心角色",
    "允许工具列表",
    "上下文字段",
    "执行流程",
    "输出格式",
    "异常终止",
    "failReason",
)


FAILREASON_GLOBAL_ENUM = {
    "MISSING_REQUIRED_CONTEXT",
    "INVALID_RUNTIME_MODE",
    "INVALID_INPUT",
    "NOT_FOUND",
    "TOOL_FAILED",
    "INVALID_OUTPUT",
    "TIMEOUT",
    "UNKNOWN_ERROR",
}


def _rule_required_sections(text: str, lines: list[str]) -> list[LintFinding]:
    findings: list[LintFinding] = []
    for keyword in REQUIRED_SECTIONS:
        if keyword not in text:
            findings.append(
                LintFinding(
                    rule="R001-required-section",
                    severity=Severity.ERROR,
                    line=None,
                    message=f"必填段缺失：未找到包含 '{keyword}' 的章节",
                )
            )
    return findings


def _rule_file_length(text: str, lines: list[str]) -> list[LintFinding]:
    n = len(lines)
    if n > 800:
        return [
            LintFinding(
                rule="R002-file-length",
                severity=Severity.ERROR,
                line=n,
                message=f"单文件行数 {n} 超过 800 行上限，存在上下文腐烂风险",
            )
        ]
    if n > 600:
        return [
            LintFinding(
                rule="R002-file-length",
                severity=Severity.WARN,
                line=n,
                message=f"单文件行数 {n} 接近上限 800，建议拆分或压缩",
            )
        ]
    return []


def _rule_core_goal_prefix(text: str, lines: list[str]) -> list[LintFinding]:
    """`<核心目标>` should be one of the earliest sections."""
    found_index = None
    for idx, line in enumerate(lines):
        if "核心目标" in line and line.lstrip().startswith("#"):
            found_index = idx
            break
    if found_index is None:
        return []  # caught by R001
    if found_index > 60:
        return [
            LintFinding(
                rule="R003-core-goal-prefix",
                severity=Severity.WARN,
                line=found_index + 1,
                message=f"'核心目标' 出现在第 {found_index + 1} 行，建议前置到前 60 行以内",
            )
        ]
    return []


_TOOL_HEADING_RE = re.compile(r"^###\s+([A-Za-z_][\w]*)", re.MULTILINE)


_TOOL_SECTION_ANCHOR_RE = re.compile(
    r"^##\s+.*(允许工具列表|工具列表|工具说明).*$",
    re.MULTILINE,
)


def _rule_3c_tool(text: str, lines: list[str]) -> list[LintFinding]:
    """For each `### {toolName}` heading inside a 工具列表/工具说明 section
    (bounded by the next `## ` heading), require Context/Capability/Constraint.
    """
    findings: list[LintFinding] = []
    for anchor in _TOOL_SECTION_ANCHOR_RE.finditer(text):
        section_start = anchor.end()
        # find next h2 (`## ` or `# `) heading that closes this section
        rest = text[section_start:]
        next_section_match = re.search(r"^##\s+", rest, re.MULTILINE)
        section_end = section_start + (next_section_match.start() if next_section_match else len(rest))
        region = text[section_start:section_end]

        # iterate `### tool_name` headings within this region only
        tool_headings = list(_TOOL_HEADING_RE.finditer(region))
        for idx, m in enumerate(tool_headings):
            tool_name = m.group(1)
            chunk_start = m.end()
            chunk_end = tool_headings[idx + 1].start() if idx + 1 < len(tool_headings) else len(region)
            chunk = region[chunk_start:chunk_end]
            for token in ("Context", "Capability", "Constraint"):
                if token not in chunk:
                    findings.append(
                        LintFinding(
                            rule="R004-3c-tool",
                            severity=Severity.ERROR,
                            line=None,
                            message=f"工具 '{tool_name}' 描述缺少 {token} 段（参见 specs/02-3c-tool-template.md）",
                        )
                    )
    return findings


def _rule_failreason_pattern(text: str, lines: list[str]) -> list[LintFinding]:
    findings: list[LintFinding] = []
    # detect the bad pattern: "failReason": "X 或 Y 或 Z"
    bad_pattern = re.compile(r'failReason"?\s*[:：]\s*"[^"\n]*\s或\s[^"\n]*"')
    for idx, line in enumerate(lines):
        if bad_pattern.search(line):
            findings.append(
                LintFinding(
                    rule="R005-failreason-concat",
                    severity=Severity.ERROR,
                    line=idx + 1,
                    message="failReason 不能用 'X 或 Y 或 Z' 这种字符串拼接候选枚举",
                )
            )
    # detect failReason usage but no mapping table
    if "failReason" in text:
        has_mapping = bool(re.search(
            r"触发步骤[\s\S]{0,200}failReason\s*取值",
            text,
        ))
        if not has_mapping:
            findings.append(
                LintFinding(
                    rule="R005-failreason-mapping",
                    severity=Severity.ERROR,
                    line=None,
                    message="使用了 failReason 但缺少 '步骤 -> 枚举' 映射表（参见 specs/04-failreason-enum.md）",
                )
            )
    return findings


_ENUM_TOKEN_RE = re.compile(r"\b([A-Z][A-Z0-9_]{4,})\b")


def _rule_failreason_enum_unknown(text: str, lines: list[str]) -> list[LintFinding]:
    """Detect failReason values inside mapping tables that are not in the global enum."""
    findings: list[LintFinding] = []
    inside_table = False
    saw_header = False
    for idx, raw in enumerate(lines):
        line = raw.strip()
        if "failReason" in line and "取值" in line:
            inside_table = True
            saw_header = True
            continue
        if not inside_table:
            continue
        if line.startswith("|") and "----" in line:
            continue
        if not line.startswith("|"):
            if saw_header:
                inside_table = False
                saw_header = False
            continue
        # parse last column cell
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not cells:
            continue
        value = cells[-1].strip("`")
        # skip header row
        if value in {"failReason 取值", "failReason取值", "取值"}:
            continue
        for token in _ENUM_TOKEN_RE.findall(value):
            if token not in FAILREASON_GLOBAL_ENUM:
                findings.append(
                    LintFinding(
                        rule="R006-failreason-unknown-enum",
                        severity=Severity.WARN,
                        line=idx + 1,
                        message=f"failReason 枚举 '{token}' 不在全局枚举表中，请确认是否需要扩展 specs/04-failreason-enum.md",
                    )
                )
    return findings


_METADATA_OBJECT_RE = re.compile(r'"metadataJson"\s*:\s*\{')


def _rule_metadata_serialization(text: str, lines: list[str]) -> list[LintFinding]:
    """The optional metadataJson field carries serialized JSON, not an object."""
    return [
        LintFinding(
            rule="R007-metadata-json-object",
            severity=Severity.WARN,
            line=number,
            message="metadataJson 应为 JSON 字符串，不能直接传对象（见 specs/03-output-schema.md）",
        )
        for number, line in enumerate(lines, 1)
        if _METADATA_OBJECT_RE.search(line)
    ]


def _rule_typo_failed(text: str, lines: list[str]) -> list[LintFinding]:
    findings: list[LintFinding] = []
    for idx, line in enumerate(lines):
        if "FAILEDED" in line:
            findings.append(
                LintFinding(
                    rule="R008-typo-FAILEDED",
                    severity=Severity.ERROR,
                    line=idx + 1,
                    message="发现拼写错误 FAILEDED，应为 FAILED",
                )
            )
    return findings


def _rule_internal_field_in_answer(text: str, lines: list[str]) -> list[LintFinding]:
    """Warn about internal identifiers inside user-facing answer examples."""
    findings: list[LintFinding] = []
    in_answer = False
    forbidden = ("internalId", "debugToken", "requestId")
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("answer:"):
            in_answer = True
        if in_answer:
            if stripped == "" or stripped.startswith("#") or stripped.startswith("---"):
                in_answer = False
                continue
            for token in forbidden:
                if token in stripped:
                    findings.append(
                        LintFinding(
                            rule="R009-answer-internal-field",
                            severity=Severity.WARN,
                            line=idx + 1,
                            message=f"answer 块中出现内部字段 '{token}'，禁止暴露",
                        )
                    )
    return findings


_RULES = (
    _rule_required_sections,
    _rule_file_length,
    _rule_core_goal_prefix,
    _rule_3c_tool,
    _rule_failreason_pattern,
    _rule_failreason_enum_unknown,
    _rule_metadata_serialization,
    _rule_typo_failed,
    _rule_internal_field_in_answer,
)


def lint_file(path: Path, force_type: str | None = None) -> LintReport:
    """Run lint on a prompt file, auto-dispatching to agent-mode or skill-mode rules.

    Type detection:
      - `force_type="agent"` / `force_type="skill"` 显式指定，跳过自动检测
      - 否则用 `prompt_type.detect_prompt_type()` 判定（SKILL.md 或 frontmatter.name → skill）

    Skill-mode rules live in `skill_lint.py` (R101-R106).
    Agent-mode rules live in this file (R001-R009).
    """
    from .prompt_type import PromptType, detect_prompt_type

    text = path.read_text(encoding="utf-8")

    if force_type == "agent":
        detected_type = PromptType.AGENT
        detection_reasons = ["forced by --type agent"]
    elif force_type == "skill":
        detected_type = PromptType.SKILL
        detection_reasons = ["forced by --type skill"]
    else:
        detection = detect_prompt_type(path, text=text)
        detected_type = detection.type
        detection_reasons = detection.reasons

    if detected_type == PromptType.SKILL:
        from .skill_lint import skill_lint_file
        report = skill_lint_file(path)
    else:
        lines = text.splitlines()
        report = LintReport(file=path)
        for rule_fn in _RULES:
            report.findings.extend(rule_fn(text, lines))

    report.detected_type = detected_type.value
    report.detection_reasons = detection_reasons
    return report


def render_report(report: LintReport, as_json: bool = False) -> str:
    if as_json:
        payload = {
            "file": str(report.file),
            "detected_type": report.detected_type,
            "detection_reasons": report.detection_reasons,
            "passed": report.passed,
            "error_count": report.error_count,
            "warn_count": report.warn_count,
            "findings": [
                {
                    "rule": f.rule,
                    "severity": f.severity.value,
                    "line": f.line,
                    "message": f.message,
                }
                for f in report.findings
            ],
        }
        return json.dumps(payload, ensure_ascii=False, indent=2)

    mode_tag = f"[mode: {report.detected_type}]"
    out: list[str] = [f"== PromesSpec Lint :: {report.file} {mode_tag} =="]
    if report.detection_reasons:
        out.append(f"   detection: {'; '.join(report.detection_reasons)}")
    if not report.findings:
        out.append("[ok] no issues found")
    else:
        for f in report.findings:
            tag = {
                Severity.ERROR: "[ERROR]",
                Severity.WARN: "[WARN ]",
                Severity.INFO: "[INFO ]",
            }[f.severity]
            loc = f"L{f.line}" if f.line else "-"
            out.append(f"{tag} {f.rule:32s} {loc:>5s}  {f.message}")
    out.append(
        f"\nSummary: {report.error_count} error(s), {report.warn_count} warning(s), "
        f"verdict={'PASS' if report.passed else 'FAIL'}"
    )
    return "\n".join(out)


def cmd_lint(prompt_file: Path, as_json: bool = False, force_type: str | None = None) -> int:
    if not prompt_file.exists():
        click.secho(f"[fail] file not found: {prompt_file}", fg="red")
        return 2
    report = lint_file(prompt_file, force_type=force_type)
    click.echo(render_report(report, as_json=as_json))
    return 0 if report.passed else 1
