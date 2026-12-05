"""Application services.

The CLI is a thin argument parser over these functions. Keeping the operations
here means the same behaviour is reachable from scripts and tests without
going through argv.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .configuration import Configuration
from .extraction.metadata import ExtractBundle, extract_game
from .formats.mes.reader import read as read_mes
from .formats.mes.validator import Report, validate
from .localization.database import TranslationDatabase
from .localization.importer import ImportStats, import_rows
from .localization.validator import DatabaseReport, validate_database
from .rebuilding.mes_builder import RebuildReport, rebuild_directory
from .rebuilding.resource_builder import StageResult, stage_release
from .scanner.game_scanner import scan_game
from .scanner.inventory import Inventory


@dataclass
class ScanOutcome:
    inventory: Inventory
    report_text: str


def run_scan(
    directory: str | Path,
    *,
    config: Configuration,
    output: str | Path | None = None,
    recursive: bool = True,
) -> ScanOutcome:
    inventory = scan_game(directory, recursive=recursive, profiles=[config.profile_id])
    if output is not None:
        inventory.write_json(output)
    return ScanOutcome(inventory=inventory, report_text=render_inventory(inventory))


def render_inventory(inventory: Inventory) -> str:
    by_category = inventory.counts_by("category")
    by_confidence = inventory.counts_by("confidence")
    lines = [
        "ADV32 RESOURCE SCANNER",
        "",
        f"Game directory: {inventory.root}",
        "",
        "Detected:",
    ]
    for category, count in by_category.items():
        lines.append(f"  {category}: {count}")
    lines.append("")
    lines.append("Identification:")
    for confidence, count in by_confidence.items():
        lines.append(f"  {confidence}: {count}")
    unknown = inventory.unknown()
    lines.append("")
    lines.append(f"Unknown resources: {len(unknown)}")
    for entry in unknown[:10]:
        lines.append(f"  {entry.relative_path} ({entry.size} bytes)")
    duplicates = inventory.duplicates()
    if duplicates:
        lines.append("")
        lines.append(f"Duplicate resources: {len(duplicates)}")
        for entry in duplicates[:10]:
            lines.append(f"  {entry.relative_path} = {entry.duplicate_of}")
    lines.append("")
    lines.append(f"Total: {len(inventory.entries)} files, {inventory.total_bytes} bytes")
    return "\n".join(lines)


def run_validate(
    directory: str | Path,
    *,
    config: Configuration,
) -> list[Report]:
    reports: list[Report] = []
    for path in sorted(Path(directory).glob("*.MES")):
        reports.append(validate(read_mes(path, profile=config.load_profile())))
    return reports


def run_extract(
    directory: str | Path,
    *,
    config: Configuration,
) -> ExtractBundle:
    return extract_game(directory)


def run_import(
    bundle: ExtractBundle,
    database_path: str | Path,
    *,
    keep_existing: bool = True,
) -> ImportStats:
    target = Path(database_path)
    if target.is_file():
        database = TranslationDatabase.load(target)
    else:
        database = TranslationDatabase()
    stats = import_rows(database, bundle.dialogue, keep_existing=keep_existing)
    database.save(target)
    return stats


def run_rebuild(
    source_dir: str | Path,
    database_path: str | Path,
    output_dir: str | Path,
    *,
    config: Configuration,
) -> RebuildReport:
    database = TranslationDatabase.load(database_path)
    return rebuild_directory(source_dir, database, output_dir=output_dir, profile=config.load_profile())


def run_stage(
    source_dir: str | Path,
    database_path: str | Path,
    staging_dir: str | Path,
    *,
    config: Configuration,
) -> StageResult:
    database = TranslationDatabase.load(database_path)
    return stage_release(source_dir, database, staging_dir, profile=config.load_profile())


def run_database_check(
    database_path: str | Path,
    *,
    mes_directory: str | Path | None = None,
    setstr_limit: int | None = 260,
) -> DatabaseReport:
    database = TranslationDatabase.load(database_path)
    return validate_database(database, mes_directory=mes_directory, setstr_limit=setstr_limit)
