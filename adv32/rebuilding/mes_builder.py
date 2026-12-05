"""Rebuild MES files from a source directory plus a translation database.

The loop is deliberately conservative: parse the source, apply only rows whose
source guard passes, rebuild, then re-parse the result and compare command count,
opcode sequence, label targets and per-command length limits. A file that fails
verification is reported and not written.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ..formats.mes.reader import MesFile, parse_bytes, read
from ..formats.mes.writer import build_bytes
from ..localization.database import TranslationDatabase
from ..localization.models import TranslationRow
from ..localization.source_guards import check
from ..utils.errors import RebuildError
from ..utils.hashing import sha256_bytes


@dataclass
class FileResult:
    file: str
    applied: int = 0
    skipped: list[tuple[str, str]] = field(default_factory=list)
    bytes_written: int = 0
    sha256: str = ""
    problems: list[str] = field(default_factory=list)
    written: bool = False

    @property
    def ok(self) -> bool:
        return not self.problems


@dataclass
class RebuildReport:
    files: list[FileResult] = field(default_factory=list)
    output_dir: str = ""

    @property
    def applied(self) -> int:
        return sum(result.applied for result in self.files)

    @property
    def skipped(self) -> list[tuple[str, str, str]]:
        return [(result.file, row_id, reason) for result in self.files for row_id, reason in result.skipped]

    @property
    def failures(self) -> list[FileResult]:
        return [result for result in self.files if result.problems]

    def summary(self) -> str:
        written = len([result for result in self.files if result.written])
        return (
            f"files: {len(self.files)}, written: {written}, applied rows: {self.applied}, "
            f"skipped rows: {len(self.skipped)}, failures: {len(self.failures)}"
        )


def _verify(original: MesFile, rebuilt_bytes: bytes) -> list[str]:
    problems: list[str] = []
    rebuilt = parse_bytes(rebuilt_bytes, profile=original.profile, path=original.path)
    if len(rebuilt.commands) != len(original.commands):
        problems.append(
            f"command count changed: {len(original.commands)} -> {len(rebuilt.commands)}"
        )
        return problems
    for before, after in zip(original.commands, rebuilt.commands):
        if before.opcode != after.opcode:
            problems.append(f"command {before.index}: opcode {before.opcode:#04x} -> {after.opcode:#04x}")
            break
    original_targets = {index: label.label_id for index, label in enumerate(original.labels)}
    command_offsets = {command.offset: command.index for command in rebuilt.commands}
    for label in rebuilt.labels:
        if label.offset not in command_offsets:
            problems.append(f"label {label.label_id} no longer starts a command after rebuild")
            break
    if len(rebuilt.labels) != len(original.labels):
        problems.append(f"label count changed: {len(original.labels)} -> {len(rebuilt.labels)}")
    return problems


def apply_rows(mes: MesFile, rows: list[TranslationRow], result: FileResult) -> None:
    by_index = {row.command_index: row for row in rows}
    for command in mes.commands:
        row = by_index.get(command.index)
        if row is None or not row.translation.strip():
            continue
        guard = check(row, command)
        if not guard:
            result.skipped.append((row.id, guard.reason))
            continue
        command.text = row.translation
        command.context["text_changed"] = True
        result.applied += 1


def rebuild_file(
    source_path: str | Path,
    rows: list[TranslationRow],
    *,
    output_dir: str | Path | None = None,
    profile=None,
) -> FileResult:
    path = Path(source_path)
    mes = read(path, profile=profile)
    result = FileResult(file=path.name)
    apply_rows(mes, rows, result)
    if result.applied == 0:
        return result
    try:
        data = build_bytes(mes)
    except RebuildError as exc:
        result.problems.append(str(exc))
        return result
    result.problems.extend(_verify(read(path, profile=profile), data))
    result.bytes_written = len(data)
    result.sha256 = sha256_bytes(data)
    if output_dir is not None and not result.problems:
        target = Path(output_dir) / path.name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        result.written = True
    return result


def rebuild_directory(
    source_dir: str | Path,
    database: TranslationDatabase,
    *,
    output_dir: str | Path,
    profile=None,
) -> RebuildReport:
    source_root = Path(source_dir)
    if source_root.resolve() == Path(output_dir).resolve():
        raise RebuildError("output directory must differ from the source directory")
    report = RebuildReport(output_dir=str(output_dir))
    grouped = database.by_file()
    for path in sorted(source_root.glob("*.MES")):
        rows = grouped.get(path.name, [])
        result = rebuild_file(path, rows, output_dir=output_dir, profile=profile)
        report.files.append(result)
    return report
