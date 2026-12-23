"""Path resolution helpers - finds PromesSpec workspace root from current cwd."""

from __future__ import annotations

from pathlib import Path


WORKSPACE_MARKERS = ("specs", "skills", "registry", "cases", "tools")


def find_workspace_root(start: Path | None = None) -> Path:
    """Walk upward from `start` (or cwd) until we find a directory containing
    PromesSpec's canonical subfolders. Raise FileNotFoundError if not found.
    """
    cursor = (start or Path.cwd()).resolve()
    for candidate in (cursor, *cursor.parents):
        if all((candidate / name).is_dir() for name in WORKSPACE_MARKERS):
            return candidate
    raise FileNotFoundError(
        "Could not locate PromesSpec workspace root. "
        "Run the command from within a PromesSpec workspace."
    )


def registry_dir(root: Path) -> Path:
    return root / "registry"


def prompts_dir(root: Path, agent_id: str | None = None) -> Path:
    base = root / "registry" / "prompts"
    return base / agent_id if agent_id else base


def cases_dir(root: Path, kind: str = "golden") -> Path:
    return root / "cases" / kind


def specs_dir(root: Path) -> Path:
    return root / "specs"


def eval_results_dir(root: Path, agent_id: str | None = None) -> Path:
    base = root / "registry" / "eval-results"
    return base / agent_id if agent_id else base


def manifest_path(root: Path) -> Path:
    return root / "registry" / "manifest.yaml"


def aliases_path(root: Path) -> Path:
    return root / "registry" / "aliases.yaml"


def audit_log_path(root: Path) -> Path:
    return root / "registry" / "audit.log"
