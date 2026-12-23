"""Exercise the shipped example and CLI scaffolds without publishing local data."""

import json
import shutil
from pathlib import Path

from click.testing import CliRunner

from promes_spec.cli import main
from promes_spec.lint import lint_file
from promes_spec.manifest import load_aliases, load_manifest
from promes_spec.paths import WORKSPACE_MARKERS
from promes_spec.status import compute_status


ROOT = Path(__file__).resolve().parents[2]


def test_sample_structure_is_not_a_release(tmp_path, monkeypatch):
    agent = "book-lookup"
    for name in WORKSPACE_MARKERS:
        (tmp_path / name).mkdir()
    for rel in (
        f"registry/prompts/{agent}/v1.md",
        f"cases/golden/{agent}.jsonl",
        f"cases/adversarial/{agent}.jsonl",
    ):
        dest = tmp_path / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, dest)
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()
    assert not lint_file(tmp_path / "registry/prompts/book-lookup/v1.md").findings
    result = runner.invoke(main, ["eval", agent, "--version", "v1", "--cases", "all"])
    assert result.exit_code == 0, result.output
    path = tmp_path / "registry/eval-results/book-lookup/v1-structural-eval.json"
    buckets = json.loads(path.read_text(encoding="utf-8"))["case_buckets"]
    for name in ("golden", "adversarial"):
        assert buckets[name]["total"] > 0
        assert not buckets[name]["structural_issues"]
        assert buckets[name]["semantic_eval_pending"] is True
    assert compute_status(tmp_path, agent).stage == "lint_pass"
    result = runner.invoke(main, ["publish", agent, "--version", "v1", "--tag", "staging"])
    assert result.exit_code == 3, result.output
    assert not load_aliases(tmp_path)
    assert not (tmp_path / "registry/prompts/book-lookup/latest.md").exists()
    assert not (tmp_path / "registry/audit.log").exists()


def test_agent_scaffold_is_not_a_completed_draft(tmp_path, monkeypatch):
    for name in WORKSPACE_MARKERS:
        (tmp_path / name).mkdir()
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(main, ["init", "reading-notes"])
    assert result.exit_code == 0, result.output
    assert load_manifest(tmp_path)["agents"]["reading-notes"]["versions"] == []
    report = compute_status(tmp_path, "reading-notes")
    assert report.stage == "has_spec"
    assert report.next_action["skill"] == "/generate"


def test_skill_scaffold_handles_multiline_description(tmp_path):
    runner = CliRunner()
    result = runner.invoke(main, [
        "init", "notes", "--type", "skill", "--output-dir", str(tmp_path),
        "--description", "当用户要求归档阅读笔记时，务必使用本技能。\n保留书名、作者和笔记原文。",
    ])
    assert result.exit_code == 0, result.output
    report = lint_file(tmp_path / "notes/SKILL.md")
    assert report.detected_type == "skill"
    assert report.passed


def test_optional_metadata_and_internal_answer_warnings(tmp_path):
    path = tmp_path / "v1.md"
    example = (ROOT / "registry/prompts/book-lookup/v1.md").read_text(encoding="utf-8")
    path.write_text(example + '\n{"metadataJson": {}}\nanswer: internalId\n', encoding="utf-8")
    report = lint_file(path)
    assert report.passed
    assert {f.rule for f in report.findings} == {
        "R007-metadata-json-object", "R009-answer-internal-field",
    }
