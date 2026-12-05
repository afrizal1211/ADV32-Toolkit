"""Dialogue extraction.

Turns MES text commands into translation rows. A row records everything needed
to find its command again: file, command index, byte offset, opcode and kind.

Rows also keep a source snapshot (``jp``) plus any leading control prefix, which
the importer compares before applying a translation. Without that guard, an edit
applied to the wrong command silently overwrites dialogue.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ..codecs.control_codes import leading_codes
from ..formats.mes.reader import MesFile, read

# A payload whose bytes are not valid CP932 decodes with this marker. Rewriting
# one would replace engine data nobody has decoded yet, so such rows are left
# out of the translation set instead of being offered for editing.
UNDECODABLE = "\ufffd"


@dataclass
class TextRow:
    file: str
    command_index: int
    offset: int
    opcode: int
    kind: str
    source: str
    prefix: str = ""
    translation: str = ""
    note: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def key(self) -> tuple[str, int]:
        return (self.file, self.command_index)

    @property
    def is_empty_source(self) -> bool:
        return self.source.strip() == ""

    def to_dict(self) -> dict:
        payload = {
            "file": self.file,
            "cmd_idx": self.command_index,
            "pos": self.offset,
            "op": self.opcode,
            "kind": self.kind,
            "prefix": self.prefix,
            "jp": self.source,
            "en": self.translation,
        }
        if self.note:
            payload["note"] = self.note
        payload.update(self.extra)
        return payload


def rows_for_file(mes: MesFile, *, include_empty: bool = False) -> list[TextRow]:
    rows: list[TextRow] = []
    for command in mes.dialogue_commands:
        text = command.text or ""
        if command.payload_length == 0 and not include_empty:
            continue
        if UNDECODABLE in text:
            continue
        prefix, body = leading_codes(text)
        rows.append(
            TextRow(
                file=mes.name,
                command_index=command.index,
                offset=command.offset,
                opcode=command.opcode,
                kind=command.kind,
                source=body,
                prefix=prefix,
            )
        )
    return rows


def extract_directory(directory: str | Path, *, include_empty: bool = False) -> list[TextRow]:
    rows: list[TextRow] = []
    for path in sorted(Path(directory).glob("*.MES")):
        rows.extend(rows_for_file(read(path), include_empty=include_empty))
    return rows
