"""Storage transform and control-code handling."""

from __future__ import annotations

import pytest

from adv32.codecs.control_codes import (
    encode_code,
    find_codes,
    leading_codes,
    split_segments,
    strip_codes,
)
from adv32.codecs.shift_codec import decode_bytes, decode_text, encode_bytes, encode_text
from adv32.codecs.text_transform import prepare_for_engine, to_fullwidth, to_halfwidth


def test_offset_is_reversible_for_every_byte():
    raw = bytes(range(256))
    assert decode_bytes(encode_bytes(raw)) == raw


def test_decode_text_undoes_offset_and_cp932():
    assert decode_text(encode_text("テスト")) == "テスト"


def test_ascii_space_is_stored_as_fullwidth_space():
    # A stored 0x04 byte means '$' to the engine, so a literal space cannot be
    # stored narrow.
    assert b"\x04" not in encode_text(prepare_for_engine("a b"))
    assert decode_text(encode_text(prepare_for_engine("a b"))) == "ａ\u3000ｂ"


def test_linebreak_token_round_trips_as_two_bytes():
    stored = encode_text("$n")
    assert stored == b"\x04\x4e"
    assert decode_text(stored) == "$n"


def test_dollar_n_inside_text_keeps_its_bytes():
    # prepare_for_engine alone would widen the 'n' to a full-width glyph, so the
    # line break is only safe when the code splitter keeps it whole.
    from adv32.formats.mes.writer import _encode_segments

    stored = _encode_segments("ａ$nｂ")
    assert b"\x04\x4e" in stored
    assert decode_text(stored) == "ａ$nｂ"


def test_control_byte_below_space_survives_the_walk():
    # A standalone stored 0x04 is the engine's '$' glyph, not a delta of a
    # space, so the walk must copy it one byte at a time instead of pairing it
    # with the following byte.
    # 0x04 -> '$' and 0x5d -> '}': each stored byte stands alone.
    assert decode_text(b"\x04") == "$"
    assert decode_text(b"\x04\x5d") == "$}"


@pytest.mark.parametrize(
    "text",
    ["@b1", "@t38", "@se364", "@muf100", "$n", "@n"],
)
def test_codes_are_found_wherever_they_sit(text):
    assert [code.text for code in find_codes(f"ｘ{text}ｙ")] == [text]


def test_code_is_stored_as_characters_minus_offset():
    assert encode_code("@b1") == bytes((0x20, 0x42, 0x11))


def test_strip_removes_codes_but_keeps_text():
    assert strip_codes("@re1Ｈｅｌｌｏ@n") == "Ｈｅｌｌｏ"


def test_leading_codes_stops_at_the_first_body_character():
    assert leading_codes("@b1@w1Ｈｉ@n") == ("@b1@w1", "Ｈｉ@n")


def test_split_segments_preserves_order():
    assert split_segments("ａ@b1ｂ") == [(False, "ａ"), (True, "@b1"), (False, "ｂ")]


def test_to_fullwidth_leaves_literal_at_and_dollar_narrow():
    assert to_fullwidth("@$") == "@$"
    assert to_fullwidth("A") == "Ａ"


def test_to_halfwidth_is_the_inverse_for_ascii_forms():
    assert to_halfwidth("ＡＢ\u3000Ｃ") == "AB C"
