"""Directory scanning.

The scan is read-only: nothing in the game directory is written or moved.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from ..utils.hashing import sha256_file
from .file_detector import detect_file
from .inventory import Inventory, InventoryEntry

DEFAULT_SKIP_DIRS = {".git", "__pycache__", ".venv", "node_modules"}


def scan_game(
    root: str | Path,
    *,
    recursive: bool = True,
    skip_dirs: set[str] | None = None,
    hash_files: bool = True,
    profiles: list[str] | None = None,
) -> Inventory:
    base = Path(root).resolve()
    if not base.is_dir():
        raise NotADirectoryError(f"{base} is not a directory")
    skipped = DEFAULT_SKIP_DIRS if skip_dirs is None else skip_dirs
    inventory = Inventory(root=str(base), profiles=profiles or [])
    first_seen: dict[str, str] = defaultdict(str)

    candidates = base.rglob("*") if recursive else base.glob("*")
    for path in sorted(candidates):
        if not path.is_file():
            continue
        if any(part in skipped for part in path.relative_to(base).parts[:-1]):
            continue
        verdict = detect_file(path)
        digest = sha256_file(path) if hash_files else ""
        duplicate_of = first_seen.get(digest) if digest else None
        if digest and duplicate_of is None:
            first_seen[digest] = str(path.relative_to(base))
        inventory.entries.append(
            InventoryEntry(
                relative_path=str(path.relative_to(base)),
                size=verdict.size,
                sha256=digest,
                format_id=verdict.format_id,
                confidence=verdict.confidence.value,
                category=verdict.category,
                duplicate_of=duplicate_of,
                evidence=verdict.evidence,
            )
        )
    return inventory
