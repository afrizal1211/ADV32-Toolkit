"""CLI surface: every subcommand runs and reports, none crashes."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from adv32.cli import main

import support


def run(capsys, *argv: str) -> tuple[int, str]:
    code = main(list(argv))
    return code, capsys.readouterr().out


@pytest.fixture
def game(tmp_path: Path) -> Path:
    root = tmp_path / "game"
    root.mkdir()
    (root / "SCENE.MES").write_bytes(
        support.build_mes(
            [
                support.mes_text_command(0x62, "Ｈｉｍａｒｉ"),
                support.mes_text_command(0x63, "Ｈｅｌｌｏ\u3000ｗｏｒｌｄ"),
            ]
        )
    )
    (root / "IMG.CRX").write_bytes(support.build_crx(4, 3))
    (root / "GAME.exe").write_bytes(support.build_pe())
    return root


def test_scan_reports_counts(capsys, game):
    code, out = run(capsys, "scan", str(game))
    assert code == 0
    assert "graphics: 1" in out
    assert "mes: 1" in out


def test_scan_writes_inventory(capsys, game, tmp_path):
    target = tmp_path / "inventory.json"
    code, _out = run(capsys, "scan", str(game), "--output", str(target))
    assert code == 0
    assert json.loads(target.read_text(encoding="utf-8"))["total_files"] == 3


def test_mes_structure_defaults_to_the_summary(capsys, game):
    code, out = run(capsys, "mes", str(game / "SCENE.MES"))
    assert code == 0
    assert "commands" in out
    assert "label count" in out


def test_mes_index_prints_one_command(capsys, game):
    code, out = run(capsys, "mes", str(game / "SCENE.MES"), "--index", "1")
    assert code == 0
    assert "command 1" in out
    assert "Ｈｅｌｌｏ" in out


def test_mes_text_only_lists_dialogue(capsys, game):
    code, out = run(capsys, "mes", str(game / "SCENE.MES"), "--text-only")
    assert code == 0
    assert "Ｈｅｌｌｏ" in out


def test_extract_writes_rows(capsys, game, tmp_path):
    target = tmp_path / "rows.jsonl"
    code, out = run(capsys, "extract", str(game), "--output", str(target))
    assert code == 0
    assert "dialogue_rows: 2" in out
    assert len(target.read_text(encoding="utf-8").splitlines()) == 2


def test_build_and_validate_from_the_cli(capsys, game, tmp_path):
    rows = tmp_path / "rows.jsonl"
    database = tmp_path / "db.jsonl"
    output = tmp_path / "out"
    run(capsys, "extract", str(game), "--output", str(rows))
    run(capsys, "translate", "import", str(rows), "--database", str(database))
    # A build only writes files that apply a translation, so give it one.
    lines = [json.loads(line) for line in database.read_text(encoding="utf-8").splitlines()]
    lines[1]["en"] = "Ｇｏｏｄ\u3000ｍｏｒｎｉｎｇ"
    database.write_text("\n".join(json.dumps(line, ensure_ascii=False) for line in lines) + "\n", encoding="utf-8")
    code, out = run(capsys, "build", str(game), str(database), str(output))
    assert code == 0
    assert "written: 1" in out
    code, out = run(capsys, "validate", str(output))
    assert code == 0
    assert "errors: 0" in out


def test_translate_check_reports_a_clean_database(capsys, tmp_path):
    database = tmp_path / "db.jsonl"
    database.write_text("", encoding="utf-8")
    code, out = run(capsys, "translate", "check", str(database))
    assert code == 0
    assert "errors: 0" in out


def test_validate_fails_when_it_found_nothing(capsys, tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    code, out = run(capsys, "validate", str(empty))
    assert code == 1
    assert "no *.MES files" in out


def test_codec_encode_and_decode_agree(capsys):
    code, encoded = run(capsys, "codec", "encode", "Hello")
    assert code == 0
    stored = encoded.strip()
    code, decoded = run(capsys, "codec", "decode", stored)
    assert code == 0
    assert "Ｈｅｌｌｏ" in decoded


def test_codec_roundtrip_reports_payload_size(capsys):
    code, out = run(capsys, "codec", "roundtrip", "1a2b3c")
    assert code == 0
    assert "payload bytes" in out


def test_crx_survey_and_extract(capsys, game, tmp_path):
    code, out = run(capsys, "crx", str(game / "IMG.CRX"))
    assert code == 0
    assert "4x3" in out
    code, out = run(capsys, "crx", str(game / "IMG.CRX"), "--extract", str(tmp_path / "png"))
    assert code == 0
    assert (tmp_path / "png" / "IMG.png").is_file()


def test_pe_sections_and_resources(capsys, game):
    code, out = run(capsys, "pe", str(game / "GAME.exe"), "--sections")
    assert code == 0
    assert ".text" in out


def test_compare_reports_identical_files(capsys, tmp_path):
    path = tmp_path / "a.CRX"
    path.write_bytes(support.build_crx(4, 3))
    code, out = run(capsys, "compare", str(path), str(path))
    assert code == 0
    assert "0 regions" in out


def test_compare_mes_reports_text_changes(capsys, game, tmp_path):
    left = game / "SCENE.MES"
    right = tmp_path / "OTHER.MES"
    right.write_bytes(
        support.build_mes(
            [
                support.mes_text_command(0x62, "Ｈｉｍａｒｉ"),
                support.mes_text_command(0x63, "Ｄｉｆｆｅｒｅｎｔ"),
            ]
        )
    )
    code, out = run(capsys, "compare", str(left), str(right), "--mes")
    assert code == 0
    assert "2 -> 2 commands" in out
    assert "text changes: 1" in out


def test_opcodes_and_profiles_are_listed(capsys):
    code, out = run(capsys, "opcodes")
    assert code == 0
    assert "0x63" in out
    code, out = run(capsys, "profiles")
    assert code == 0
    assert "dsif_adv32" in out


def test_version_flag_exits_cleanly(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
