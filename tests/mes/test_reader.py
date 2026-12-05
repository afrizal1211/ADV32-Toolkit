"""MES parsing, context rules and byte-exact round-trip."""

from __future__ import annotations

import struct

import pytest

from adv32.formats.mes.reader import parse_bytes, read, validate_command_stream
from adv32.utils.errors import FormatError

import support


def test_command_stream_is_walked_without_gaps():
    data = support.build_mes(
        [
            support.mes_param2(),
            support.mes_text_command(0x63, "Ｈｅｌｌｏ"),
            support.mes_words4(),
            support.mes_nop(),
        ]
    )
    mes = parse_bytes(data)
    assert [command.kind for command in mes.commands] == ["param2", "text", "words4", "nop"]
    assert validate_command_stream(mes) == []


def test_unmodified_file_round_trips_byte_for_byte():
    data = support.build_mes(
        [
            support.mes_param2(),
            support.mes_text_command(0x62, "Ｈｉｍａｒｉ"),
            support.mes_text_command(0x63, "「Ｈｕｈ？」"),
            support.mes_plain_command(0x55, "label01"),
            support.mes_text_command(0x64, "Ｃｈｏｉｃｅ"),
            support.mes_words4(),
        ],
        labels=[(3, 0, 1), (12, 0, 2)],
    )
    mes = parse_bytes(data)
    from adv32.formats.mes.writer import build_bytes

    assert build_bytes(mes) == data


def test_opcode_0x64_after_a_0x55_label_is_choice_text():
    data = support.build_mes(
        [
            support.mes_plain_command(0x55, "label01"),
            support.mes_text_command(0x64, "Ｏｐｔｉｏｎ"),
        ]
    )
    mes = parse_bytes(data)
    assert mes.commands[1].kind == "choice_text"
    assert mes.commands[1].text == "Ｏｐｔｉｏｎ"
    assert mes.commands[1].confidence == "confirmed"


def test_opcode_0x64_elsewhere_stays_a_word_command():
    data = support.build_mes(
        [
            support.mes_nop(),
            support.mes_words4(0x64, (1, 2, 3, 4)),
        ]
    )
    mes = parse_bytes(data)
    assert mes.commands[1].kind == "words4"
    assert mes.commands[1].length == 9
    assert mes.commands[1].text is None


def test_context_rule_does_not_shift_command_indices():
    with_choice = parse_bytes(
        support.build_mes([support.mes_plain_command(0x55, "k"), support.mes_text_command(0x64, "Ａ")])
    )
    without_choice = parse_bytes(
        support.build_mes([support.mes_words4(0x64, (1, 2, 3, 4)), support.mes_nop()])
    )
    assert len(with_choice.commands) == 2
    assert len(without_choice.commands) == 2


def test_choice_text_is_not_reinterpreted_without_its_label():
    # A 0x64 that follows anything other than 0x55 keeps the flat meaning even
    # when its payload would decode as valid text.
    data = support.build_mes([support.mes_nop(), support.mes_words4(0x64, (1, 2, 3, 4))])
    mes = parse_bytes(data)
    assert mes.commands[1].kind == "words4"


def test_truncated_command_raises_instead_of_dropping_bytes():
    data = support.build_mes([support.mes_param2()])[:-1]
    with pytest.raises(FormatError):
        parse_bytes(data)


def test_unterminated_string_raises():
    data = support.build_mes([b"\x55label"])
    with pytest.raises(FormatError):
        parse_bytes(data)


def test_label_offsets_are_rebased_onto_the_code_section():
    data = support.build_mes([support.mes_nop(), support.mes_nop()], labels=[(1, 0, 7)])
    mes = parse_bytes(data)
    assert mes.labels.labels[0].offset == 1
    assert mes.labels.labels[0].label_id == 7


def test_four_byte_label_dialect_is_detected():
    commands = [support.mes_nop(), support.mes_text_command(0x63, "Ａ")]
    header = struct.pack("<I", 1) + struct.pack("<I", 1)
    data = header + support.VERSION_PREFIX + b"".join(commands)
    mes = parse_bytes(data)
    assert mes.header.six_byte_labels is False
    assert mes.labels.labels[0].label_id == 0


def test_speaker_and_dialogue_slots_are_distinct():
    data = support.build_mes(
        [
            support.mes_text_command(0x62, "Ｈｉｍａｒｉ"),
            support.mes_text_command(0x63, "「Ｙｅｓ．」"),
        ]
    )
    mes = parse_bytes(data)
    assert mes.commands[0].opcode == 0x62
    assert mes.commands[1].opcode == 0x63
    assert [command.text for command in mes.dialogue_commands] == ["Ｈｉｍａｒｉ", "「Ｙｅｓ．」"]
