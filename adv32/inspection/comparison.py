"""Binary and structure comparison."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ..formats.mes.reader import read as read_mes
from ..utils.hashing import sha256_bytes


@dataclass
class Difference:
    offset: int
    left: bytes
    right: bytes


@dataclass
class ByteComparison:
    left: str
    right: str
    left_size: int
    right_size: int
    differences: list[Difference] = field(default_factory=list)

    @property
    def identical(self) -> bool:
        return not self.differences and self.left_size == self.right_size

    @property
    def changed_bytes(self) -> int:
        return sum(len(item.left) for item in self.differences)

    def summary(self) -> str:
        head = (
            f"{self.left} ({self.left_size} bytes) vs {self.right} ({self.right_size} bytes): "
            f"{len(self.differences)} regions, {self.changed_bytes} bytes changed"
        )
        rows = [head]
        for item in self.differences[:20]:
            rows.append(f"  {item.offset:#08x}: {item.left.hex()} -> {item.right.hex()}")
        if len(self.differences) > 20:
            rows.append(f"  ... {len(self.differences) - 20} more regions")
        return "\n".join(rows)


@dataclass
class CommandComparison:
    file: str
    left_commands: int
    right_commands: int
    opcode_mismatches: list[tuple[int, int, int]] = field(default_factory=list)
    text_changes: list[tuple[int, str, str]] = field(default_factory=list)
    label_mismatches: list[tuple[int, int, int]] = field(default_factory=list)

    def summary(self) -> str:
        rows = [
            f"{self.file}: {self.left_commands} -> {self.right_commands} commands",
            f"  opcode mismatches: {len(self.opcode_mismatches)}",
            f"  text changes: {len(self.text_changes)}",
            f"  label mismatches: {len(self.label_mismatches)}",
        ]
        for index, left, right in self.text_changes[:10]:
            rows.append(f"  cmd {index}: {left[:40]!r} -> {right[:40]!r}")
        return "\n".join(rows)


def compare_bytes(left: str | Path, right: str | Path, *, context: int = 1) -> ByteComparison:
    left_path, right_path = Path(left), Path(right)
    left_data, right_data = left_path.read_bytes(), right_path.read_bytes()
    differences: list[Difference] = []
    limit = min(len(left_data), len(right_data))
    position = 0
    while position < limit:
        if left_data[position] != right_data[position]:
            start = position
            while position < limit and left_data[position] != right_data[position]:
                position += 1
            differences.append(
                Difference(
                    offset=max(0, start - context),
                    left=left_data[max(0, start - context) : position + context],
                    right=right_data[max(0, start - context) : position + context],
                )
            )
        else:
            position += 1
    if len(left_data) != len(right_data):
        shared = limit
        longer = left_data if len(left_data) > len(right_data) else right_data
        differences.append(Difference(offset=shared, left=left_data[shared:], right=right_data[shared:]))
    return ByteComparison(
        left=str(left_path),
        right=str(right_path),
        left_size=len(left_data),
        right_size=len(right_data),
        differences=differences,
    )


def compare_mes(left: str | Path, right: str | Path) -> CommandComparison:
    left_mes, right_mes = read_mes(left), read_mes(right)
    result = CommandComparison(
        file=Path(left).name,
        left_commands=len(left_mes.commands),
        right_commands=len(right_mes.commands),
    )
    for index, (before, after) in enumerate(zip(left_mes.commands, right_mes.commands)):
        if before.opcode != after.opcode:
            result.opcode_mismatches.append((index, before.opcode, after.opcode))
        if before.text != after.text and before.text and after.text:
            result.text_changes.append((index, before.text, after.text))
    left_labels = [(label.offset, label.label_id) for label in left_mes.labels]
    right_labels = [(label.offset, label.label_id) for label in right_mes.labels]
    for index, ((left_offset, left_id), (right_offset, right_id)) in enumerate(zip(left_labels, right_labels)):
        if left_id != right_id:
            result.label_mismatches.append((index, left_id, right_id))
        elif left_offset != right_offset:
            result.label_mismatches.append((index, left_offset, right_offset))
    return result


def file_digest(path: str | Path) -> str:
    return sha256_bytes(Path(path).read_bytes())
