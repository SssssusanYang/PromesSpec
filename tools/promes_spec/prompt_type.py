"""Prompt type detection for PromesSpec dual-mode lint.

PromesSpec 管两种不同形态的 prompt：

- **agent** 模式：Agent System Prompt，按 specs/05-spec-template.md 11 段结构组织，
  典型场景是每次推理都作为 system 塞给 LLM（如 book-lookup/v1.md）。
  走 R001-R009 lint 规则集（lint.py 中的 _RULES）。

- **skill** 模式：Anthropic Skill / Cursor Skill 规范文件，按需召唤的行动指南，
  典型文件名为 `SKILL.md` 且顶部有 YAML frontmatter（如 format-notes/SKILL.md）。
  走 R101-R106 lint 规则集（skill_lint.py 中的 _SKILL_RULES）。

判定规则见 `detect_prompt_type()`。判定输出用于 `lint.py::lint_file()` 分派规则集。
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class PromptType(str, Enum):
    AGENT = "agent"
    SKILL = "skill"


@dataclass
class PromptTypeDetection:
    """Detection 结果 + 判定依据，方便 lint 报告向用户展示为什么走了某个规则集。"""

    type: PromptType
    reasons: list[str]

    def summary(self) -> str:
        return f"detected type={self.type.value} ({'; '.join(self.reasons)})"


def _has_yaml_frontmatter(text: str) -> tuple[bool, dict | None]:
    """检查文件顶部是否有 `--- ... ---` YAML frontmatter。

    使用最小实现：只判断结构 + 用 pyyaml 解析出字典。
    返回 (是否有效, 解析出的字典)；如果 pyyaml 解析失败或非 dict，返回 (False, None)。
    """
    import yaml  # 延迟导入避免非必要依赖

    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return False, None
    end_idx: int | None = None
    for i in range(1, min(len(lines), 200)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx is None:
        return False, None
    fm_text = "\n".join(lines[1:end_idx])
    try:
        data = yaml.safe_load(fm_text)
    except yaml.YAMLError:
        return False, None
    if not isinstance(data, dict):
        return False, None
    return True, data


def detect_prompt_type(path: Path, text: str | None = None) -> PromptTypeDetection:
    """检测一个 prompt 文件属于 agent 还是 skill。

    判定规则（按优先级，任一命中就短路）：
      1. 文件名严格为 `SKILL.md` 且有合法 YAML frontmatter 且含 `name` 字段 → skill
      2. 文件名严格为 `SKILL.md`（未通过 1 的严格判定）→ skill（帮 lint 后续报缺 frontmatter）
      3. 首行 `---` YAML frontmatter 且含 `name` 字段（即使文件名不是 SKILL.md）→ skill
      4. 其他 → agent

    第 2 条兜底是必要的：SKILL.md 文件名本身就是"我是 skill"的强信号，
    即使 frontmatter 破损，我们也应该让 R101/R102 报出来告诉用户怎么修。
    """
    if text is None:
        text = path.read_text(encoding="utf-8")

    reasons: list[str] = []
    filename_is_skill_md = path.name == "SKILL.md"
    has_fm, fm = _has_yaml_frontmatter(text)
    fm_has_name = bool(has_fm and fm and "name" in fm)

    if filename_is_skill_md and fm_has_name:
        reasons.append("filename=SKILL.md")
        reasons.append("frontmatter.name present")
        return PromptTypeDetection(PromptType.SKILL, reasons)

    if filename_is_skill_md:
        reasons.append("filename=SKILL.md")
        if not has_fm:
            reasons.append("frontmatter missing/invalid (will be caught by R102)")
        elif not fm_has_name:
            reasons.append("frontmatter.name missing (will be caught by R102)")
        return PromptTypeDetection(PromptType.SKILL, reasons)

    if fm_has_name:
        reasons.append("frontmatter.name present")
        reasons.append(f"filename={path.name} (non-standard)")
        return PromptTypeDetection(PromptType.SKILL, reasons)

    reasons.append(f"filename={path.name}")
    if not has_fm:
        reasons.append("no yaml frontmatter")
    else:
        reasons.append("frontmatter present but no `name` field")
    return PromptTypeDetection(PromptType.AGENT, reasons)
