"""Export translation rows to JSON, JSONL and CSV."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from .database import TranslationDatabase
from .models import TranslationRow

CSV_COLUMNS = ["id", "file", "cmd_idx", "kind", "status", "jp", "en"]


def write_jsonl(rows: list[TranslationRow], path: str | Path, *, include_empty: bool = False) -> int:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with target.open("w", encoding="utf-8") as handle:
        for row in rows:
            if not include_empty and not row.source.strip():
                continue
            handle.write(json.dumps(row.to_dict(), ensure_ascii=False) + "\n")
            count += 1
    return count


def write_json(rows: list[TranslationRow], path: str | Path) -> None:
    Path(path).write_text(
        json.dumps([row.to_dict() for row in rows], indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def write_csv(rows: list[TranslationRow], path: str | Path) -> int:
    count = 0
    with Path(path).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    "id": row.id,
                    "file": row.file,
                    "cmd_idx": row.command_index,
                    "kind": row.kind,
                    "status": row.status,
                    "jp": row.source,
                    "en": row.translation,
                }
            )
            count += 1
    return count


def export_database(database: TranslationDatabase, path: str | Path, *, fmt: str = "jsonl") -> int:
    rows = list(database)
    if fmt == "jsonl":
        return write_jsonl(rows, path)
    if fmt == "csv":
        return write_csv(rows, path)
    if fmt == "json":
        write_json(rows, path)
        return len(rows)
    raise ValueError(f"unknown export format {fmt!r}")
