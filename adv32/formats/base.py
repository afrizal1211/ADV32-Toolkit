"""Shared format interfaces."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Protocol


class Confidence(str, Enum):
    """How strongly the evidence supports a format claim."""

    CONFIRMED = "confirmed"
    PROBABLE = "probable"
    CANDIDATE = "candidate"
    UNKNOWN = "unknown"

    @property
    def rank(self) -> int:
        return {
            Confidence.CONFIRMED: 3,
            Confidence.PROBABLE: 2,
            Confidence.CANDIDATE: 1,
            Confidence.UNKNOWN: 0,
        }[self]


@dataclass(frozen=True)
class Detection:
    """One format guess for a file, with the evidence behind it."""

    format_id: str
    confidence: Confidence
    evidence: str

    def describe(self) -> str:
        return f"{self.format_id} ({self.confidence.value}): {self.evidence}"


class FormatHandler(Protocol):
    """Structural interface every format reader implements."""

    format_id: str

    @staticmethod
    def detect(data: bytes, path: Path | None = None) -> Detection | None: ...

    @staticmethod
    def read(data: bytes, path: Path | None = None) -> object: ...


def best_detection(detections: list[Detection]) -> Detection | None:
    if not detections:
        return None
    return max(detections, key=lambda item: item.confidence.rank)
