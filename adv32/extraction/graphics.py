"""Graphics inventory extraction."""

from __future__ import annotations

from pathlib import Path

from ..formats.crx.analyzer import Survey, survey


def collect(paths: list[str | Path]) -> Survey:
    return survey(paths)


def find_crx_files(root: str | Path) -> list[Path]:
    return sorted(Path(root).rglob("*.CRX"))
