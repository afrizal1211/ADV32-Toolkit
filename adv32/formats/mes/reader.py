"""MES reader.

Reading is two passes. The first walks the code section using the flat profile
classification to find where every command starts. The second applies context
rules that need a neighbour, then re-measures any command whose interpretation
changed. That ordering is what lets a context rule exist without disturbing the
command count.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ...codecs.shift_codec import decode_text
from ...profiles.loader import load_profile
from ...profiles.models import MesProfile
from ...utils.errors import FormatError, TruncatedFileError
from .commands import Command, command_length
from .context import History, resolve
from .header import MesHeader, RawLabel, parse_header, read_labels
from .labels import Label, LabelTable


@dataclass
class MesFile:
    path: Path | None
    header: MesHeader
    labels: LabelTable
    code: bytes
    commands: list[Command] = field(default_factory=list)
    profile: MesProfile | None = None
    warnings: list[str] = field(default_factory=list)

    @property
    def text_commands(self) -> list[Command]:
        """Every command that carries decoded text, including plain strings."""
        return [command for command in self.commands if command.text is not None]

    @property
    def dialogue_commands(self) -> list[Command]:
        """Only the obfuscated text commands (speaker names, dialogue, choices)."""
        obfuscated = (self.profile.obfuscated_kinds if self.profile else {"text"}) | {"text", "choice_text"}
        return [command for command in self.commands if command.kind in obfuscated and command.text is not None]

    @property
    def name(self) -> str:
        return self.path.name if self.path else "<memory>"


def _decode_payload(command: Command, payload: bytes, profile: MesProfile) -> str:
    if command.kind in profile.obfuscated_kinds or command.kind in {"text", "choice_text"}:
        return decode_text(payload)
    return payload.decode("cp932", errors="replace")


def _build_commands(
    code: bytes,
    profile: MesProfile,
    warnings: list[str],
) -> list[Command]:
    """First pass: flat classification, then context rules that need no lookahead."""
    spans: list[tuple[int, int, int, str, str | None]] = []
    position = profile.header_size
    previous_opcode: int | None = None

    while position < len(code):
        opcode = code[position]
        kind, reason = resolve(opcode, profile, History(previous_opcode=previous_opcode))
        layout = profile.layout_of(kind)
        span = command_length(
            code,
            position,
            kind,
            layout,
            force_terminated_text=(reason is not None and layout is not None and layout.fixed_size is not None),
        )
        spans.append((span.offset, span.length, opcode, kind, reason))
        previous_opcode = opcode
        position += span.length

    commands: list[Command] = []
    for index, (offset, length, opcode, kind, reason) in enumerate(spans):
        raw = code[offset : offset + length]
        command = Command(index=index, offset=offset, opcode=opcode, kind=kind, raw=raw)
        if reason is not None:
            command.context["rule"] = reason
            command.confidence = "confirmed"
        layout = profile.layout_of(kind)
        if layout is not None and layout.fixed_size is None:
            body = raw[max(layout.prefix_size, layout.text_offset) : -1]
            command.payload = body
            if layout.prefix_size >= 2:
                command.prefix_byte = raw[1]
            command.text = _decode_payload(command, body, profile)
        elif layout is not None:
            command.payload = raw[1:]
        else:
            command.recognized = False
            command.confidence = "unknown"
            warnings.append(f"no layout for kind {kind!r} (opcode {opcode:#04x}) at {offset:#x}")
        commands.append(command)

    return commands


def parse_bytes(data: bytes, *, profile: MesProfile | None = None, path: Path | None = None) -> MesFile:
    active_profile = profile or load_profile()
    header = parse_header(data, header_size=active_profile.header_size)
    raw_labels: list[RawLabel] = read_labels(data, header, offset_mask=active_profile.label_offset_mask)
    code = data[header.code_offset :]
    if len(code) < active_profile.header_size:
        raise TruncatedFileError(f"{path or '<memory>'}: code section is only {len(code)} bytes")

    warnings: list[str] = []
    labels = LabelTable(
        labels=[Label(offset=item.offset, flags=item.flags, label_id=item.label_id) for item in raw_labels]
    )
    for label in labels:
        if label.offset >= len(code) and code:
            warnings.append(f"label {label.label_id} points past code section ({label.offset:#x} >= {len(code):#x})")

    commands = _build_commands(code, active_profile, warnings)
    if commands and code[: active_profile.header_size] != active_profile.version_prefix:
        warnings.append(
            f"version prefix {code[: active_profile.header_size].hex()} differs from profile "
            f"{active_profile.version_prefix.hex()}"
        )
    return MesFile(
        path=path,
        header=header,
        labels=labels,
        code=code,
        commands=commands,
        profile=active_profile,
        warnings=warnings,
    )


def read(path: str | Path, *, profile: MesProfile | None = None) -> MesFile:
    source = Path(path)
    return parse_bytes(source.read_bytes(), profile=profile, path=source)


def validate_command_stream(mes: MesFile) -> list[str]:
    """Structural checks that do not need a rebuild."""
    problems: list[str] = []
    expected = mes.profile.header_size if mes.profile else 3
    for command in mes.commands:
        if command.offset != expected:
            problems.append(
                f"command {command.index} starts at {command.offset:#x}, expected {expected:#x}"
            )
        expected = command.end
    if expected != len(mes.code):
        problems.append(f"command stream ends at {expected:#x}, code section is {len(mes.code):#x} bytes")
    return problems
