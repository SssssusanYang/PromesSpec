"""promes-spec skill-mode lint rules (R101-R106).

对齐 Anthropic Skill / Cursor Skill 规范，参考《高质量 Skill 写作指南》：

- R101 目录结构        —— SKILL.md 大小写 + scripts/references/assets 各司其职
- R102 frontmatter    —— name 规范 / description 五要素（触发力）
- R103 步骤化写作      —— 编号步骤 + 祈使句
- R104 输出示例完整性   —— 提到 output 就必须给完整 code fence 示例
- R105 渐进式披露      —— 主文件行数上限 + 长 code/table 下沉
- R106 可选目录质量    —— scripts docstring / references 独立可读 / 无空文件

调用入口：`skill_lint_file(path)` 返回 LintReport（与 lint.py 的 Report 类兼容）。
被 lint.py::lint_file() 在 detect_prompt_type == SKILL 时分派调用。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .lint import LintFinding, LintReport, Severity


# ---------------------------------------------------------------------------
# Shared context passed to every rule (避免每条规则重复解析 frontmatter / 遍历 lines)
# ---------------------------------------------------------------------------


@dataclass
class LintCtx:
    path: Path
    text: str
    lines: list[str]
    frontmatter: dict | None
    frontmatter_end_line: int  # 0-based index of the closing `---` line; -1 if no fm


def _parse_frontmatter(text: str) -> tuple[dict | None, int]:
    """返回 (fm_dict_or_None, end_line_index)。end_line_index 是闭合 `---` 的行号（0-based）。"""
    import yaml

    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, -1
    end_idx = -1
    for i in range(1, min(len(lines), 200)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx < 0:
        return None, -1
    try:
        data = yaml.safe_load("\n".join(lines[1:end_idx]))
    except yaml.YAMLError:
        return None, end_idx
    if not isinstance(data, dict):
        return None, end_idx
    return data, end_idx


def _build_ctx(path: Path) -> LintCtx:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    fm, fm_end = _parse_frontmatter(text)
    return LintCtx(path=path, text=text, lines=lines, frontmatter=fm, frontmatter_end_line=fm_end)


# ---------------------------------------------------------------------------
# R101 目录结构
# ---------------------------------------------------------------------------


# 规范核心 3 目录（scripts/references/assets）+ 生态常见目录（config/tests/examples）不报警
_CORE_SIBLING_DIRS = {"scripts", "references", "assets"}
_TOLERATED_SIBLING_DIRS = {"config", "tests", "test", "examples", "example", "reviews", "docs", "spec", "specs"}
_ALLOWED_SIBLING_DIRS = _CORE_SIBLING_DIRS | _TOLERATED_SIBLING_DIRS
_SCRIPT_EXTS = {".py", ".sh", ".js", ".ts", ".mjs", ".rb"}
_DOC_EXTS = {".md", ".txt", ".rst"}


def _rule_r101_directory(ctx: LintCtx) -> list[LintFinding]:
    findings: list[LintFinding] = []
    path = ctx.path
    parent = path.parent

    if path.name != "SKILL.md":
        # 文件名不精确为 SKILL.md（如 skill.md / Skill.md）
        findings.append(LintFinding(
            rule="R101-skill-md-filename",
            severity=Severity.ERROR,
            line=None,
            message=f"Skill 主文件必须精确命名为 'SKILL.md'（大小写敏感），当前为 '{path.name}'",
        ))
        # 如果文件名错，后续目录检查意义不大
        return findings

    if not parent.exists() or not parent.is_dir():
        return findings

    for entry in parent.iterdir():
        if entry.is_dir():
            if entry.name.startswith(".") or entry.name in {"__pycache__", "node_modules"}:
                continue
            if entry.name not in _ALLOWED_SIBLING_DIRS:
                findings.append(LintFinding(
                    rule="R101-unknown-sibling-dir",
                    severity=Severity.WARN,
                    line=None,
                    message=(
                        f"未识别的子目录 '{entry.name}/'；Skill 规范核心目录为 scripts/ references/ assets/"
                        f"（config/ tests/ examples/ docs/ 可容忍但非规范）"
                    ),
                ))
                continue
            # 仅对核心目录做"文件放对位置"检查
            if entry.name not in _CORE_SIBLING_DIRS:
                continue
            for sub in entry.iterdir():
                if not sub.is_file():
                    continue
                ext = sub.suffix.lower()
                if entry.name == "scripts" and ext in _DOC_EXTS:
                    findings.append(LintFinding(
                        rule="R101-misplaced-file",
                        severity=Severity.WARN,
                        line=None,
                        message=f"scripts/ 下不应有文档文件 '{sub.name}'（应放到 references/）",
                    ))
                elif entry.name == "references" and ext in _SCRIPT_EXTS:
                    findings.append(LintFinding(
                        rule="R101-misplaced-file",
                        severity=Severity.WARN,
                        line=None,
                        message=f"references/ 下不应有脚本文件 '{sub.name}'（应放到 scripts/）",
                    ))

    return findings


# ---------------------------------------------------------------------------
# R102 frontmatter 有效性
# ---------------------------------------------------------------------------


_NAME_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")

# description 五要素中的"触发力"关键词（覆盖中英文常见提法）
_TRIGGER_KEYWORDS = (
    "当", "务必", "即使", "应", "需要", "必须",  # 中
    "when ", "must ", "always ", "even if", "should",  # 英
    "触发", "使用本", "调用",
)


def _rule_r102_frontmatter(ctx: LintCtx) -> list[LintFinding]:
    findings: list[LintFinding] = []
    fm = ctx.frontmatter

    if fm is None:
        findings.append(LintFinding(
            rule="R102-frontmatter-missing",
            severity=Severity.ERROR,
            line=1,
            message="Skill 必须以 '---' YAML frontmatter 开头（参见指南 §二）",
        ))
        return findings

    # name 校验
    name = fm.get("name")
    if not name:
        findings.append(LintFinding(
            rule="R102-name-missing",
            severity=Severity.ERROR,
            line=None,
            message="frontmatter 缺少 'name' 字段",
        ))
    else:
        if not isinstance(name, str) or not _NAME_PATTERN.match(name):
            findings.append(LintFinding(
                rule="R102-name-format",
                severity=Severity.ERROR,
                line=None,
                message=f"name '{name}' 不合规：仅允许小写字母/数字/连字符，不以连字符开头结尾，不含连续连字符",
            ))
        else:
            # name 与目录名必须一致
            dir_name = ctx.path.parent.name
            if dir_name and name != dir_name:
                findings.append(LintFinding(
                    rule="R102-name-dir-mismatch",
                    severity=Severity.ERROR,
                    line=None,
                    message=f"name='{name}' 与所在目录名 '{dir_name}' 不一致（指南要求两者完全相同）",
                ))

    # description 校验
    desc = fm.get("description")
    if not desc:
        findings.append(LintFinding(
            rule="R102-description-missing",
            severity=Severity.ERROR,
            line=None,
            message="frontmatter 缺少 'description' 字段（全 Skill 最重要的一行）",
        ))
    else:
        desc_str = str(desc).strip()
        n = len(desc_str)
        if n < 30:
            findings.append(LintFinding(
                rule="R102-description-too-short",
                severity=Severity.WARN,
                line=None,
                message=f"description 只有 {n} 字符，太短难以覆盖 WHAT/WHEN/关键词/触发力五要素（建议 ≥30）",
            ))
        elif n > 500:
            findings.append(LintFinding(
                rule="R102-description-too-long",
                severity=Severity.WARN,
                line=None,
                message=f"description 长达 {n} 字符，关键词会被空话稀释，反而不利于触发（建议 ≤500）",
            ))

        # 触发力关键词检查
        desc_lower = desc_str.lower()
        if not any(kw.lower() in desc_lower for kw in _TRIGGER_KEYWORDS):
            findings.append(LintFinding(
                rule="R102-description-no-trigger",
                severity=Severity.WARN,
                line=None,
                message="description 缺少触发力关键词（如 '当…务必使用'、'when…must'），可能无法在合适场景被调用",
            ))

    return findings


# ---------------------------------------------------------------------------
# R103 编号步骤 + 祈使句
# ---------------------------------------------------------------------------


_WORKFLOW_HEADING_RE = re.compile(
    r"^#{1,4}\s+.*(工作流|流程|步骤|Workflow|Steps|Procedure|Pipeline).*$",
    re.MULTILINE | re.IGNORECASE,
)

_NUMBERED_STEP_RE = re.compile(r"^\s{0,4}\d+\.\s+\S", re.MULTILINE)

# 弱语气词（在指令场景下应避免）。每个 pattern 只匹配触发词本身，避免贪婪吞噬后续文本
# 影响其他匹配的计数。
_WEAK_TONE_PATTERNS = [
    (re.compile(r"可以(?:尝试|考虑|试试)"), "可以尝试/考虑/试试"),
    (re.compile(r"建议(?:你|您)?"), "建议..."),
    (re.compile(r"也许|或许"), "也许/或许"),
    (re.compile(r"\b(maybe|perhaps|might want to|you can try)\b", re.IGNORECASE), "maybe/perhaps/might"),
]


def _rule_r103_imperative(ctx: LintCtx) -> list[LintFinding]:
    findings: list[LintFinding] = []
    text = ctx.text

    # 检查是否至少有一个"工作流"或类似章节
    has_workflow_section = bool(_WORKFLOW_HEADING_RE.search(text))
    has_numbered_steps = bool(_NUMBERED_STEP_RE.search(text))

    if not has_workflow_section:
        findings.append(LintFinding(
            rule="R103-no-workflow-section",
            severity=Severity.WARN,
            line=None,
            message="未找到 '## 工作流 / 步骤 / Workflow' 章节；Skill 应有明确的流程拆解（指南 §三.1）",
        ))
    elif not has_numbered_steps:
        # 有 workflow 章节但没有编号步骤
        findings.append(LintFinding(
            rule="R103-no-numbered-steps",
            severity=Severity.WARN,
            line=None,
            message="'工作流/步骤' 章节存在但缺少编号列表（'1. 2. 3.'），读者无法按图索骥",
        ))

    # 统计弱语气词密度（只报每种一次，避免刷屏）
    for pattern, label in _WEAK_TONE_PATTERNS:
        matches = list(pattern.finditer(text))
        if len(matches) >= 3:
            first = matches[0]
            first_line = text[: first.start()].count("\n") + 1
            findings.append(LintFinding(
                rule="R103-weak-tone",
                severity=Severity.WARN,
                line=first_line,
                message=f"检测到弱语气词 '{label}' 出现 {len(matches)} 处，主流程应用祈使句消除歧义（指南 §三.2）",
            ))

    return findings


# ---------------------------------------------------------------------------
# R104 输出示例完整性
# ---------------------------------------------------------------------------


_OUTPUT_HEADING_RE = re.compile(
    r"^#{1,4}\s+.*(输出格式|输出\s*Schema|输出|Output|Response Format|返回格式).*$",
    re.MULTILINE | re.IGNORECASE,
)

_CODE_FENCE_RE = re.compile(r"^```(\w*)\s*$", re.MULTILINE)

_STRUCTURE_KEYWORDS = ("JSON", "json", "字段", "schema", "Schema", "结构", "格式为")


def _rule_r104_output_example(ctx: LintCtx) -> list[LintFinding]:
    findings: list[LintFinding] = []
    text = ctx.text
    lines = ctx.lines

    output_matches = list(_OUTPUT_HEADING_RE.finditer(text))
    if not output_matches:
        return findings  # 没有 output 章节就不管

    for anchor in output_matches:
        section_start = anchor.end()
        rest = text[section_start:]
        # 章节的结束边界：下一个同级或更高级 heading
        next_heading = re.search(r"^#{1,4}\s+\S", rest, re.MULTILINE)
        section_end = section_start + (next_heading.start() if next_heading else len(rest))
        region = text[section_start:section_end]

        mentions_structure = any(kw in region for kw in _STRUCTURE_KEYWORDS)
        if not mentions_structure:
            continue

        # 章节里必须至少有一个 ```json``` 或 ```yaml``` code fence
        fences_in_region = _CODE_FENCE_RE.findall(region)
        has_valid_example = any(lang.lower() in {"json", "yaml", "yml"} for lang in fences_in_region)
        if not has_valid_example:
            heading_line = text[: anchor.start()].count("\n") + 1
            heading_text = anchor.group(0).strip()
            findings.append(LintFinding(
                rule="R104-missing-output-example",
                severity=Severity.WARN,
                line=heading_line,
                message=f"输出章节 '{heading_text}' 提到了 JSON/字段/schema，但缺少完整的 ```json``` 示例（指南 §三.4）",
            ))

    return findings


# ---------------------------------------------------------------------------
# R105 渐进式披露
# ---------------------------------------------------------------------------


# 内联代码 / 表格阈值：轻警到 40，重警（未来若加）到 80
_LONG_CODE_THRESHOLD = 40
_LONG_TABLE_THRESHOLD = 40
_SKILL_MAX_LINES_WARN = 500
_SKILL_MAX_LINES_ERROR = 800


def _iter_code_blocks(lines: list[str]):
    """yield (start_line_1based, end_line_1based, lang) for each fenced code block."""
    in_block = False
    lang = ""
    start = 0
    for i, line in enumerate(lines, start=1):
        stripped = line.strip()
        fence = _CODE_FENCE_RE.match(line + "\n")  # need trailing newline for the regex
        if fence:
            if not in_block:
                in_block = True
                lang = fence.group(1).lower()
                start = i
            else:
                yield start, i, lang
                in_block = False
                lang = ""
                start = 0


def _iter_table_blocks(lines: list[str]):
    """yield (start_line_1based, end_line_1based) for each contiguous markdown table (>=2 lines starting with |)."""
    i = 0
    n = len(lines)
    while i < n:
        if lines[i].lstrip().startswith("|") and lines[i].strip().endswith("|"):
            start = i
            while i < n and lines[i].lstrip().startswith("|"):
                i += 1
            if i - start >= 2:
                yield start + 1, i  # 1-based inclusive
        else:
            i += 1


def _rule_r105_progressive_disclosure(ctx: LintCtx) -> list[LintFinding]:
    findings: list[LintFinding] = []
    lines = ctx.lines
    n = len(lines)

    if n > _SKILL_MAX_LINES_ERROR:
        findings.append(LintFinding(
            rule="R105-skill-file-length",
            severity=Severity.ERROR,
            line=n,
            message=f"SKILL.md 有 {n} 行，超过 {_SKILL_MAX_LINES_ERROR} 行硬上限；请把参考数据/长脚本下沉到 references/ 或 scripts/",
        ))
    elif n > _SKILL_MAX_LINES_WARN:
        findings.append(LintFinding(
            rule="R105-skill-file-length",
            severity=Severity.WARN,
            line=n,
            message=f"SKILL.md 有 {n} 行，建议 ≤{_SKILL_MAX_LINES_WARN}；核心工作流常驻主文件，参考数据下沉到 references/（指南 §四）",
        ))

    for start, end, lang in _iter_code_blocks(lines):
        block_len = end - start - 1  # 不含 fence 两行
        if block_len > _LONG_CODE_THRESHOLD:
            lang_hint = f"({lang})" if lang else ""
            findings.append(LintFinding(
                rule="R105-inline-code-too-long",
                severity=Severity.WARN,
                line=start,
                message=f"L{start}-L{end} 的 {lang_hint} 代码块 {block_len} 行，建议下沉到 scripts/ 或 references/（指南 §四）",
            ))

    for start, end in _iter_table_blocks(lines):
        block_len = end - start + 1
        if block_len > _LONG_TABLE_THRESHOLD:
            findings.append(LintFinding(
                rule="R105-inline-table-too-long",
                severity=Severity.WARN,
                line=start,
                message=f"L{start}-L{end} 的表格 {block_len} 行（含表头），建议下沉到 references/xxx.md",
            ))

    return findings


# ---------------------------------------------------------------------------
# R106 可选目录质量
# ---------------------------------------------------------------------------


_PY_DOCSTRING_RE = re.compile(r'^\s*"""', re.MULTILINE)
_SH_HEADER_COMMENT_RE = re.compile(r"^#\s*\S", re.MULTILINE)


def _file_looks_empty_or_todo(path: Path) -> bool:
    """<10 有效字符，或全文只包含 TODO/FIXME 关键词。"""
    try:
        content = path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        return False
    if len(content) < 10:
        return True
    stripped_no_todo = re.sub(r"(?i)\b(todo|fixme|xxx)\b", "", content).strip()
    if len(stripped_no_todo) < 10:
        return True
    return False


def _rule_r106_optional_dir_quality(ctx: LintCtx) -> list[LintFinding]:
    findings: list[LintFinding] = []
    parent = ctx.path.parent
    if not parent.exists() or not parent.is_dir():
        return findings

    # scripts/ 下每个脚本必须有 docstring / header comment
    scripts_dir = parent / "scripts"
    if scripts_dir.is_dir():
        for f in scripts_dir.iterdir():
            if not f.is_file():
                continue
            ext = f.suffix.lower()
            if ext == ".py":
                try:
                    head = f.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    continue
                # 只看前 20 行
                head_first_20 = "\n".join(head.splitlines()[:20])
                if not _PY_DOCSTRING_RE.search(head_first_20):
                    findings.append(LintFinding(
                        rule="R106-script-missing-docstring",
                        severity=Severity.WARN,
                        line=None,
                        message=f"scripts/{f.name} 缺少顶部 docstring；应说明'做什么/怎么用/参数/输出'（指南 §五）",
                    ))
            elif ext == ".sh":
                try:
                    head = f.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    continue
                head_first_10 = "\n".join(head.splitlines()[:10])
                if not _SH_HEADER_COMMENT_RE.search(head_first_10):
                    findings.append(LintFinding(
                        rule="R106-script-missing-docstring",
                        severity=Severity.WARN,
                        line=None,
                        message=f"scripts/{f.name} 缺少顶部注释",
                    ))
            if _file_looks_empty_or_todo(f):
                findings.append(LintFinding(
                    rule="R106-empty-file",
                    severity=Severity.WARN,
                    line=None,
                    message=f"scripts/{f.name} 为空或仅含 TODO 占位，请补齐或删除",
                ))

    # references/ 下每个 md 必须有 H1
    references_dir = parent / "references"
    if references_dir.is_dir():
        for f in references_dir.iterdir():
            if not f.is_file():
                continue
            ext = f.suffix.lower()
            if ext == ".md":
                try:
                    content = f.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    continue
                if not re.search(r"^#\s+\S", content, re.MULTILINE):
                    findings.append(LintFinding(
                        rule="R106-reference-missing-h1",
                        severity=Severity.WARN,
                        line=None,
                        message=f"references/{f.name} 缺少 '# 标题'，应能独立读懂（指南 §五）",
                    ))
            if _file_looks_empty_or_todo(f):
                findings.append(LintFinding(
                    rule="R106-empty-file",
                    severity=Severity.WARN,
                    line=None,
                    message=f"references/{f.name} 为空或仅含 TODO 占位，请补齐或删除",
                ))

    return findings


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


_SKILL_RULES = (
    _rule_r101_directory,
    _rule_r102_frontmatter,
    _rule_r103_imperative,
    _rule_r104_output_example,
    _rule_r105_progressive_disclosure,
    _rule_r106_optional_dir_quality,
)


def skill_lint_file(path: Path) -> LintReport:
    """Run all skill-mode lint rules against a SKILL.md file."""
    ctx = _build_ctx(path)
    report = LintReport(file=path)
    for rule in _SKILL_RULES:
        report.findings.extend(rule(ctx))
    return report
