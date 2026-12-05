"""Context-aware opcode interpretation.

Opcode 0x64 is the reason this module exists. In the shipping engine it is a
9-byte word command, except when it directly follows a 0x55 choice label; there
it carries the visible option text as obfuscated CP932.

Deciding that per command, rather than changing the global classification, is
what keeps command indices stable. A global rule change reshuffles every
following command and invalidates every translation key.
"""

from __future__ import annotations

from dataclasses import dataclass

from ...profiles.models import ContextRule, MesProfile


@dataclass(frozen=True)
class History:
    """What the decoder is allowed to know about neighbouring commands."""

    previous_opcode: int | None = None
    previous_kind: str | None = None
    next_opcode: int | None = None
    index: int = 0


def _matches(rule: ContextRule, history: History) -> bool:
    if rule.when == "previous_command_opcode_is_85":
        return history.previous_opcode == 0x55
    if rule.when == "next_command_opcode_is_85":
        return history.next_opcode == 0x55
    if rule.when.startswith("previous_command_opcode_is_"):
        return history.previous_opcode == int(rule.when.rsplit("_", 1)[-1])
    return False


def resolve(opcode: int, profile: MesProfile, history: History) -> tuple[str, str | None]:
    """Return ``(kind, reason)`` for one opcode under the given history.

    ``reason`` is ``None`` when the flat profile classification applies.
    """
    for rule in profile.context_rules:
        if rule.opcode != opcode:
            continue
        if _matches(rule, history):
            return rule.kind, rule.reason
    return profile.kind_of(opcode), None


def needs_lookahead(profile: MesProfile, opcode: int) -> bool:
    """Whether a rule for this opcode inspects the next command."""
    return any(
        rule.opcode == opcode and rule.when.startswith("next_command") for rule in profile.context_rules
    )


def contextual_opcodes(profile: MesProfile) -> set[int]:
    return {rule.opcode for rule in profile.context_rules}
