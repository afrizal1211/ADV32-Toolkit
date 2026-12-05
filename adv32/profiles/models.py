"""Profile data model.

A profile describes one engine variant's MES layout. Everything the parser
needs to vary between engines lives here, so the readers stay engine-agnostic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class CommandRange:
    """Opcode range mapping to a command kind.

    ``start`` is inclusive and ``end`` is exclusive, matching how ranges are
    written in documentation.
    """

    start: int
    end: int
    kind: str

    def contains(self, opcode: int) -> bool:
        return self.start <= opcode < self.end


@dataclass(frozen=True)
class CommandLayout:
    """Byte length rules for one command kind.

    Exactly one strategy is used:

    * ``fixed_size`` — the command is always this many bytes.
    * ``prefix_size`` + NUL terminator — fixed prefix, then text, then 0x00.
    * ``terminated`` — text starts at ``text_offset`` and ends at 0x00.
    """

    kind: str
    fixed_size: int | None = None
    prefix_size: int = 0
    text_offset: int = 1
    nested_prefix: bool = False


@dataclass(frozen=True)
class ContextRule:
    """A contextual reinterpretation of an opcode.

    The rules exist because at least one opcode changes meaning with position.
    ``reason`` and ``confidence`` are reported so a translator can see why a
    command was decoded a particular way.
    """

    opcode: int
    when: str
    kind: str
    confidence: str = "probable"
    reason: str = ""


@dataclass
class MesProfile:
    """Everything needed to read and write one engine's MES files."""

    id: str
    name: str
    version_prefix: bytes
    header_size: int
    ranges: list[CommandRange]
    layouts: dict[str, CommandLayout]
    label_flag_mask: int = 0xFF
    label_offset_mask: int = 0x00FFFFFF
    text_opcodes: frozenset[int] = frozenset()
    speaker_opcodes: frozenset[int] = frozenset()
    obfuscated_kinds: frozenset[str] = frozenset({"text"})
    context_rules: list[ContextRule] = field(default_factory=list)
    setstr_limit: int | None = None
    box_lines: int | None = None
    box_cells: int | None = None
    notes: dict[str, Any] = field(default_factory=dict)

    def kind_of(self, opcode: int) -> str:
        for command_range in self.ranges:
            if command_range.contains(opcode):
                return command_range.kind
        return "unknown"

    def layout_of(self, kind: str) -> CommandLayout | None:
        return self.layouts.get(kind)

    def is_text_kind(self, kind: str) -> bool:
        return kind in self.obfuscated_kinds or kind in {"text", "choice_text"}
