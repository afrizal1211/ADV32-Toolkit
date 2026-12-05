"""Translation database, importer, exporter and source guards."""

from __future__ import annotations

import json

import pytest

from adv32.formats.mes.reader import parse_bytes
from adv32.localization.database import DuplicateKeyError, TranslationDatabase
from adv32.localization.exporter import export_database, write_jsonl
from adv32.localization.importer import import_rows, load_rows, rows_to_records
from adv32.localization.models import (
    STATUS_EMPTY,
    STATUS_PENDING,
    STATUS_TRANSLATED,
    TranslationRow,
    make_id,
)
from adv32.localization.source_guards import check
from adv32.localization.validator import validate_database

import support


def make_row(
    command_index: int = 3,
    *,
    source: str = "ＪＰ",
    translation: str = "",
    offset: int = 0,
) -> TranslationRow:
    return TranslationRow(
        id=make_id("A.MES", command_index),
        type="mes_text",
        file="A.MES",
        command_index=command_index,
        offset=offset,
        opcode=0x63,
        kind="text",
        source=source,
        translation=translation,
    )


def test_duplicate_id_is_refused():
    database = TranslationDatabase()
    database.add(make_row(1))
    with pytest.raises(DuplicateKeyError):
        database.add(make_row(1))


def test_replace_flag_allows_an_update():
    database = TranslationDatabase()
    database.add(make_row(1, translation="Ａ"))
    database.add(make_row(1, translation="Ｂ"), replace=True)
    assert database.get(make_id("A.MES", 1)).translation == "Ｂ"


def test_save_and_load_round_trip(tmp_path):
    database = TranslationDatabase()
    database.add(make_row(1, translation="Ｈｅｌｌｏ",))
    path = tmp_path / "db.jsonl"
    database.save(path)
    loaded = TranslationDatabase.load(path)
    assert loaded.get(make_id("A.MES", 1)).translation == "Ｈｅｌｌｏ"


def test_import_keeps_existing_translations_by_default():
    database = TranslationDatabase()
    database.add(make_row(1, translation="ＫＥＰＴ"))
    from adv32.extraction.dialogue import TextRow

    rows = [TextRow("A.MES", 1, 0, 0x63, "text", "ＪＰ", translation="ＮＥＷ")]
    stats = import_rows(database, rows, keep_existing=True)
    assert database.get(make_id("A.MES", 1)).translation == "ＫＥＰＴ"
    assert stats.skipped == 1


def test_import_overwrites_when_asked():
    database = TranslationDatabase()
    database.add(make_row(1, translation="ＯＬＤ"))
    from adv32.extraction.dialogue import TextRow

    rows = [TextRow("A.MES", 1, 0, 0x63, "text", "ＪＰ", translation="ＮＥＷ")]
    import_rows(database, rows, keep_existing=False)
    assert database.get(make_id("A.MES", 1)).translation == "ＮＥＷ"


def test_import_fills_an_empty_row_even_when_keeping_existing():
    # Round-tripping a half-translated database must not drop the rows that were
    # filled in between the two passes.
    database = TranslationDatabase()
    database.add(make_row(1, translation=""))
    from adv32.extraction.dialogue import TextRow

    rows = [TextRow("A.MES", 1, 0, 0x63, "text", "ＪＰ", translation="ＮＥＷ")]
    stats = import_rows(database, rows, keep_existing=True)
    assert database.get(make_id("A.MES", 1)).translation == "ＮＥＷ"
    assert stats.updated == 1


def test_jsonl_export_and_reload_preserves_rows(tmp_path):
    database = TranslationDatabase()
    database.add(make_row(1, translation="Ａ"))
    rows = rows_to_records(list(database))
    path = tmp_path / "rows.jsonl"
    assert write_jsonl(rows, path) == 1
    reloaded = load_rows(path)
    assert reloaded[0].source == "ＪＰ"
    assert reloaded[0].translation == "Ａ"


def test_json_export_is_valid(tmp_path):
    database = TranslationDatabase()
    database.add(make_row(1))
    path = tmp_path / "db.json"
    export_database(database, path, fmt="json")
    assert json.loads(path.read_text(encoding="utf-8"))[0]["file"] == "A.MES"


def test_guard_passes_for_the_matching_source():
    mes = parse_bytes(support.build_mes([support.mes_text_command(0x63, "ＪＰ")]))
    row = make_row(0, source="ＪＰ", offset=mes.commands[0].offset)
    assert check(row, mes.commands[0])


def test_guard_refuses_a_moved_command():
    mes = parse_bytes(support.build_mes([support.mes_text_command(0x63, "ＪＰ")]))
    row = make_row(0, source="ＪＰ", offset=0)
    result = check(row, mes.commands[0])
    assert not result
    assert result.reason.startswith("offset ")


def test_guard_refuses_a_changed_source():
    mes = parse_bytes(support.build_mes([support.mes_text_command(0x63, "ＤＩＦＦＥＲＥＮＴ")]))
    row = make_row(0, source="ＪＰ", offset=mes.commands[0].offset)
    result = check(row, mes.commands[0])
    assert not result
    assert result.reason == "source text changed"


def test_guard_refuses_a_different_opcode():
    mes = parse_bytes(support.build_mes([support.mes_text_command(0x62, "ＪＰ")]))
    row = make_row(0, source="ＪＰ", offset=mes.commands[0].offset)
    result = check(row, mes.commands[0])
    assert not result
    assert result.reason.startswith("opcode ")


def test_guard_tolerates_replacement_characters():
    mes = parse_bytes(support.build_mes([support.mes_text_command(0x63, "ＪＰ")]))
    row = make_row(0, source="Ｊ\ufffdＰ", offset=mes.commands[0].offset)
    assert check(row, mes.commands[0])


def test_database_check_reports_oversized_payload():
    database = TranslationDatabase()
    database.add(make_row(1, translation="Ａ" * 400,))
    report = validate_database(database, setstr_limit=260)
    assert [problem.code for problem in report.errors] == ["payload-over-limit"]


def test_database_check_flags_an_empty_translated_row():
    database = TranslationDatabase()
    row = make_row(1)
    row.status = STATUS_TRANSLATED
    database.add(row)
    report = validate_database(database)
    assert [problem.code for problem in report.errors] == ["empty-translation"]


def test_database_check_warns_when_codes_are_dropped():
    database = TranslationDatabase()
    database.add(make_row(1, source="@b1ＪＰ", translation="ＪＰ"))
    report = validate_database(database)
    assert [problem.code for problem in report.problems] == ["codes-dropped"]
    assert report.ok


def test_database_check_rejects_unencodable_characters():
    database = TranslationDatabase()
    database.add(make_row(1, translation="emoji \U0001F600"))
    report = validate_database(database)
    assert any(problem.code == "unencodable" for problem in report.errors)


def test_database_check_accepts_a_clean_database():
    database = TranslationDatabase()
    database.add(make_row(1, translation="Ｆｉｎｅ"))
    report = validate_database(database, setstr_limit=260)
    assert report.ok
    assert report.problems == []
    assert report.max_payload > 0
