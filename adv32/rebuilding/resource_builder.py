"""Orchestration for a whole-game rebuild.

Rebuilding a release is a sequence, not a single call: build scripts into a
staging directory, verify them, then hand the result to the user. This module
keeps that order in one place so the CLI stays thin.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from shutil import copyfile

from ..formats.mes.reader import read
from ..formats.mes.validator import validate
from ..localization.database import TranslationDatabase
from ..utils.hashing import sha256_file
from .mes_builder import RebuildReport, rebuild_directory


@dataclass
class StageResult:
    report: RebuildReport
    validation: list[str] = field(default_factory=list)
    staging_dir: str = ""
    manifest: list[dict] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.report.failures and not self.validation

    def summary(self) -> str:
        return f"{self.report.summary()}, validation problems: {len(self.validation)}"


def stage_release(
    source_dir: str | Path,
    database: TranslationDatabase,
    staging_dir: str | Path,
    *,
    profile=None,
    verify_limits: bool = True,
) -> StageResult:
    report = rebuild_directory(source_dir, database, output_dir=staging_dir, profile=profile)
    result = StageResult(report=report, staging_dir=str(staging_dir))

    # A staging directory is meant to be deployable, so every script the rebuild
    # did not touch is copied over unchanged. Without this the gate would pass
    # while most of the game's scripts were simply absent.
    written = {Path(file.file).name for file in report.files if file.written}
    staging = Path(staging_dir)
    for path in sorted(Path(source_dir).glob("*.MES")):
        if path.name not in written:
            target = staging / path.name
            target.parent.mkdir(parents=True, exist_ok=True)
            copyfile(path, target)

    for path in sorted(staging.glob("*.MES")):
        mes = read(path, profile=profile)
        file_report = validate(mes) if verify_limits else None
        if file_report is not None and not file_report.ok:
            for issue in file_report.errors:
                result.validation.append(issue.format())
        result.manifest.append(
            {"file": path.name, "bytes": path.stat().st_size, "sha256": sha256_file(path)}
        )
    return result
