"""promes-spec status <agent_id> - lifecycle state-machine reporter.

Reads existing files (no side effects):
  - registry/prompts/<agent_id>/v*.md      → "do we have a spec / draft?"
  - registry/eval-results/<agent_id>/*.json → "judge / regression done? PASS?"
  - cases/{golden,adversarial}/<agent_id>.jsonl → "cases populated?"
  - registry/manifest.yaml / aliases.yaml  → "published anywhere?"

Outputs a JSON status report that the `/lifecycle` skill (and the Web UI)
both consume, so we have a single source of truth for "what's the next step".

States (in order of progression):
  empty            → no v*.md file yet
  has_spec         → v*.md exists but mostly TODO placeholders
  has_draft        → v*.md filled in (lint may still fail)
  lint_pass        → static lint clean
  has_judge        → judge.json exists for the version
  judge_pass       → judge.overall_score >= 0.85
  regression_pass  → regression.json with gate_decision in (PASS, PASS_GATE_2)
  published        → some alias points to this version

Recommended actions reference Cursor skills under skills/*.mdc.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal

import click

from .lint import lint_file
from .manifest import load_aliases, load_manifest
from .paths import (
    cases_dir,
    eval_results_dir,
    find_workspace_root,
    prompts_dir,
)

JUDGE_THRESHOLD = 0.85
FRESHNESS_DAYS = 7

StageId = Literal[
    "empty",
    "has_spec",
    "has_draft",
    "lint_pass",
    "has_judge",
    "judge_pass",
    "regression_pass",
    "published",
]

STAGE_ORDER: tuple[StageId, ...] = (
    "empty",
    "has_spec",
    "has_draft",
    "lint_pass",
    "has_judge",
    "judge_pass",
    "regression_pass",
    "published",
)


@dataclass
class CheckResult:
    key: str
    label: str
    status: Literal["pass", "fail", "skip", "info"]
    detail: str = ""


@dataclass
class StatusReport:
    agent_id: str
    version: str | None
    stage: StageId
    stage_index: int
    next_action: dict[str, str] | None
    checks: list[CheckResult] = field(default_factory=list)
    blocked_by: list[str] = field(default_factory=list)
    aliases: dict[str, str] = field(default_factory=dict)
    cases_summary: dict[str, int] = field(default_factory=dict)
    generated_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        return d


def _is_fresh(iso_ts: str | None, days: int = FRESHNESS_DAYS) -> bool:
    if not iso_ts:
        return False
    try:
        dt = datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
    except ValueError:
        return False
    return datetime.now(timezone.utc) - dt < timedelta(days=days)


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None


def _latest_version(agent_dir: Path) -> str | None:
    """Return highest v<N>.md present (excluding latest.md)."""
    candidates: list[tuple[int, str]] = []
    for p in agent_dir.glob("v*.md"):
        stem = p.stem
        if stem == "latest" or not stem.startswith("v"):
            continue
        try:
            candidates.append((int(stem[1:]), stem))
        except ValueError:
            continue
    if not candidates:
        return None
    candidates.sort()
    return candidates[-1][1]


def _content_looks_like_draft(text: str) -> bool:
    """Heuristic: a draft has substantive content beyond TODO placeholders.

    We count non-empty, non-template lines and require some threshold + at
    least one section that contains real prose (not just a single TODO line).
    """
    real_lines = 0
    todo_lines = 0
    for raw in text.splitlines():
        line = raw.strip()
        # Template tables and boilerplate must not outweigh unfilled sections.
        if line == "TODO" or line.startswith(("TODO:", "### TODO_")):
            return False
        if not line or line.startswith("#"):
            continue
        if "TODO" in line.upper():
            todo_lines += 1
            continue
        real_lines += 1
    # Heuristic cutoff: tuned so:
    #  - a fresh `promes-spec init` v1.md (mostly TODO placeholders) → False
    #  - a hand-written minimum-viable spec (~12 substantive lines) → True
    if real_lines < 12:
        return False
    if todo_lines and real_lines / (real_lines + todo_lines) < 0.5:
        return False
    return True


def _count_cases(root: Path, agent_id: str, kind: str) -> int:
    p = cases_dir(root, kind) / f"{agent_id}.jsonl"
    if not p.exists():
        return 0
    n = 0
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            n += 1
    return n


def _published_aliases_for(root: Path, agent_id: str, version: str) -> dict[str, str]:
    """Return {alias: version} only for aliases that point to this version."""
    aliases = (load_aliases(root).get("aliases") or {}).get(agent_id, {}) or {}
    return {k: v for k, v in aliases.items() if v == version}


# ----------------------------- main ---------------------------------------


def compute_status(root: Path, agent_id: str) -> StatusReport:
    """Pure, side-effect-free state machine. Reads files only."""
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    agent_dir = prompts_dir(root, agent_id)
    checks: list[CheckResult] = []
    blocked: list[str] = []

    # ----- stage 0: spec/draft exists? -----
    version = _latest_version(agent_dir) if agent_dir.exists() else None
    cases_summary = {
        "golden": _count_cases(root, agent_id, "golden"),
        "adversarial": _count_cases(root, agent_id, "adversarial"),
    }

    if version is None:
        checks.append(
            CheckResult("spec_exists", "spec / 草稿存在", "fail", "registry 下没有 v*.md")
        )
        blocked.append("没有任何 v*.md，先 /bootstrap")
        return StatusReport(
            agent_id=agent_id,
            version=None,
            stage="empty",
            stage_index=0,
            next_action={
                "skill": "/bootstrap",
                "reason": "项目里还没有 spec 骨架，先用 /bootstrap 从 PRD 一键生成",
            },
            checks=checks,
            blocked_by=blocked,
            aliases={},
            cases_summary=cases_summary,
            generated_at=now_iso,
        )

    prompt_path = agent_dir / f"{version}.md"
    text = prompt_path.read_text(encoding="utf-8")
    is_draft = _content_looks_like_draft(text)
    checks.append(
        CheckResult(
            "spec_exists",
            "spec / 草稿存在",
            "pass",
            f"latest = {version}.md，{len(text.splitlines())} 行",
        )
    )
    checks.append(
        CheckResult(
            "draft_filled",
            "草稿已填充（非 TODO 骨架）",
            "pass" if is_draft else "fail",
            "草稿内容已实质化" if is_draft else "仍以 TODO 为主，先 /generate 或手工填",
        )
    )

    # ----- stage 1: lint -----
    lint_report = lint_file(prompt_path)
    lint_status: Literal["pass", "fail"] = "pass" if lint_report.passed else "fail"
    checks.append(
        CheckResult(
            "lint",
            "Gate 1 · 静态 lint",
            lint_status,
            f"{lint_report.error_count} error / {lint_report.warn_count} warn",
        )
    )

    # ----- stage 2: judge -----
    judge = _read_json(eval_results_dir(root, agent_id) / f"{version}-judge.json")
    judge_score: float | None = None
    judge_ts: str | None = None
    if judge:
        judge_score = (judge.get("quality_assessment") or {}).get("overall_score") or judge.get(
            "overall_score"
        )
        judge_ts = judge.get("judged_at") or judge.get("tested_at")
    checks.append(
        CheckResult(
            "judge_exists",
            "Gate 2 · LLM-as-Judge 报告存在",
            "pass" if judge else "fail",
            f"score = {judge_score}" if judge else "未生成 judge.json",
        )
    )

    # ----- stage 3: judge threshold -----
    judge_pass = judge_score is not None and judge_score >= JUDGE_THRESHOLD
    checks.append(
        CheckResult(
            "judge_threshold",
            f"judge overall_score ≥ {JUDGE_THRESHOLD}",
            "pass" if judge_pass else ("fail" if judge_score is not None else "skip"),
            f"score = {judge_score}" if judge_score is not None else "需先跑 /judge",
        )
    )

    # ----- stage 4: regression -----
    regression = _read_json(
        eval_results_dir(root, agent_id) / f"{version}-regression.json"
    )
    regression_decision = None
    regression_ts = None
    if regression:
        regression_decision = (
            regression.get("gate_decision", {}).get("overall")
            if isinstance(regression.get("gate_decision"), dict)
            else regression.get("gate_decision")
        )
        regression_ts = regression.get("tested_at")
    regression_pass = regression_decision in ("PASS", "PASS_GATE_2")
    checks.append(
        CheckResult(
            "regression",
            "Gate 3+4 · 回归 + 对抗",
            "pass" if regression_pass else ("fail" if regression else "skip"),
            f"gate_decision = {regression_decision!r}"
            if regression
            else "未生成 regression.json",
        )
    )

    # ----- freshness -----
    latest_ts = judge_ts or regression_ts
    fresh = _is_fresh(latest_ts)
    checks.append(
        CheckResult(
            "freshness",
            f"评测时效 · {FRESHNESS_DAYS} 日内",
            "pass" if fresh else ("fail" if latest_ts else "skip"),
            f"latest evidence at {latest_ts!r}",
        )
    )

    # ----- published? -----
    aliases_for_v = _published_aliases_for(root, agent_id, version)
    published = bool(aliases_for_v)
    checks.append(
        CheckResult(
            "published",
            "已发布到 alias",
            "pass" if published else "skip",
            ", ".join(f"{k}={v}" for k, v in aliases_for_v.items()) or "无",
        )
    )

    # ----- decide stage + next action -----
    stage: StageId = "has_spec"
    next_action: dict[str, str] | None = None

    if not is_draft:
        stage = "has_spec"
        next_action = {
            "skill": "/generate",
            "reason": "spec 骨架已就位但内容仍是 TODO，用 /generate 生成 3 套草稿挑一个，或手工填",
        }
    elif lint_status == "fail":
        stage = "has_draft"
        next_action = {
            "skill": "promes-spec lint (CLI)",
            "reason": f"草稿已填但 lint 有 {lint_report.error_count} 个 error，先按 lint 提示修正",
        }
        blocked.append(f"lint {lint_report.error_count} error")
    elif not judge:
        stage = "lint_pass"
        next_action = {
            "skill": "/judge",
            "reason": "lint 已绿，下一步用 /judge 让 AI 按六个维度打分（Eval Gate 2）",
        }
    elif judge_score is None:
        stage = "has_judge"
        next_action = {
            "skill": "/judge",
            "reason": "judge.json 存在但缺 overall_score，重新跑 /judge",
        }
    elif not judge_pass:
        stage = "has_judge"
        next_action = {
            "skill": "/optimize",
            "reason": f"judge 打了 {judge_score}，未达 {JUDGE_THRESHOLD} 阈值，用 /optimize 按扣分点精准重写",
        }
        blocked.append(f"judge_score={judge_score} < {JUDGE_THRESHOLD}")
    elif not regression:
        stage = "judge_pass"
        next_action = {
            "skill": "/regression-test",
            "reason": "judge 已过，下一步用 /regression-test 在 golden + adversarial cases 上做语义回归",
        }
    elif not regression_pass:
        stage = "judge_pass"
        next_action = {
            "skill": "/optimize",
            "reason": f"regression gate_decision={regression_decision!r}，回到 /optimize 修复 bad case",
        }
        blocked.append(f"regression {regression_decision}")
    elif not fresh:
        stage = "regression_pass"
        next_action = {
            "skill": "/judge",
            "reason": f"评测结论超过 {FRESHNESS_DAYS} 天，重新跑 /judge + /regression-test 刷新时效",
        }
        blocked.append(f"evidence stale ({latest_ts})")
    elif not published:
        stage = "regression_pass"
        next_action = {
            "skill": "/publish",
            "reason": "已有评测结论。先用 /publish 逐项复核 Gate 1–4、报告时效和目标别名，确认后再发布。",
        }
    else:
        stage = "published"
        next_action = {
            "skill": "—",
            "reason": (
                "已发布到 "
                + ", ".join(f"{k}={v}" for k, v in aliases_for_v.items())
                + "。后续等线上 bad case → 加到 cases/bad-cases/ → /optimize → 重发"
            ),
        }

    return StatusReport(
        agent_id=agent_id,
        version=version,
        stage=stage,
        stage_index=STAGE_ORDER.index(stage),
        next_action=next_action,
        checks=checks,
        blocked_by=blocked,
        aliases=aliases_for_v,
        cases_summary=cases_summary,
        generated_at=now_iso,
    )


# ----------------------------- CLI entry ----------------------------------


def cmd_status(agent_id: str, as_json: bool = False) -> int:
    try:
        root = find_workspace_root()
    except FileNotFoundError as e:
        click.secho(f"[fail] {e}", fg="red")
        return 2

    report = compute_status(root, agent_id)

    if as_json:
        click.echo(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
        return 0

    # human-readable
    click.secho(f"Agent: {agent_id}", bold=True)
    click.echo(f"  version          : {report.version or '(none)'}")
    click.echo(
        f"  stage            : {report.stage}  ({report.stage_index + 1}/{len(STAGE_ORDER)})"
    )
    if report.aliases:
        click.echo(
            "  aliases          : "
            + ", ".join(f"{k}={v}" for k, v in report.aliases.items())
        )
    click.echo(
        f"  cases            : golden={report.cases_summary['golden']}, "
        f"adversarial={report.cases_summary['adversarial']}"
    )
    click.echo("  checks:")
    icons = {"pass": "✓", "fail": "✗", "skip": "·", "info": "i"}
    for c in report.checks:
        icon = icons.get(c.status, "?")
        color = {"pass": "green", "fail": "red", "skip": "yellow"}.get(c.status, "white")
        click.echo(f"    {click.style(icon, fg=color)} {c.label:32s}  {c.detail}")

    if report.blocked_by:
        click.secho("  blocked_by:", fg="red")
        for b in report.blocked_by:
            click.echo(f"    - {b}")

    if report.next_action:
        click.echo()
        click.secho("→ Next step:", bold=True, fg="cyan")
        click.echo(f"    {report.next_action['skill']}")
        click.echo(f"    {report.next_action['reason']}")

    return 0
