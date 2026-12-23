"""promes-spec publish <agent_id> --version v2 [--tag production] - promote a version."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path

import click

from .manifest import append_audit, record_version, set_alias
from .paths import (
    eval_results_dir,
    find_workspace_root,
    prompts_dir,
)


VALID_TAGS = ("canary", "staging", "production")


def _read_latest_eval(root: Path, agent_id: str, version: str) -> dict | None:
    """Try regression eval first, then structural eval as fallback."""
    base = eval_results_dir(root, agent_id)
    for name in (
        f"{version}-regression.json",
        f"{version}-eval.json",
        f"{version}-structural-eval.json",
    ):
        candidate = base / name
        if candidate.exists():
            try:
                return json.loads(candidate.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
    return None


def _is_recent(iso_ts: str | None, days: int = 7) -> bool:
    if not iso_ts:
        return False
    try:
        dt = datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
    except ValueError:
        return False
    return datetime.now(timezone.utc) - dt < timedelta(days=days)


def _update_latest_pointer(agent_dir: Path, version: str) -> None:
    """Make latest.md mirror v{N}.md. Use real copy for max portability (no symlink)."""
    src = agent_dir / f"{version}.md"
    dst = agent_dir / "latest.md"
    if dst.exists() or dst.is_symlink():
        dst.unlink()
    dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")


def cmd_publish(
    agent_id: str,
    version: str,
    tag: str = "production",
    force: bool = False,
    reason: str | None = None,
) -> int:
    if tag not in VALID_TAGS:
        click.secho(f"[fail] invalid tag '{tag}', expected one of {VALID_TAGS}", fg="red")
        return 2

    root = find_workspace_root()
    agent_dir = prompts_dir(root, agent_id)
    if not agent_dir.exists():
        click.secho(f"[fail] agent dir not found: {agent_dir}", fg="red")
        return 2
    target = agent_dir / f"{version}.md"
    if not target.exists():
        click.secho(f"[fail] version not found: {target}", fg="red")
        return 2

    # Gate pre-check
    eval_data = _read_latest_eval(root, agent_id, version)
    gate_decision = None
    overall_score = None
    if eval_data:
        gate_decision = (
            eval_data.get("gate_decision", {}).get("overall")
            if isinstance(eval_data.get("gate_decision"), dict)
            else eval_data.get("gate_decision")
        )
        overall_score = (
            (eval_data.get("quality_assessment") or {}).get("overall_score")
            or eval_data.get("overall_score")
        )
        # if the primary eval file (regression) doesn't carry the score,
        # also peek at the judge report
        if overall_score is None:
            judge_path = eval_results_dir(root, agent_id) / f"{version}-judge.json"
            if judge_path.exists():
                try:
                    judge_data = json.loads(judge_path.read_text(encoding="utf-8"))
                    overall_score = (judge_data.get("quality_assessment") or {}).get(
                        "overall_score"
                    )
                except json.JSONDecodeError:
                    pass

    if not force:
        if eval_data is None:
            click.secho(
                f"[fail] no eval-result found for {agent_id}@{version}; run `promes-spec eval` first "
                "or use --force --reason '...'",
                fg="red",
            )
            return 3
        if gate_decision not in ("PASS", "PASS_GATE_2"):
            click.secho(
                f"[fail] eval gate decision is {gate_decision!r}, not PASS; "
                "fix issues or use --force --reason '...'",
                fg="red",
            )
            return 3
        ts = eval_data.get("tested_at") or eval_data.get("judged_at")
        if not _is_recent(ts):
            click.secho(
                f"[fail] eval result is stale (tested_at={ts}); re-run `promes-spec eval` or use --force",
                fg="red",
            )
            return 3
    else:
        if not reason:
            click.secho("[fail] --force requires --reason '<text>'", fg="red")
            return 2

    # production prompts twice
    if tag == "production" and not force and not _is_yes_env():
        confirm = click.confirm(
            f"Promote {agent_id} {version} to PRODUCTION? This replaces the current latest.",
            default=False,
        )
        if not confirm:
            click.secho("[abort] user cancelled production publish", fg="yellow")
            return 4

    # apply
    record_version(
        root,
        agent_id=agent_id,
        version=version,
        overall_score=overall_score,
        gate_decision=gate_decision or ("FORCE" if force else None),
        publisher=os.environ.get("USER") or "unknown",
    )
    set_alias(root, agent_id, tag, version)
    _update_latest_pointer(agent_dir, version)
    extra = f"tag={tag} score={overall_score} force={force} reason={reason or ''}"
    append_audit(root, action="PUBLISH" if not force else "FORCE_PUBLISH",
                 agent_id=agent_id, version=version, extra=extra)
    click.secho(f"[ok] published {agent_id} {version} to {tag}", fg="green")
    return 0


def _is_yes_env() -> bool:
    return os.environ.get("PROMES_SPEC_YES", "").lower() in ("1", "true", "yes")
