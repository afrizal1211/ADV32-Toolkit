"""End-to-end rebuild: extract, import, build, verify, validate."""

from __future__ import annotations

from pathlib import Path

from adv32.extraction.dialogue import extract_directory
from adv32.extraction.metadata import extract_game
from adv32.formats.mes.reader import parse_bytes, read
from adv32.formats.mes.validator import validate
from adv32.localization.database import TranslationDatabase
from adv32.localization.importer import import_rows
from adv32.localization.models import make_id
from adv32.rebuilding.mes_builder import rebuild_directory
from adv32.rebuilding.resource_builder import stage_release

import support

TEXT = "Ｈｅｌｌｏ\u3000ｗｏｒｌｄ"


def make_game(directory: Path) -> Path:
    """One small game tree with a speaker row and a dialogue row."""
    directory.mkdir(parents=True, exist_ok=True)
    data = support.build_mes(
        [
            support.mes_param2(),
            support.mes_text_command(0x62, "Ｈｉｍａｒｉ"),
            support.mes_text_command(0x63, TEXT),
        ]
    )
    path = directory / "SCENE.MES"
    path.write_bytes(data)
    return path


def test_extract_then_translate_round_trip(tmp_path):
    source = tmp_path / "src"
    original = make_game(source)
    rows = extract_directory(source)
    assert [row.source for row in rows] == ["Ｈｉｍａｒｉ", TEXT]

    database = TranslationDatabase()
    import_rows(database, rows)
    target = rows[1]
    stored = database.get(make_id("SCENE.MES", target.command_index))
    stored.translation = "Ｇｏｏｄ\u3000ｍｏｒｎｉｎｇ"
    stored.status = "translated"

    output = tmp_path / "out"
    report = rebuild_directory(source, database, output_dir=output)
    assert report.failures == []
    assert report.applied == 1
    rebuilt = read(output / "SCENE.MES")
    assert rebuilt.commands[target.command_index].text == "Ｇｏｏｄ\u3000ｍｏｒｎｉｎｇ"
    # The untouched speaker row keeps its original bytes and text.
    assert rebuilt.commands[1].text == "Ｈｉｍａｒｉ"
    assert validate(rebuilt).ok


def test_rebuild_leaves_the_source_untouched(tmp_path):
    source = tmp_path / "src"
    original = make_game(source)
    before = original.read_bytes()
    rows = extract_directory(source)
    database = TranslationDatabase()
    import_rows(database, rows)
    rebuild_directory(source, database, output_dir=tmp_path / "out")
    assert original.read_bytes() == before


def test_output_directory_must_differ_from_source(tmp_path):
    source = tmp_path / "src"
    make_game(source)
    import pytest

    from adv32.utils.errors import RebuildError

    with pytest.raises(RebuildError):
        rebuild_directory(source, TranslationDatabase(), output_dir=source)


def test_a_row_with_a_stale_source_is_skipped(tmp_path):
    source = tmp_path / "src"
    make_game(source)
    rows = extract_directory(source)
    database = TranslationDatabase()
    import_rows(database, rows)
    stale = database.get(make_id("SCENE.MES", rows[1].command_index))
    stale.source = "ｄｉｆｆｅｒｅｎｔ"
    stale.translation = "ｓｔｉｌｌ\u3000ａｐｐｌｉｅｄ？"
    stale.status = "translated"

    report = rebuild_directory(source, database, output_dir=tmp_path / "out")
    assert report.applied == 0
    assert [reason for _file, _row, reason in report.skipped] == ["source text changed"]


def test_oversized_translation_is_reported_not_written(tmp_path):
    source = tmp_path / "src"
    make_game(source)
    rows = extract_directory(source)
    database = TranslationDatabase()
    import_rows(database, rows)
    target = database.get(make_id("SCENE.MES", rows[1].command_index))
    target.translation = "Ａ" * 300
    target.status = "translated"

    report = rebuild_directory(source, database, output_dir=tmp_path / "out")
    assert len(report.failures) == 1
    assert "engine limit" in report.failures[0].problems[0]
    assert not (tmp_path / "out" / "SCENE.MES").exists()


def test_stage_release_validates_what_it_wrote(tmp_path):
    source = tmp_path / "src"
    make_game(source)
    (source / "UNTOUCHED.MES").write_bytes(support.build_mes([support.mes_text_command(0x63, "Ｋｅｐｔ")]))
    rows = extract_directory(source)
    database = TranslationDatabase()
    import_rows(database, rows)
    target = database.get(make_id("SCENE.MES", rows[1].command_index))
    target.translation = "Ｇｏｏｄ\u3000ｍｏｒｎｉｎｇ"
    target.status = "translated"
    result = stage_release(source, database, tmp_path / "stage")
    assert result.ok
    staged = sorted(entry["file"] for entry in result.manifest)
    # Staging must be deployable: an untouched script is copied, not omitted.
    assert staged == ["SCENE.MES", "UNTOUCHED.MES"]
    assert all(len(entry["sha256"]) == 64 for entry in result.manifest)


def test_rebuild_of_a_translation_at_the_size_limit_is_accepted(tmp_path):
    limit = 260
    # Each full-width character is two bytes, so 130 fill the payload exactly.
    text = "Ａ" * (limit // 2)
    source = tmp_path / "src"
    make_game(source)
    rows = extract_directory(source)
    database = TranslationDatabase()
    import_rows(database, rows)
    target = database.get(make_id("SCENE.MES", rows[1].command_index))
    target.translation = text
    target.status = "translated"

    report = rebuild_directory(source, database, output_dir=tmp_path / "out")
    assert report.failures == []
    assert read(tmp_path / "out" / "SCENE.MES").commands[rows[1].command_index].text == text


def test_undecodable_payloads_are_reported_not_translated(tmp_path):
    # These bytes are not valid CP932, so the row must not reach a translator.
    source = tmp_path / "src"
    source.mkdir()
    broken = bytes((0x63, 0x68, 0x6D, 0x00))  # 'hm' obfuscated: invalid pair
    (source / "BROKEN.MES").write_bytes(
        support.build_mes([support.mes_nop(), broken])
    )
    bundle = extract_game(source)
    assert bundle.dialogue == []
    assert bundle.undecodable == [("BROKEN.MES", 1)]
