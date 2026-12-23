"""promes-spec - top-level click CLI entry point."""

from __future__ import annotations

from pathlib import Path

import click

from . import __version__
from .diff import cmd_diff
from .eval import cmd_eval
from .init import cmd_init, cmd_init_skill
from .lint import cmd_lint
from .publish import cmd_publish
from .status import cmd_status


@click.group()
@click.version_option(__version__, prog_name="promes-spec")
def main() -> None:
    """PromesSpec - enterprise Agent prompt engineering & lifecycle CLI."""


@main.command(name="init")
@click.argument("identifier")
@click.option("--type", "prompt_type",
              type=click.Choice(["agent", "skill"], case_sensitive=False),
              default="agent",
              help="Prompt 类型：agent（Agent System Prompt）| skill（Anthropic Skill）")
@click.option("--owner", default="unknown", help="[agent 模式] Agent owner (team or person)")
@click.option("--display-name", "display_name", default=None,
              help="[agent 模式] Human-readable Chinese/English name")
@click.option("--description", default=None,
              help="[skill 模式] Skill description（记得含'当…务必'触发词）")
@click.option("--output-dir", "output_dir", default=None,
              help="[skill 模式] Skill 输出目录（默认当前目录）")
def init_cmd(identifier: str, prompt_type: str, owner: str,
             display_name: str | None, description: str | None,
             output_dir: str | None) -> None:
    """Scaffold a new prompt.

    Examples:
      promes-spec init my-agent                                    # 默认 agent 模式
      promes-spec init my-skill --type skill                       # skill 模式
      promes-spec init my-skill --type skill --description "..."   # 一步到位
    """
    if prompt_type.lower() == "skill":
        raise SystemExit(cmd_init_skill(identifier, description=description, output_dir=output_dir))
    raise SystemExit(cmd_init(identifier, owner=owner, agent_id_zh=display_name))


@main.command(name="lint")
@click.argument("prompt_file", type=click.Path(exists=False, dir_okay=False, path_type=Path))
@click.option("--json", "as_json", is_flag=True, default=False, help="Output JSON instead of text")
@click.option("--type", "force_type",
              type=click.Choice(["agent", "skill"], case_sensitive=False),
              default=None,
              help="强制走某个规则集（默认自动检测：SKILL.md 或 frontmatter.name → skill）")
def lint_cmd(prompt_file: Path, as_json: bool, force_type: str | None) -> None:
    """Run static lint on a prompt file (auto-dispatches agent-mode vs skill-mode)."""
    force = force_type.lower() if force_type else None
    raise SystemExit(cmd_lint(prompt_file.resolve(), as_json=as_json, force_type=force))


@main.command(name="diff")
@click.argument("a", type=click.Path(exists=False, dir_okay=False, path_type=Path))
@click.argument("b", type=click.Path(exists=False, dir_okay=False, path_type=Path))
@click.option("--text", is_flag=True, default=False, help="Also print full unified diff")
def diff_cmd(a: Path, b: Path, text: bool) -> None:
    """Show semantic diff between two prompt versions."""
    raise SystemExit(cmd_diff(a.resolve(), b.resolve(), show_text=text))


@main.command(name="eval")
@click.argument("agent_id")
@click.option("--version", default=None, help="Version to evaluate (defaults to latest)")
@click.option(
    "--cases",
    type=click.Choice(["golden", "adversarial", "all"], case_sensitive=False),
    default="all",
    help="Which case bucket to evaluate",
)
def eval_cmd(agent_id: str, version: str | None, cases: str) -> None:
    """Run structural eval (case file validation + scaffolding for semantic eval)."""
    raise SystemExit(cmd_eval(agent_id=agent_id, version=version, kind=cases))


@main.command(name="publish")
@click.argument("agent_id")
@click.option("--version", required=True, help="Version to publish, e.g. v2")
@click.option("--tag", default="production",
              type=click.Choice(["canary", "staging", "production"], case_sensitive=False))
@click.option("--force", is_flag=True, default=False, help="Bypass Gate checks (requires --reason)")
@click.option("--reason", default=None, help="Required when using --force")
def publish_cmd(agent_id: str, version: str, tag: str, force: bool, reason: str | None) -> None:
    """Publish a prompt version to a registry alias (canary / staging / production)."""
    raise SystemExit(
        cmd_publish(agent_id, version=version, tag=tag, force=force, reason=reason)
    )


@main.command(name="status")
@click.argument("agent_id")
@click.option("--json", "as_json", is_flag=True, default=False,
              help="Output JSON instead of human-readable text")
def status_cmd(agent_id: str, as_json: bool) -> None:
    """Show lifecycle status + recommended next skill for an agent."""
    raise SystemExit(cmd_status(agent_id, as_json=as_json))


if __name__ == "__main__":
    main()
