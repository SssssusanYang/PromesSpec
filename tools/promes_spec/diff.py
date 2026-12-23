"""promes-spec diff <v1> <v2> - semantic diff between two prompt versions.

Beyond plain `diff -u`, we summarise:
- tool list additions / removals
- failReason enum changes
- section heading changes
- line count delta
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from pathlib import Path

import click


_TOOL_HEADING_RE = re.compile(r"^###\s+([A-Za-z_][\w]*)", re.MULTILINE)
_SECTION_HEADING_RE = re.compile(r"^(##+)\s+(.*)$", re.MULTILINE)
_ENUM_TOKEN_RE = re.compile(r"\b([A-Z][A-Z0-9_]{4,})\b")


@dataclass
class DiffSummary:
    a_path: Path
    b_path: Path
    line_delta: int = 0
    sections_added: list[str] = field(default_factory=list)
    sections_removed: list[str] = field(default_factory=list)
    tools_added: list[str] = field(default_factory=list)
    tools_removed: list[str] = field(default_factory=list)
    enums_added: list[str] = field(default_factory=list)
    enums_removed: list[str] = field(default_factory=list)
    unified_diff: list[str] = field(default_factory=list)


def _extract_tools(text: str) -> set[str]:
    return set(_TOOL_HEADING_RE.findall(text))


def _extract_sections(text: str) -> set[str]:
    return {m.group(2).strip() for m in _SECTION_HEADING_RE.finditer(text)}


def _extract_failreason_enums(text: str) -> set[str]:
    """Extract uppercase tokens appearing inside failReason tables (heuristic)."""
    enums: set[str] = set()
    in_table = False
    for raw in text.splitlines():
        line = raw.strip()
        if "failReason" in line and "取值" in line:
            in_table = True
            continue
        if not in_table:
            continue
        if not line.startswith("|"):
            in_table = False
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not cells:
            continue
        last = cells[-1].strip("`")
        if last in {"failReason 取值", "failReason取值", "取值"}:
            continue
        for token in _ENUM_TOKEN_RE.findall(last):
            enums.add(token)
    return enums


def diff_files(a: Path, b: Path) -> DiffSummary:
    text_a = a.read_text(encoding="utf-8")
    text_b = b.read_text(encoding="utf-8")
    lines_a = text_a.splitlines(keepends=True)
    lines_b = text_b.splitlines(keepends=True)

    summary = DiffSummary(a_path=a, b_path=b)
    summary.line_delta = len(lines_b) - len(lines_a)

    sections_a = _extract_sections(text_a)
    sections_b = _extract_sections(text_b)
    summary.sections_added = sorted(sections_b - sections_a)
    summary.sections_removed = sorted(sections_a - sections_b)

    tools_a = _extract_tools(text_a)
    tools_b = _extract_tools(text_b)
    summary.tools_added = sorted(tools_b - tools_a)
    summary.tools_removed = sorted(tools_a - tools_b)

    enums_a = _extract_failreason_enums(text_a)
    enums_b = _extract_failreason_enums(text_b)
    summary.enums_added = sorted(enums_b - enums_a)
    summary.enums_removed = sorted(enums_a - enums_b)

    summary.unified_diff = list(
        difflib.unified_diff(
            lines_a,
            lines_b,
            fromfile=str(a),
            tofile=str(b),
            n=2,
        )
    )
    return summary


def render_summary(s: DiffSummary, show_text: bool = False) -> str:
    out: list[str] = []
    out.append(f"== PromesSpec Diff ==")
    out.append(f"a: {s.a_path}")
    out.append(f"b: {s.b_path}")
    out.append(f"line delta: {s.line_delta:+d}")
    if s.sections_added or s.sections_removed:
        out.append("\n[sections]")
        for x in s.sections_added:
            out.append(f"  + {x}")
        for x in s.sections_removed:
            out.append(f"  - {x}")
    if s.tools_added or s.tools_removed:
        out.append("\n[tools]")
        for x in s.tools_added:
            out.append(f"  + {x}")
        for x in s.tools_removed:
            out.append(f"  - {x}")
    if s.enums_added or s.enums_removed:
        out.append("\n[failReason enums]")
        for x in s.enums_added:
            out.append(f"  + {x}")
        for x in s.enums_removed:
            out.append(f"  - {x}")
    if show_text:
        out.append("\n[unified diff]")
        out.extend(line.rstrip() for line in s.unified_diff)
    return "\n".join(out)


def cmd_diff(a: Path, b: Path, show_text: bool = False) -> int:
    if not a.exists():
        click.secho(f"[fail] not found: {a}", fg="red")
        return 2
    if not b.exists():
        click.secho(f"[fail] not found: {b}", fg="red")
        return 2
    summary = diff_files(a, b)
    click.echo(render_summary(summary, show_text=show_text))
    return 0
