"""Structural validation for MES files and rebuild candidates.

The checks that matter are the ones that would make the engine misbehave:
desynchronized command streams, labels pointing into the middle of a command,
oversized payloads and text that does not fit the rendered box.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ...codecs.control_codes import has_codes, strip_codes
from ...codecs.text_transform import visual_width
from .reader import MesFile, validate_command_stream


@dataclass
class Issue:
    severity: str
    code: str
    message: str
    file: str = ""
    command_index: int | None = None
    offset: int | None = None

    def format(self) -> str:
        where = self.file or "<memory>"
        if self.command_index is not None:
            where += f" cmd {self.command_index}"
        if self.offset is not None:
            where += f" @{self.offset:#x}"
        return f"[{self.severity}] {self.code}: {self.message} ({where})"


@dataclass
class Report:
    issues: list[Issue] = field(default_factory=list)
    files: int = 0
    commands: int = 0
    text_commands: int = 0
    max_payload: int = 0
    max_payload_where: str = ""

    @property
    def errors(self) -> list[Issue]:
        return [issue for issue in self.issues if issue.severity == "error"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def summary(self) -> str:
        lines = [
            f"files: {self.files}",
            f"commands: {self.commands}",
            f"text commands: {self.text_commands}",
            f"max payload: {self.max_payload} bytes" + (f" ({self.max_payload_where})" if self.max_payload_where else ""),
            f"errors: {len(self.errors)}",
            f"warnings: {len([i for i in self.issues if i.severity == 'warning'])}",
        ]
        return "\n".join(lines)


def validate(
    mes: MesFile,
    *,
    setstr_limit: int | None = None,
    box_lines: int | None = None,
    box_cells: int | None = None,
) -> Report:
    report = Report(files=1, commands=len(mes.commands), text_commands=len(mes.dialogue_commands))
    limit = setstr_limit if setstr_limit is not None else (mes.profile.setstr_limit if mes.profile else None)
    lines_limit = box_lines if box_lines is not None else (mes.profile.box_lines if mes.profile else None)
    cells_limit = box_cells if box_cells is not None else (mes.profile.box_cells if mes.profile else None)

    for problem in validate_command_stream(mes):
        report.issues.append(Issue("error", "stream", problem, mes.name))

    label_offsets = mes.labels.offsets()
    command_offsets = {command.offset for command in mes.commands}
    for label in mes.labels:
        if label.offset not in command_offsets:
            report.issues.append(
                Issue("error", "label-misaligned", f"label {label.label_id} does not start a command", mes.name, offset=label.offset)
            )

    for command in mes.dialogue_commands:
        if command.payload_length > report.max_payload:
            report.max_payload = command.payload_length
            report.max_payload_where = f"{mes.name} cmd {command.index}"
        if limit is not None and command.payload_length > limit:
            report.issues.append(
                Issue(
                    "error",
                    "payload-over-limit",
                    f"{command.payload_length} bytes exceeds limit {limit}",
                    mes.name,
                    command.index,
                    command.offset,
                )
            )
        if command.text and command.payload_length:
            # One text command can hold several pages. @n advances a page, so the
            # box limits apply per page, not to the command as a whole.
            for page_number, page in enumerate(command.text.split("@n")):
                page_lines = page.split("\n")
                if lines_limit is not None and len(page_lines) > lines_limit:
                    report.issues.append(
                        Issue(
                            "error",
                            "too-many-lines",
                            f"page {page_number} has {len(page_lines)} lines, box holds {lines_limit}",
                            mes.name,
                            command.index,
                            command.offset,
                        )
                    )
                if cells_limit is None:
                    continue
                for line_number, line in enumerate(page_lines):
                    # A control code is not a placed character, so it is
                    # stripped; the gap it leaves is whitespace, not content.
                    plain = " ".join(strip_codes(line).split())
                    width = visual_width(plain)
                    if width > cells_limit * 2:
                        report.issues.append(
                            Issue(
                                "warning",
                                "line-wide",
                                f"page {page_number} line {line_number} is {width / 2:.1f} cells, "
                                f"box holds {cells_limit}",
                                mes.name,
                                command.index,
                                command.offset,
                            )
                        )
                        break
            if command.text.rstrip().endswith("@") and not strip_codes(command.text).strip():
                report.issues.append(
                    Issue("warning", "suspicious-code", "inline code marker with no code body", mes.name, command.index, command.offset)
                )
    return report
