"""Import extracted rows into a translation database."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from ..extraction.dialogue import TextRow
from .database import TranslationDatabase
from .models import STATUS_EMPTY, STATUS_PENDING, STATUS_TRANSLATED, TranslationRow, make_id


@dataclass
class ImportStats:
    added: int = 0
    updated: int = 0
    skipped: int = 0
    empty: int = 0

    def summary(self) -> str:
        return f"added {self.added}, updated {self.updated}, empty {self.empty}, skipped {self.skipped}"


def rows_to_records(rows: list[TextRow], *, row_type: str = "mes_text") -> list[TranslationRow]:
    records: list[TranslationRow] = []
    for row in rows:
        if row.translation.strip():
            status = STATUS_TRANSLATED
        elif row.is_empty_source:
            status = STATUS_EMPTY
        else:
            status = STATUS_PENDING
        records.append(
            TranslationRow(
                id=make_id(row.file, row.command_index),
                type=row_type,
                file=row.file,
                command_index=row.command_index,
                offset=row.offset,
                opcode=row.opcode,
                kind=row.kind,
                source=row.source,
                translation=row.translation,
                prefix=row.prefix,
                status=status,
                note=row.note,
            )
        )
    return records


def import_rows(
    database: TranslationDatabase,
    rows: list[TextRow],
    *,
    keep_existing: bool = True,
    row_type: str = "mes_text",
) -> ImportStats:
    """Add extracted rows, keeping existing translations by default."""
    stats = ImportStats()
    for record in rows_to_records(rows, row_type=row_type):
        existing = database.get(record.id)
        if existing is None:
            database.rows[record.id] = record
            stats.added += 1
            if record.status == STATUS_EMPTY:
                stats.empty += 1
            continue
        changed = False
        # An empty row has nothing to keep, so a filled-in translation from the
        # row file is always taken. A non-empty one is only replaced on request.
        if not existing.translation.strip() or not keep_existing:
            existing.translation = record.translation
            existing.status = record.status
            changed = True
        if existing.source != record.source:
            existing.source = record.source
            existing.prefix = record.prefix
            existing.offset = record.offset
            existing.opcode = record.opcode
            existing.kind = record.kind
            changed = True
        if changed:
            stats.updated += 1
        else:
            stats.skipped += 1
    return stats


def load_rows(path: str | Path) -> list[TextRow]:
    """Read a previously exported JSONL row file back into ``TextRow`` objects."""
    rows: list[TextRow] = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        raw = json.loads(line)
        rows.append(
            TextRow(
                file=raw["file"],
                command_index=int(raw.get("cmd_idx", -1)),
                offset=int(raw.get("pos", -1)),
                opcode=int(raw.get("op", -1)),
                kind=raw.get("kind", ""),
                source=raw.get("jp", ""),
                prefix=raw.get("prefix", ""),
                translation=raw.get("en", ""),
                note=raw.get("note", ""),
            )
        )
    return rows
