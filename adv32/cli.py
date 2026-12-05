"""Command-line interface.

Subcommands mirror the workflow: scan, inspect, extract, translate, build,
validate, compare.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .application import (
    run_database_check,
    run_extract,
    run_import,
    run_rebuild,
    run_scan,
    run_stage,
    run_validate,
)
from .codecs.cp932 import find_unencodable
from .codecs.shift_codec import decode_text, encode_text
from .codecs.text_transform import prepare_for_engine
from .configuration import Configuration
from .formats.crx.analyzer import survey
from .formats.mes.opcodes import format_row, known_opcodes
from .formats.mes.reader import read as read_mes
from .formats.pe.reader import read as read_pe
from .formats.pe.resources import list_resources
from .formats.pe.strings import scan_ascii, search
from .inspection.command_view import detail, listing
from .inspection.comparison import compare_bytes, compare_mes
from .inspection.hex_view import open_file
from .inspection.structure_view import mes_structure, pe_structure
from .profiles.loader import available_profiles
from .utils.errors import Adv32Error
from .utils.logging import configure


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="adv32",
        description="Inspect, extract, translate and rebuild ADV32 / DalSegno game resources.",
    )
    parser.add_argument("--version", action="version", version=f"adv32 {__version__}")
    parser.add_argument("--profile", default=None, help="profile id, default dsif_adv32")
    parser.add_argument("--profile-file", default=None, help="path to a custom profile JSON")
    parser.add_argument("--verbose", action="store_true", help="log detail to stderr")
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan = subparsers.add_parser("scan", help="scan a game directory and report resources")
    scan.add_argument("directory")
    scan.add_argument("--output", default=None, help="write inventory JSON here")
    scan.add_argument("--no-recursive", action="store_true", help="only inspect the top directory")

    mes = subparsers.add_parser("mes", help="inspect a MES script")
    mes.add_argument("path")
    mes.add_argument("--structure", action="store_true", help="print structure summary")
    mes.add_argument("--commands", action="store_true", help="list commands")
    mes.add_argument("--text-only", action="store_true", help="list only text commands")
    mes.add_argument("--limit", type=int, default=None, help="stop listing after N rows")
    # dest is explicit: a bare "--command" would overwrite the subparser's own
    # "command" destination and leave the handler dispatch with None.
    mes.add_argument("--index", dest="command_index", type=int, default=None, help="show detail for one command index")
    mes.add_argument("--hex-offset", default=None, help="hex dump at this file offset")
    mes.add_argument("--hex-length", type=int, default=256)

    extract = subparsers.add_parser("extract", help="extract text and metadata from a MES directory")
    extract.add_argument("directory")
    extract.add_argument("--output", default=None, help="write JSONL rows here")
    extract.add_argument("--database", default=None, help="add or merge rows into this database")
    extract.add_argument("--graphics", default=None, metavar="OUTPUT_DIR", help="also export CRX previews")

    translate = subparsers.add_parser("translate", help="work with the translation database")
    translate_sub = translate.add_subparsers(dest="action", required=True)
    translate_import = translate_sub.add_parser("import", help="merge extracted JSONL rows")
    translate_import.add_argument("rows")
    translate_import.add_argument("--database", required=True)
    translate_import.add_argument("--overwrite", action="store_true", help="replace existing translations")
    translate_export = translate_sub.add_parser("export", help="export a database")
    translate_export.add_argument("database")
    translate_export.add_argument("output")
    translate_export.add_argument("--format", default="jsonl", choices=["jsonl", "json", "csv"])
    translate_check = translate_sub.add_parser("check", help="validate a database")
    translate_check.add_argument("database")
    translate_check.add_argument("--mes-dir", default=None, help="also check against these files")
    translate_check.add_argument("--setstr-limit", type=int, default=260)

    build = subparsers.add_parser("build", help="rebuild MES files from a database")
    build.add_argument("source_dir")
    build.add_argument("database")
    build.add_argument("output_dir")
    build.add_argument("--stage", action="store_true", help="validate the whole staging directory")

    validate = subparsers.add_parser("validate", help="validate MES files against engine limits")
    validate.add_argument("directory")
    validate.add_argument("--show-warnings", action="store_true")

    crx = subparsers.add_parser("crx", help="inspect or extract CRX graphics")
    crx.add_argument("path", nargs="+")
    crx.add_argument("--extract", default=None, metavar="OUTPUT_DIR", help="write decoded frames as PNG")
    crx.add_argument("--recursive", action="store_true", help="recurse into directories")

    pe = subparsers.add_parser("pe", help="inspect a PE executable")
    pe.add_argument("path")
    pe.add_argument("--sections", action="store_true", help="list sections")
    pe.add_argument("--resources", action="store_true", help="list resources")
    pe.add_argument("--strings", action="store_true", help="list ASCII strings")
    pe.add_argument("--find", default=None, help="find a string and report offsets")

    codec = subparsers.add_parser("codec", help="decode or encode engine text")
    codec_sub = codec.add_subparsers(dest="action", required=True)
    codec_decode = codec_sub.add_parser("decode", help="decode stored bytes")
    codec_decode.add_argument("stored", help="hex bytes, e.g. 1a2b3c")
    codec_encode = codec_sub.add_parser("encode", help="encode display text")
    codec_encode.add_argument("text")
    codec_roundtrip = codec_sub.add_parser("roundtrip", help="decode then re-encode a hex payload")
    codec_roundtrip.add_argument("stored")

    compare = subparsers.add_parser("compare", help="compare two files")
    compare.add_argument("left")
    compare.add_argument("right")
    compare.add_argument("--mes", action="store_true", help="compare as MES command streams")

    opcodes = subparsers.add_parser("opcodes", help="print the opcode reference")

    profiles = subparsers.add_parser("profiles", help="list built-in profiles")

    return parser


def _config(args: argparse.Namespace) -> Configuration:
    return Configuration.resolve(
        profile_id=args.profile, profile_path=args.profile_file, verbose=args.verbose
    )


def _cmd_scan(args: argparse.Namespace, config: Configuration) -> int:
    outcome = run_scan(
        args.directory,
        config=config,
        output=args.output,
        recursive=not args.no_recursive,
    )
    print(outcome.report_text)
    if args.output:
        print()
        print(f"inventory written to {args.output}")
    return 0


def _cmd_mes(args: argparse.Namespace, config: Configuration) -> int:
    mes = read_mes(args.path, profile=config.load_profile())
    printed = False
    if args.structure or not any([args.commands, args.text_only, args.command_index, args.hex_offset]):
        print(mes_structure(mes))
        printed = True
    if args.commands or args.text_only:
        if printed:
            print()
        print(listing(mes, only_text=args.text_only, limit=args.limit))
        printed = True
    if args.command_index is not None:
        if printed:
            print()
        print(detail(mes, args.command_index).render())
        printed = True
    if args.hex_offset:
        if printed:
            print()
        offset = int(args.hex_offset, 0)
        view = open_file(args.path)
        print(view.render(offset, args.hex_length))
    return 0


def _cmd_extract(args: argparse.Namespace, config: Configuration) -> int:
    bundle = run_extract(args.directory, config=config)
    summary = bundle.summary()
    for key, value in summary.items():
        print(f"{key}: {value}")
    if args.output:
        from .localization.database import TranslationDatabase
        from .localization.exporter import write_jsonl
        from .localization.importer import rows_to_records

        rows = rows_to_records(bundle.dialogue)
        count = write_jsonl(rows, args.output)
        print(f"rows written: {count} -> {args.output}")
    if args.database:
        stats = run_import(bundle, args.database)
        print(f"database {args.database}: {stats.summary()}")
    if args.graphics:
        from .extraction.graphics import find_crx_files
        from .formats.crx.extractor import extract_many

        files = find_crx_files(args.directory)
        written, failures = extract_many(files, args.graphics)
        print(f"graphics: {written} written, {len(failures)} skipped")
    return 0


def _cmd_translate(args: argparse.Namespace, config: Configuration) -> int:
    from .localization.database import TranslationDatabase
    from .localization.exporter import export_database
    from .localization.importer import import_rows, load_rows

    if args.action == "import":
        database = TranslationDatabase.load(args.database) if Path(args.database).is_file() else TranslationDatabase()
        stats = import_rows(database, load_rows(args.rows), keep_existing=not args.overwrite)
        database.save(args.database)
        print(stats.summary())
        return 0
    if args.action == "export":
        database = TranslationDatabase.load(args.database)
        count = export_database(database, args.output, fmt=args.format)
        print(f"exported {count} rows to {args.output}")
        return 0
    if args.action == "check":
        report = run_database_check(
            args.database, mes_directory=args.mes_dir, setstr_limit=args.setstr_limit or None
        )
        print(report.summary())
        for problem in report.problems[:40]:
            print(problem.format())
        if len(report.problems) > 40:
            print(f"... {len(report.problems) - 40} more problems")
        return 0 if report.ok else 1
    return 2


def _cmd_build(args: argparse.Namespace, config: Configuration) -> int:
    if args.stage:
        result = run_stage(args.source_dir, args.database, args.output_dir, config=config)
        print(f"staging: {result.summary()}")
        for problem in result.validation[:20]:
            print(f"  {problem}")
    else:
        report = run_rebuild(args.source_dir, args.database, args.output_dir, config=config)
        print(report.summary())
        for failure in report.failures[:20]:
            print(f"  {failure.file}: {'; '.join(failure.problems)}")
    skipped = report.skipped if not args.stage else result.report.skipped
    for file, row_id, reason in skipped[:20]:
        print(f"  skipped {row_id} in {file}: {reason}")
    return 0


def _cmd_validate(args: argparse.Namespace, config: Configuration) -> int:
    reports = run_validate(args.directory, config=config)
    if not reports:
        # An empty directory is not a clean directory: a release gate that
        # validated nothing must not report success.
        print(f"validate: no *.MES files in {args.directory}")
        return 1
    total_errors = 0
    for report in reports:
        errors = report.errors
        total_errors += len(errors)
        if errors or args.show_warnings:
            print(report.summary())
            for issue in report.issues:
                if issue.severity == "error" or args.show_warnings:
                    print(f"  {issue.format()}")
    print(f"files: {len(reports)}, errors: {total_errors}")
    return 0 if total_errors == 0 else 1


def _cmd_crx(args: argparse.Namespace, config: Configuration) -> int:
    if args.extract:
        from .formats.crx.extractor import extract_many

        files: list[Path] = []
        for raw_path in args.path:
            path = Path(raw_path)
            files.extend(sorted(path.glob("*.CRX")) if path.is_dir() else [path])
        written, failures = extract_many(files, args.extract)
        print(f"written: {written}, skipped: {len(failures)}")
        for path, reason in failures[:20]:
            print(f"  {path}: {reason}")
        return 0
    result = survey(args.path, recursive=args.recursive)
    for entry in result.entries:
        note = f" ({'; '.join(entry.notes)})" if entry.notes else ""
        print(f"{entry.path}  {entry.width}x{entry.height}  {entry.layout}  {entry.body_size} bytes{note}")
    for path, reason in result.failures:
        print(f"{path}  FAILED: {reason}")
    print(f"layouts: {result.layouts()}")
    return 0


def _cmd_pe(args: argparse.Namespace, config: Configuration) -> int:
    image = read_pe(args.path)
    printed = False
    if args.sections or not any([args.resources, args.strings, args.find]):
        print(pe_structure(image))
        printed = True
    if args.resources:
        if printed:
            print()
        leaves = list_resources(image)
        print(f"resources: {len(leaves)}")
        for leaf in leaves:
            print(f"  {leaf.type_name:<12} id {leaf.name_id:<5} rva {leaf.data_rva:#08x} size {leaf.size}")
        printed = True
    if args.strings:
        if printed:
            print()
        strings = scan_ascii(image)
        print(f"ascii strings: {len(strings)}")
        for item in strings[:200]:
            print(f"  {item.offset:#08x} {item.va if item.va is None else hex(item.va)} {item.text!r}")
        printed = True
    if args.find:
        if printed:
            print()
        offsets = search(image, args.find)
        print(f"{len(offsets)} occurrence(s) of {args.find!r}")
        for offset in offsets[:40]:
            va = image.offset_to_va(offset)
            print(f"  file {offset:#08x}  va {va:#x}" if va is not None else f"  file {offset:#08x}  va -")
    return 0


def _cmd_codec(args: argparse.Namespace, config: Configuration) -> int:
    stored = bytes.fromhex(args.stored) if args.action in {"decode", "roundtrip"} else b""
    if args.action == "decode":
        print(decode_text(stored))
        return 0
    if args.action == "encode":
        prepared = prepare_for_engine(args.text)
        bad = find_unencodable(prepared)
        for index, character in bad:
            print(f"unencodable at {index}: {character!r}", file=sys.stderr)
        print(encode_text(prepared).hex())
        return 0 if not bad else 1
    if args.action == "roundtrip":
        text = decode_text(stored)
        from .formats.mes.writer import _encode_segments

        reencoded = _encode_segments(text)
        print(f"text:      {text!r}")
        print(f"original:  {stored.hex()}")
        print(f"reencoded: {reencoded.hex()}")
        # Byte identity is not guaranteed: a payload can contain engine state
        # that decodes to a character the encoder intentionally renders
        # differently (for example an ASCII space widened to U+3000). The
        # meaningful check is that the payload stays within the engine limits.
        print(f"identical: {reencoded == stored}")
        print(f"payload bytes: {len(reencoded)}")
        return 0
    return 2


def _cmd_compare(args: argparse.Namespace, config: Configuration) -> int:
    if args.mes:
        result = compare_mes(args.left, args.right)
        print(result.summary())
        return 0 if not (result.opcode_mismatches or result.label_mismatches) else 1
    result = compare_bytes(args.left, args.right)
    print(result.summary())
    return 0 if result.identical else 1


def _cmd_opcodes(args: argparse.Namespace, config: Configuration) -> int:
    for info in known_opcodes():
        print(format_row(info))
    return 0


def _cmd_profiles(args: argparse.Namespace, config: Configuration) -> int:
    for profile_id in available_profiles():
        print(profile_id)
    return 0


HANDLERS = {
    "scan": _cmd_scan,
    "mes": _cmd_mes,
    "extract": _cmd_extract,
    "translate": _cmd_translate,
    "build": _cmd_build,
    "validate": _cmd_validate,
    "crx": _cmd_crx,
    "pe": _cmd_pe,
    "codec": _cmd_codec,
    "compare": _cmd_compare,
    "opcodes": _cmd_opcodes,
    "profiles": _cmd_profiles,
}


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    configure(args.verbose)
    config = _config(args)
    try:
        return HANDLERS[args.command](args, config)
    except Adv32Error as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
