"""Opcode reference data.

This module holds description text and lookups only. Interpretation happens in
:mod:`adv32.formats.mes.context`, because at least one opcode is
position-dependent and a flat table would be wrong.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class OpcodeInfo:
    opcode: int
    kind: str
    mnemonic: str
    summary: str
    contextual: bool = False


_REPEATED_WORD_COMMAND = "Repeated 4-word argument block (opcode, then four little-endian u16 values)."
_PLAIN_STRING = "NUL-terminated plain CP932 string: not obfuscated."
_TEXT = "NUL-terminated obfuscated CP932 text: stored bytes are CP932 minus 0x20."

_TABLE: dict[int, OpcodeInfo] = {
    0x00: OpcodeInfo(0x00, "nop", "nop", "Single-byte no-op / padding."),
    0x01: OpcodeInfo(0x01, "param2", "param", "Opcode plus two u8 arguments."),
    0x20: OpcodeInfo(0x20, "param2", "param", "Opcode plus two u8 arguments."),
    0x39: OpcodeInfo(0x39, "paramstr", "pstr", "Opcode then a u8 selector then plain CP932 text."),
    0x41: OpcodeInfo(0x41, "str", "str", _PLAIN_STRING),
    0x42: OpcodeInfo(0x42, "str", "str", _PLAIN_STRING),
    0x50: OpcodeInfo(0x50, "str", "str", _PLAIN_STRING),
    0x55: OpcodeInfo(0x55, "str", "label", "Choice label key. Selects one branch of a choice block."),
    0x5E: OpcodeInfo(0x5E, "str", "str", _PLAIN_STRING),
    0x5F: OpcodeInfo(0x5F, "text", "text", _TEXT),
    0x60: OpcodeInfo(0x60, "text", "text", _TEXT),
    0x61: OpcodeInfo(0x61, "text", "text", _TEXT),
    0x62: OpcodeInfo(0x62, "text", "speaker", "Speaker name slot: NUL-terminated obfuscated CP932."),
    0x63: OpcodeInfo(0x63, "text", "dialogue", "Dialogue or narration body: NUL-terminated obfuscated CP932."),
    0x64: OpcodeInfo(
        0x64,
        "words4",
        "word4",
        _REPEATED_WORD_COMMAND + " After a 0x55 label command it instead carries the choice text.",
        contextual=True,
    ),
}


def describe(opcode: int) -> OpcodeInfo | None:
    return _TABLE.get(opcode)


def known_opcodes() -> list[OpcodeInfo]:
    return sorted(_TABLE.values(), key=lambda info: info.opcode)


def format_row(info: OpcodeInfo) -> str:
    flag = "  context-dependent" if info.contextual else ""
    return f"{info.opcode:#04x}  {info.kind:<11} {info.mnemonic:<8} {info.summary}{flag}"
