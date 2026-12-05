"""MES label table model.

Labels name entry points into the code section. Offsets are code-section
relative in the 6-byte dialect, so any edit that changes a command's length must
shift every later label or the engine jumps into the middle of a command.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Label:
    offset: int
    flags: int
    label_id: int
    name: str | None = None

    def shifted(self, delta: int) -> "Label":
        return Label(offset=self.offset + delta, flags=self.flags, label_id=self.label_id, name=self.name)


@dataclass
class LabelTable:
    labels: list[Label] = field(default_factory=list)

    def __len__(self) -> int:
        return len(self.labels)

    def __iter__(self):
        return iter(self.labels)

    def offsets(self) -> set[int]:
        return {label.offset for label in self.labels}

    def by_offset(self) -> dict[int, Label]:
        return {label.offset: label for label in self.labels}

    def shift_after(self, position: int, delta: int) -> None:
        """Move labels that point past ``position`` by ``delta`` bytes.

        A label exactly at ``position`` stays put: that is the command being
        edited, and its start still begins the same command.
        """
        if delta == 0:
            return
        for label in self.labels:
            if label.offset > position:
                label.offset += delta

    def stale_offsets(self, code_length: int) -> list[Label]:
        return [label for label in self.labels if label.offset >= code_length]
