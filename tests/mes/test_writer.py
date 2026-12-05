"""Writer fidelity: an untouched command must re-encode to its own bytes."""

from __future__ import annotations

import pytest

from adv32.codecs.shift_codec import decode_text
from adv32.formats.mes.reader import parse_bytes
from adv32.formats.mes.writer import _encode_segments, build_bytes, encode_command_text
from adv32.utils.errors import RebuildError

import support


TEXTS = [
    "Ｈｅｌｌｏ\u3000ｗｏｒｌｄ",
    "「Ｙｅｓ．」",
    "@b1@re2Ｗａｉｔ．@n\nＮｅｘｔ\u3000ｐａｇｅ．",
    "ａ$nｂ",
    "≠戟@ｓｐｅｅｄ\u3000ｐｒｅｖｉｅｗ．",
    "＂Ｑｕｏｔｅｄ＂",
]


@pytest.mark.parametrize("text", TEXTS)
def test_encode_decode_is_stable(text):
    assert decode_text(_encode_segments(text)) == text


def test_plain_string_commands_stay_narrow():
    # Widening a label key would break the lookup the engine performs on it.
    mes = parse_bytes(
        support.build_mes([support.mes_param2(), support.mes_plain_command(0x55, "label01")])
    )
    command = mes.commands[1]
    command.text = "label01"
    command.context["text_changed"] = True
    assert encode_command_text(command, "label01") == b"label01"


def test_rebuild_rebases_label_offsets():
    mes = parse_bytes(
        support.build_mes(
            [
                support.mes_text_command(0x63, "Ｓｈｏｒｔ"),
                support.mes_param2(),
                support.mes_text_command(0x63, "Ｌｏｎｇｅｒ\u3000ｌｉｎｅ\u3000ｈｅｒｅ"),
            ],
            labels=[(3, 0, 1), (18, 0, 2)],
        )
    )
    mes.commands[0].text = "Ｍｕｃｈ\u3000ｌｏｎｇｅｒ\u3000ｎｏｗ"
    mes.commands[0].context["text_changed"] = True
    rebuilt = parse_bytes(build_bytes(mes))
    offsets = {command.offset for command in rebuilt.commands}
    for label in rebuilt.labels:
        assert label.offset in offsets


def test_payload_over_limit_is_refused():
    mes = parse_bytes(support.build_mes([support.mes_text_command(0x63, "Ａ")]))
    command = mes.commands[0]
    with pytest.raises(RebuildError):
        encode_command_text(command, "Ａ" * 300, setstr_limit=260)


def test_stored_nul_is_refused():
    # A NUL would terminate the string early, silently truncating a label.
    mes = parse_bytes(
        support.build_mes([support.mes_param2(), support.mes_plain_command(0x55, "label01")])
    )
    with pytest.raises(RebuildError):
        encode_command_text(mes.commands[1], "label\x0001")


def test_unchanged_commands_keep_their_original_bytes():
    # A command the user never touched is written from its raw bytes even when
    # its decoded text would re-encode differently.
    data = support.build_mes(
        [support.mes_text_command(0x63, "Ａ"), support.mes_text_command(0x62, "Ｂ")]
    )
    mes = parse_bytes(data)
    mes.commands[0].text = "Ｃ"
    mes.commands[0].context["text_changed"] = True
    rebuilt = build_bytes(mes)
    assert mes.commands[1].raw in rebuilt
