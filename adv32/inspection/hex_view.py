"""Hex inspection."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..utils.binary import hexdump


@dataclass
class HexView:
    path: str
    data: bytes

    def render(self, offset: int = 0, length: int = 256, *, width: int = 16) -> str:
        window = self.data[offset : offset + length]
        return hexdump(window, base=offset, width=width)

    def find(self, needle: bytes) -> list[int]:
        offsets = []
        start = self.data.find(needle)
        while start >= 0:
            offsets.append(start)
            start = self.data.find(needle, start + 1)
        return offsets

    def slice(self, offset: int, length: int) -> bytes:
        return self.data[offset : offset + length]


def open_file(path: str | Path) -> HexView:
    source = Path(path)
    return HexView(path=str(source), data=source.read_bytes())
