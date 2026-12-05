"""Command listing and per-command inspection."""

from __future__ import annotations

from dataclasses import dataclass

from ..formats.mes.commands import Command
from ..formats.mes.reader import MesFile
from ..utils.binary import hexdump


def listing(mes: MesFile, *, only_text: bool = False, limit: int | None = None) -> str:
    lines = [
        f"{mes.name}: {len(mes.commands)} commands, {len(mes.labels)} labels, "
        f"{len(mes.dialogue_commands)} text commands"
    ]
    shown = 0
    for command in mes.commands:
        if only_text and command.text is None:
            continue
        lines.append(command.describe())
        shown += 1
        if limit is not None and shown >= limit:
            lines.append(f"... stopping after {limit} rows")
            break
    return "\n".join(lines)


@dataclass
class CommandDetail:
    command: Command
    mes: MesFile

    def render(self, *, context: int = 3) -> str:
        command = self.command
        lines = [
            f"command {command.index} at {command.offset:#x} in {self.mes.name}",
            f"opcode  {command.opcode:#04x} ({command.opcode})",
            f"kind    {command.kind}",
            f"length  {command.length} bytes",
            f"confidence {command.confidence}",
        ]
        if command.context:
            for key, value in command.context.items():
                lines.append(f"context {key}: {value}")
        lines.append("")
        lines.append(hexdump(command.raw))
        if command.text is not None:
            lines.append("")
            lines.append(f"text    {command.text!r}")
            lines.append(f"payload {command.payload_length} bytes")
        start = max(0, command.index - context)
        end = min(len(self.mes.commands), command.index + context + 1)
        lines.append("")
        lines.append(f"neighbours {start}..{end - 1}:")
        for index in range(start, end):
            marker = ">" if index == command.index else " "
            lines.append(marker + " " + self.mes.commands[index].describe())
        return "\n".join(lines)


def detail(mes: MesFile, index: int) -> CommandDetail:
    if index < 0 or index >= len(mes.commands):
        raise IndexError(f"command index {index} out of range (0..{len(mes.commands) - 1})")
    return CommandDetail(mes.commands[index], mes)


def find_by_opcode(mes: MesFile, opcode: int) -> list[Command]:
    return [command for command in mes.commands if command.opcode == opcode]


def find_by_text(mes: MesFile, needle: str) -> list[Command]:
    return [command for command in mes.commands if command.text and needle in command.text]
