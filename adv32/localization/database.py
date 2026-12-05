"""Translation database.

Stored as JSON Lines so it diffs cleanly in version control and survives a
partially written file. Duplicate ids are a hard error: two rows for one command
means one of them will silently lose.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from ..utils.errors import Adv32Error
from .models import TranslationRow


class DuplicateKeyError(Adv32Error):
    pass


class TranslationDatabase:
    def __init__(self) -> None:
        self.rows: dict[str, TranslationRow] = {}

    def __len__(self) -> int:
        return len(self.rows)

    def __iter__(self):
        return iter(self.rows.values())

    def add(self, row: TranslationRow, *, replace: bool = False) -> None:
        if row.id in self.rows and not replace:
            raise DuplicateKeyError(f"duplicate translation id: {row.id}")
        self.rows[row.id] = row

    def get(self, row_id: str) -> TranslationRow | None:
        return self.rows.get(row_id)

    def by_key(self) -> dict[tuple[str, int], TranslationRow]:
        return {row.key: row for row in self.rows.values()}

    def by_file(self) -> dict[str, list[TranslationRow]]:
        groups: dict[str, list[TranslationRow]] = {}
        for row in self.rows.values():
            groups.setdefault(row.file, []).append(row)
        for rows in groups.values():
            rows.sort(key=lambda item: item.command_index)
        return dict(sorted(groups.items()))

    def counts_by_status(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for row in self.rows.values():
            counts[row.status] = counts.get(row.status, 0) + 1
        return dict(sorted(counts.items()))

    def translated(self) -> list[TranslationRow]:
        return [row for row in self.rows.values() if row.translation.strip()]

    def missing(self) -> list[TranslationRow]:
        return [row for row in self.rows.values() if not row.is_complete]

    @classmethod
    def load(cls, path: str | Path) -> "TranslationDatabase":
        database = cls()
        source = Path(path)
        if not source.is_file():
            raise FileNotFoundError(f"translation database not found: {source}")
        with source.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    raw = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise Adv32Error(f"{source}:{line_number}: invalid JSON: {exc}") from exc
                row = TranslationRow.from_dict(raw)
                if not row.id:
                    row.id = f"mes:{row.file}:{row.command_index}"
                database.add(row)
        return database

    def save(self, path: str | Path) -> None:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8") as handle:
            for row in self.rows.values():
                handle.write(json.dumps(row.to_dict(), ensure_ascii=False) + "\n")

    def merge(self, other: "TranslationDatabase", *, prefer: str = "other") -> int:
        """Merge rows by id; returns how many changed."""
        changed = 0
        for row in other:
            existing = self.rows.get(row.id)
            if existing is None:
                self.rows[row.id] = row
                changed += 1
                continue
            incoming = row.translation.strip()
            current = existing.translation.strip()
            if prefer == "other" and incoming and incoming != current:
                existing.translation = row.translation
                existing.status = row.status
                changed += 1
            elif prefer == "mine" and not current and incoming:
                existing.translation = row.translation
                existing.status = row.status
                changed += 1
        return changed
