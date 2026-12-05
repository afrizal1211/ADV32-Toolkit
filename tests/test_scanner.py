"""File detection, confidence levels and the directory inventory."""

from __future__ import annotations

from pathlib import Path

import support
from adv32.formats.base import Confidence
from adv32.scanner.file_detector import detect_file
from adv32.scanner.game_scanner import scan_game
from adv32.scanner.signatures import is_pe, looks_like_mes, probe


def test_crx_magic_is_detected(tmp_path):
    path = tmp_path / "image.CRX"
    path.write_bytes(support.build_crx(4, 3))
    verdict = detect_file(path)
    assert verdict.format_id == "CRX"
    assert verdict.confidence is Confidence.CONFIRMED


def test_mes_structure_is_detected_even_without_the_extension(tmp_path):
    path = tmp_path / "script.bin"
    path.write_bytes(support.build_mes([support.mes_nop()]))
    verdict = detect_file(path)
    assert verdict.format_id == "MES"
    assert verdict.confidence is Confidence.PROBABLE


def test_extension_alone_is_only_a_candidate(tmp_path):
    path = tmp_path / "fake.CRX"
    path.write_bytes(b"not a container at all")
    verdict = detect_file(path)
    assert verdict.format_id == "CRX?"
    assert verdict.confidence is Confidence.CANDIDATE


def test_unknown_file_is_labelled_unknown(tmp_path):
    path = tmp_path / "mystery.dat"
    path.write_bytes(bytes(range(64)))
    verdict = detect_file(path)
    assert verdict.confidence is Confidence.UNKNOWN


def test_mz_alone_is_not_a_pe():
    assert is_pe(b"MZ" + bytes(200)) is False
    assert is_pe(support.build_pe()) is True


def test_mes_probe_rejects_an_implausible_label_count():
    assert looks_like_mes(b"\xff\xff\x00\x00" + bytes(40)) is False


def test_probe_reports_every_matching_signature():
    formats = {item.format_id for item in probe(support.build_crx(2, 2))}
    assert "CRX" in formats


def test_scan_groups_by_category_and_marks_duplicates(tmp_path):
    (tmp_path / "a.CRX").write_bytes(support.build_crx(4, 3))
    (tmp_path / "b.CRX").write_bytes(support.build_crx(4, 3))
    (tmp_path / "script.MES").write_bytes(support.build_mes([support.mes_nop()]))
    (tmp_path / "readme.txt").write_bytes(b"hello")

    inventory = scan_game(tmp_path)
    counts = inventory.counts_by("category")
    assert counts["graphics"] == 2
    assert counts["mes"] == 1
    # The second copy of identical bytes is reported, the first is not.
    assert [entry.relative_path for entry in inventory.duplicates()] == ["b.CRX"]


def test_scan_skips_nested_directories_when_asked(tmp_path):
    nested = tmp_path / "nested"
    nested.mkdir()
    (nested / "a.CRX").write_bytes(support.build_crx(4, 3))
    (tmp_path / "b.CRX").write_bytes(support.build_crx(5, 3))
    flat = scan_game(tmp_path, recursive=False)
    assert [entry.relative_path for entry in flat.entries] == ["b.CRX"]


def test_inventory_json_is_written(tmp_path):
    import json

    (tmp_path / "game" / "a.CRX").parent.mkdir()
    (tmp_path / "game" / "a.CRX").write_bytes(support.build_crx(4, 3))
    target = tmp_path / "inventory.json"
    scan_game(tmp_path / "game").write_json(target)
    payload = json.loads(target.read_text(encoding="utf-8"))
    assert payload["total_files"] == 1
    assert payload["entries"][0]["relative_path"] == "a.CRX"
