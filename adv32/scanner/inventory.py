"""Resource inventory model and JSON export."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass
class InventoryEntry:
    relative_path: str
    size: int
    sha256: str
    format_id: str
    confidence: str
    category: str
    duplicate_of: str | None = None
    evidence: list[str] = field(default_factory=list)


@dataclass
class Inventory:
    root: str
    entries: list[InventoryEntry] = field(default_factory=list)
    profiles: list[str] = field(default_factory=list)

    def counts_by(self, attribute: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        for entry in self.entries:
            key = getattr(entry, attribute)
            counts[key] = counts.get(key, 0) + 1
        return dict(sorted(counts.items()))

    def by_directory(self) -> dict[str, list[InventoryEntry]]:
        groups: dict[str, list[InventoryEntry]] = {}
        for entry in self.entries:
            parent = str(Path(entry.relative_path).parent)
            groups.setdefault(parent, []).append(entry)
        return dict(sorted(groups.items()))

    def duplicates(self) -> list[InventoryEntry]:
        return [entry for entry in self.entries if entry.duplicate_of]

    def unknown(self) -> list[InventoryEntry]:
        return [entry for entry in self.entries if entry.confidence == "unknown"]

    def low_confidence(self) -> list[InventoryEntry]:
        return [entry for entry in self.entries if entry.confidence == "candidate"]

    @property
    def total_bytes(self) -> int:
        return sum(entry.size for entry in self.entries)

    def to_dict(self) -> dict:
        return {
            "root": self.root,
            "total_files": len(self.entries),
            "total_bytes": self.total_bytes,
            "profiles": self.profiles,
            "counts_by_category": self.counts_by("category"),
            "counts_by_format": self.counts_by("format_id"),
            "counts_by_confidence": self.counts_by("confidence"),
            "entries": [asdict(entry) for entry in self.entries],
        }

    def write_json(self, path: str | Path) -> None:
        Path(path).write_text(
            json.dumps(self.to_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
