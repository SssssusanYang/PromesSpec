"""Read/write helpers for registry/manifest.yaml and aliases.yaml."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from .paths import aliases_path, manifest_path


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    return data


def _dump_yaml(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        yaml.safe_dump(data, fh, allow_unicode=True, sort_keys=False)


def load_manifest(root: Path) -> dict[str, Any]:
    return _load_yaml(manifest_path(root))


def save_manifest(root: Path, data: dict[str, Any]) -> None:
    _dump_yaml(manifest_path(root), data)


def load_aliases(root: Path) -> dict[str, Any]:
    return _load_yaml(aliases_path(root))


def save_aliases(root: Path, data: dict[str, Any]) -> None:
    _dump_yaml(aliases_path(root), data)


def ensure_agent_entry(root: Path, agent_id: str, owner: str = "unknown") -> dict[str, Any]:
    """Make sure manifest has an entry for agent_id, return mutated dict."""
    data = load_manifest(root)
    data.setdefault("schema_version", 1)
    agents = data.setdefault("agents", {})
    if agent_id not in agents:
        agents[agent_id] = {
            "owner": owner,
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "latest_version": None,
            "versions": [],
        }
        save_manifest(root, data)
    return data


def record_version(
    root: Path,
    agent_id: str,
    version: str,
    overall_score: float | None = None,
    gate_decision: str | None = None,
    publisher: str | None = None,
) -> None:
    data = ensure_agent_entry(root, agent_id)
    agent = data["agents"][agent_id]
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    version_entries = agent.setdefault("versions", [])
    existing = next((v for v in version_entries if v.get("version") == version), None)
    payload = {
        "version": version,
        "published_at": now,
        "publisher": publisher or "unknown",
        "overall_score": overall_score,
        "gate_decision": gate_decision,
    }
    if existing:
        existing.update(payload)
    else:
        version_entries.append(payload)
    agent["latest_version"] = version
    save_manifest(root, data)


def set_alias(root: Path, agent_id: str, alias: str, version: str) -> None:
    data = load_aliases(root)
    data.setdefault("schema_version", 1)
    aliases = data.setdefault("aliases", {})
    agent_aliases = aliases.setdefault(agent_id, {})
    agent_aliases[alias] = version
    save_aliases(root, data)


def append_audit(
    root: Path,
    action: str,
    agent_id: str,
    version: str,
    extra: str = "",
) -> None:
    from .paths import audit_log_path

    line = "\t".join(
        [
            datetime.now(timezone.utc).isoformat(timespec="seconds"),
            action,
            agent_id,
            version,
            extra,
        ]
    )
    log = audit_log_path(root)
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")
