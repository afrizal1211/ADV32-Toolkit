"""Source guards.

A translation row is only applied when the command it names is still the command
it was extracted from. The guard compares opcode, kind, byte offset and the
source text itself. Mismatches are reported, never applied.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..formats.mes.commands import Command
from .models import TranslationRow

REPLACEMENT_CHARACTER = "\ufffd"


@dataclass
class GuardResult:
    ok: bool
    reason: str = ""

    def __bool__(self) -> bool:
        return self.ok


def _normalized(text: str) -> str:
    return text.replace(REPLACEMENT_CHARACTER, "")


def check(row: TranslationRow, command: Command) -> GuardResult:
    if command.opcode != row.opcode:
        return GuardResult(False, f"opcode {command.opcode:#04x} != recorded {row.opcode:#04x}")
    if row.kind and command.kind != row.kind:
        return GuardResult(False, f"kind {command.kind!r} != recorded {row.kind!r}")
    if row.offset >= 0 and command.offset != row.offset:
        return GuardResult(False, f"offset {command.offset:#x} != recorded {row.offset:#x}")
    if command.text is None:
        return GuardResult(False, "command no longer carries text")
    if _normalized(command.text) != _normalized(row.prefix + row.source):
        return GuardResult(False, "source text changed")
    return GuardResult(True)


def check_without_offset(row: TranslationRow, command: Command) -> GuardResult:
    """Identity check that ignores the byte offset.

    Offsets move whenever an earlier command changes length. A rebuild that
    shifted positions must be followed by re-extraction; this check documents
    that hazard instead of hiding it.
    """
    if command.opcode != row.opcode or (row.kind and command.kind != row.kind):
        return GuardResult(False, "command type changed")
    if command.text is None:
        return GuardResult(False, "command no longer carries text")
    if _normalized(command.text) != _normalized(row.prefix + row.source):
        return GuardResult(False, "source text changed")
    return GuardResult(True)
