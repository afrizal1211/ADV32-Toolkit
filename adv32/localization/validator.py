"""Translation database validation.

The checks below cover the failures that actually break a release: duplicate
keys, stale source snapshots, unencodable characters, oversized payloads and
inline codes that went missing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ..codecs.control_codes import find_codes
from ..codecs.cp932 import find_unencodable
from ..codecs.shift_codec import encode_bytes
from ..codecs.text_transform import prepare_for_engine
from ..formats.mes.reader import read
from .database import TranslationDatabase
from .models import STATUS_TRANSLATED


@dataclass
class Problem:
    severity: str
    code: str
    message: str
    row_id: str = ""

    def format(self) -> str:
        where = f" [{self.row_id}]" if self.row_id else ""
        return f"[{self.severity}] {self.code}: {self.message}{where}"


@dataclass
class DatabaseReport:
    rows: int = 0
    translated: int = 0
    problems: list[Problem] = field(default_factory=list)
    max_payload: int = 0
    setstr_limit: int | None = None

    @property
    def errors(self) -> list[Problem]:
        return [problem for problem in self.problems if problem.severity == "error"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def summary(self) -> str:
        limit = f"/{self.setstr_limit}" if self.setstr_limit else ""
        return (
            f"rows: {self.rows}, translated: {self.translated}, "
            f"max payload: {self.max_payload}{limit}, "
            f"errors: {len(self.errors)}, warnings: {len(self.problems) - len(self.errors)}"
        )


def payload_size(translation: str) -> int:
    """Stored byte count of a translation, including inline codes."""
    from ..formats.mes.writer import _encode_segments

    return len(_encode_segments(translation))


def validate_database(
    database: TranslationDatabase,
    *,
    mes_directory: str | Path | None = None,
    setstr_limit: int | None = 260,
) -> DatabaseReport:
    report = DatabaseReport(rows=len(database), setstr_limit=setstr_limit)
    seen: set[tuple[str, int]] = set()

    for row in database:
        if row.key in seen:
            report.problems.append(
                Problem("error", "duplicate-key", f"two rows target {row.file} cmd {row.command_index}", row.id)
            )
        seen.add(row.key)
        translation = row.translation
        if row.status == STATUS_TRANSLATED and not translation.strip():
            report.problems.append(
                Problem("error", "empty-translation", "status is translated but text is empty", row.id)
            )
        if not translation.strip():
            continue
        report.translated += 1
        encodable = True
        for index, character in find_unencodable(translation):
            if character in {"\n", "\u2014", "\u2013"}:
                continue
            encodable = False
            report.problems.append(
                Problem("error", "unencodable", f"character {character!r} at {index} is not CP932", row.id)
            )
        # Measuring an unencodable row would raise, and a report about a broken
        # row must not fail on the same row.
        if not encodable:
            continue
        size = payload_size(translation)
        report.max_payload = max(report.max_payload, size)
        if setstr_limit is not None and size > setstr_limit:
            report.problems.append(
                Problem(
                    "error",
                    "payload-over-limit",
                    f"encoded payload is {size} bytes, limit {setstr_limit}",
                    row.id,
                )
            )
        source_codes = [code.text for code in find_codes(row.source)]
        target_codes = [code.text for code in find_codes(translation)]
        if source_codes and not target_codes:
            report.problems.append(
                Problem("warning", "codes-dropped", "source has inline codes, translation has none", row.id)
            )

    if mes_directory is not None:
        report.problems.extend(_check_against_files(database, Path(mes_directory)))
    return report


def _check_against_files(database: TranslationDatabase, directory: Path) -> list[Problem]:
    problems: list[Problem] = []
    cache: dict[str, object] = {}
    for row in database:
        if not row.translation.strip():
            continue
        mes = cache.get(row.file)
        if mes is None:
            path = directory / row.file
            if not path.is_file():
                problems.append(Problem("error", "missing-file", f"{row.file} not found in {directory}", row.id))
                continue
            mes = read(path)
            cache[row.file] = mes
        if row.command_index >= len(mes.commands):
            problems.append(
                Problem(
                    "error",
                    "missing-command",
                    f"file has {len(mes.commands)} commands, row targets {row.command_index}",
                    row.id,
                )
            )
            continue
        command = mes.commands[row.command_index]
        if command.text is None:
            problems.append(Problem("error", "not-text", "target command no longer carries text", row.id))
        elif command.opcode != row.opcode:
            problems.append(
                Problem(
                    "error",
                    "opcode-mismatch",
                    f"file has opcode {command.opcode:#04x}, row says {row.opcode:#04x}",
                    row.id,
                )
            )
    return problems
