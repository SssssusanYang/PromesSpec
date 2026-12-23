"""Validate JSONL case structure for an existing prompt version.

This command neither runs the model nor checks behavioral assertions.
Judge and regression reports are produced separately (specs/06-eval-gate-policy.md).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import click

from .paths import cases_dir, eval_results_dir, find_workspace_root, prompts_dir


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    out: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError as exc:
            click.secho(f"[warn] skipping malformed line in {path}: {exc}", fg="yellow")
    return out


def _validate_case(case: dict[str, Any]) -> list[str]:
    """Return a list of structural problems for a single case."""
    issues: list[str] = []
    if "case_id" not in case:
        issues.append("missing case_id")
    if "input" not in case:
        issues.append("missing input")
    if "expected" not in case:
        issues.append("missing expected")
    elif not isinstance(case["expected"], dict):
        issues.append("expected must be object")
    return issues


def cmd_eval(agent_id: str, version: str | None = None, kind: str = "all") -> int:
    """Run structural eval for an agent.

    - kind: "golden" | "adversarial" | "all"
    - version: defaults to latest version in registry/prompts/{agent_id}/
    """
    root = find_workspace_root()
    agent_dir = prompts_dir(root, agent_id)
    if not agent_dir.exists():
        click.secho(f"[fail] agent not found: {agent_dir}", fg="red")
        return 2

    if version is None:
        candidates = sorted(agent_dir.glob("v*.md"))
        if not candidates:
            click.secho(f"[fail] no v*.md found under {agent_dir}", fg="red")
            return 2
        version = candidates[-1].stem
    prompt_path = agent_dir / f"{version}.md"
    if not prompt_path.exists():
        click.secho(f"[fail] prompt version not found: {prompt_path}", fg="red")
        return 2

    result: dict[str, Any] = {
        "schema_version": 1,
        "skill": "eval-cli",
        "agent_id": agent_id,
        "version": version,
        "prompt_path": str(prompt_path.relative_to(root)),
        "tested_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "case_buckets": {},
    }

    kinds = ("golden", "adversarial") if kind == "all" else (kind,)
    for k in kinds:
        case_path = cases_dir(root, k) / f"{agent_id}.jsonl"
        cases = _read_jsonl(case_path)
        structural_issues: list[dict[str, Any]] = []
        for case in cases:
            issues = _validate_case(case)
            if issues:
                structural_issues.append(
                    {"case_id": case.get("case_id"), "issues": issues}
                )
        result["case_buckets"][k] = {
            "case_file": str(case_path.relative_to(root)),
            "total": len(cases),
            "structural_issues": structural_issues,
            "structural_pass_rate": (
                1.0 - len(structural_issues) / len(cases) if cases else None
            ),
            "semantic_eval_pending": True,
        }

    # write to eval-results
    out_dir = eval_results_dir(root, agent_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{version}-structural-eval.json"
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    click.secho(f"[ok] wrote {out_path}", fg="green")

    # human summary
    click.echo("\n== Structural Eval Summary ==")
    click.echo(f"Agent: {agent_id} @ {version}")
    for k, bucket in result["case_buckets"].items():
        rate = bucket["structural_pass_rate"]
        rate_str = f"{rate * 100:.1f}%" if rate is not None else "N/A (empty case file)"
        click.echo(f"  - {k}: {bucket['total']} cases, structural_pass_rate={rate_str}")
        if bucket["structural_issues"]:
            for issue in bucket["structural_issues"][:5]:
                click.echo(f"      ! {issue['case_id']}: {issue['issues']}")
    click.secho(
        "\nNext: call /judge or /regression-test skill in Cursor for semantic eval.",
        fg="cyan",
    )
    return 0
