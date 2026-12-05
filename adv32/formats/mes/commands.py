"""Command model and byte-level command walking.

Every command keeps its original bytes. Decoded text is an additional field, so
an unknown or misparsed command can still be written back unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ...utils.errors import FormatError


@dataclass
class Command:
    index: int
    offset: int
    opcode: int
    kind: str
    raw: bytes
    payload: bytes | None = None
    text: str | None = None
    prefix_byte: int | None = None
    confidence: str = "confirmed"
    recognized: bool = True
    context: dict[str, Any] = field(default_factory=dict)

    @property
    def length(self) -> int:
        return len(self.raw)

    @property
    def end(self) -> int:
        return self.offset + len(self.raw)

    @property
    def payload_length(self) -> int:
        return len(self.payload) if self.payload is not None else 0

    def describe(self) -> str:
        parts = [f"#{self.index:<5}", f"@{self.offset:#08x}", f"op {self.opcode:#04x}", f"{self.kind:<12}"]
        if self.text is not None:
            parts.append(f"len {self.payload_length:<4}")
            parts.append(repr(self.text[:60]))
        else:
            parts.append(f"len {self.length:<4}")
            parts.append(self.raw.hex(" ")[:48])
        if not self.recognized:
            parts.append("UNKNOWN")
        return "  ".join(parts)


@dataclass
class CommandSpan:
    """Bounds of one command inside the code buffer."""

    offset: int
    length: int
    opcode: int
    kind: str
    terminated: bool = True


def command_length(code: bytes, offset: int, kind: str, layout: Any, *, force_terminated_text: bool = False) -> CommandSpan:
    """Measure the command starting at ``offset``.

    Raises :class:`FormatError` on a truncated command: silently dropping bytes
    would desynchronize every later command and every translation key.
    """
    if offset >= len(code):
        raise FormatError(f"command offset {offset:#x} is past the end of the code section")
    opcode = code[offset]

    if force_terminated_text:
        terminator = code.find(b"\x00", offset + 1)
        if terminator < 0:
            raise FormatError(f"unterminated choice text at {offset:#x}")
        return CommandSpan(offset, terminator - offset + 1, opcode, kind)

    if layout is None:
        raise FormatError(f"no byte layout for command kind {kind!r} (opcode {opcode:#04x})")

    if layout.fixed_size is not None:
        end = offset + layout.fixed_size
        if end > len(code):
            raise FormatError(
                f"truncated {kind} command at {offset:#x}: need {layout.fixed_size} bytes, "
                f"only {len(code) - offset} left"
            )
        return CommandSpan(offset, layout.fixed_size, opcode, kind)

    start = offset + max(layout.prefix_size, layout.text_offset)
    terminator = code.find(b"\x00", start)
    if terminator < 0:
        raise FormatError(f"unterminated {kind} command at {offset:#x}")
    return CommandSpan(offset, terminator - offset + 1, opcode, kind, terminated=True)
