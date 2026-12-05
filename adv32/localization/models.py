"""Translation database model.

Rows are append-friendly JSON lines. Each row carries a stable ``id``, its
location in the binary, the source snapshot, and its translation state. The
snapshot is what makes re-applying a large database safe after the script was
rebuilt.
"""

from __future__ import annotations

from dataclasses import dataclass, field

STATUS_TRANSLATED = "translated"
STATUS_EMPTY = "intentional_empty"
STATUS_PENDING = "pending"
STATUS_STALE = "stale"
STATUS_REVIEW = "review"

VALID_STATUSES = {STATUS_TRANSLATED, STATUS_EMPTY, STATUS_PENDING, STATUS_STALE, STATUS_REVIEW}


@dataclass
class TranslationRow:
    id: str
    type: str
    file: str
    command_index: int
    offset: int
    opcode: int
    kind: str
    source: str
    translation: str = ""
    prefix: str = ""
    status: str = STATUS_PENDING
    note: str = ""
    label_key: str | None = None
    extra: dict = field(default_factory=dict)

    @property
    def key(self) -> tuple[str, int]:
        return (self.file, self.command_index)

    @property
    def is_complete(self) -> bool:
        return self.status in {STATUS_TRANSLATED, STATUS_EMPTY}

    def to_dict(self) -> dict:
        payload = {
            "id": self.id,
            "type": self.type,
            "file": self.file,
            "cmd_idx": self.command_index,
            "pos": self.offset,
            "op": self.opcode,
            "kind": self.kind,
            "prefix": self.prefix,
            "jp": self.source,
            "en": self.translation,
            "status": self.status,
        }
        if self.label_key is not None:
            payload["label_key"] = self.label_key
        if self.note:
            payload["note"] = self.note
        payload.update(self.extra)
        return payload

    @classmethod
    def from_dict(cls, raw: dict) -> "TranslationRow":
        known = {
            "id",
            "type",
            "file",
            "cmd_idx",
            "pos",
            "op",
            "kind",
            "prefix",
            "jp",
            "en",
            "status",
            "note",
            "label_key",
        }
        return cls(
            id=raw.get("id", ""),
            type=raw.get("type", "mes_text"),
            file=raw["file"],
            command_index=int(raw.get("cmd_idx", -1)),
            offset=int(raw.get("pos", -1)),
            opcode=int(raw.get("op", -1)),
            kind=raw.get("kind", ""),
            source=raw.get("jp", ""),
            translation=raw.get("en", ""),
            prefix=raw.get("prefix", ""),
            status=raw.get("status", STATUS_PENDING),
            note=raw.get("note", ""),
            label_key=raw.get("label_key"),
            extra={key: value for key, value in raw.items() if key not in known},
        )


def make_id(file: str, command_index: int, prefix: str = "mes") -> str:
    return f"{prefix}:{file}:{command_index}"
