"""MES writer.

Only commands flagged as edited are re-encoded. Everything else is written from
its original bytes, so an unmodified file round-trips byte-for-byte even when
the parser only partially understands it.
"""

from __future__ import annotations

import struct

from ...codecs.shift_codec import encode_text
from ...codecs.control_codes import CODE_PATTERN, encode_code
from ...codecs.cp932 import encode as cp932_encode
from ...codecs.text_transform import prepare_for_engine
from ...utils.errors import RebuildError
from .commands import Command
from .reader import MesFile


def _encode_segments(text: str) -> bytes:
    """Encode a display string, keeping inline ``@`` codes single-byte."""
    out = bytearray()
    position = 0
    for match in CODE_PATTERN.finditer(text):
        literal = text[position : match.start()]
        if literal:
            out += encode_text(prepare_for_engine(literal))
        out += encode_code(match.group(0))
        position = match.end()
    tail = text[position:]
    if tail:
        out += encode_text(prepare_for_engine(tail))
    return bytes(out)


def encode_command_text(command: Command, text: str, *, setstr_limit: int | None = None) -> bytes:
    """Return the stored payload for ``text`` in ``command``'s slot."""
    if command.kind in {"text", "choice_text"}:
        payload = _encode_segments(text)
    else:
        # Plain string commands (labels, keys, selectors) store ordinary narrow
        # CP932. Widening them to full-width would inflate every label and break
        # the keys the engine looks up.
        payload = cp932_encode(text)
    if b"\x00" in payload:
        raise RebuildError(f"command {command.index}: encoded text contains a NUL byte")
    if setstr_limit is not None and len(payload) > setstr_limit:
        raise RebuildError(
            f"command {command.index}: encoded payload is {len(payload)} bytes, "
            f"engine limit is {setstr_limit}"
        )
    return payload


def build_code(mes: MesFile) -> bytes:
    """Assemble the code section and update label offsets in place."""
    if mes.profile is None:
        raise RebuildError("cannot rebuild without a profile")
    limit = mes.profile.setstr_limit
    new_code = bytearray(mes.code[: mes.profile.header_size])
    old_to_new: dict[int, int] = {}

    for command in mes.commands:
        old_to_new[command.offset] = len(new_code)
        changed = command.context.get("text_changed")
        if not changed or command.text is None:
            new_code += command.raw
            continue
        payload = encode_command_text(command, command.text, setstr_limit=limit)
        if command.prefix_byte is not None:
            new_code.append(command.opcode)
            new_code.append(command.prefix_byte)
        else:
            new_code.append(command.opcode)
        new_code += payload
        new_code.append(0)

    for label in mes.labels:
        if label.offset in old_to_new:
            label.offset = old_to_new[label.offset]
    mes.code = bytes(new_code)
    return mes.code


def build_bytes(mes: MesFile) -> bytes:
    """Serialize the whole file."""
    build_code(mes)
    header = bytearray()
    header += struct.pack("<I", len(mes.labels))
    for label in mes.labels:
        entry = (label.offset & 0x00FFFFFF) | ((label.flags & 0xFF) << 24)
        header += struct.pack("<I", entry)
    if mes.header.six_byte_labels:
        for label in mes.labels:
            header += struct.pack("<H", label.label_id & 0xFFFF)
    return bytes(header) + mes.code


def write(mes: MesFile, path: str) -> None:
    with open(path, "wb") as handle:
        handle.write(build_bytes(mes))
