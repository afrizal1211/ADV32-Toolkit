"""CRX format survey.

Answers the questions a translator asks before touching graphics: how big is
the sheet, is the layout understood, and which files need more research.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from ...utils.errors import FormatError
from .reader import analyze


@dataclass
class SurveyEntry:
    path: str
    width: int
    height: int
    layout: str
    body_size: int
    notes: list[str] = field(default_factory=list)


@dataclass
class Survey:
    entries: list[SurveyEntry] = field(default_factory=list)
    failures: list[tuple[str, str]] = field(default_factory=list)

    def layouts(self) -> dict[str, int]:
        return dict(Counter(entry.layout for entry in self.entries).most_common())

    def dimensions(self) -> dict[tuple[int, int], int]:
        return dict(Counter((entry.width, entry.height) for entry in self.entries).most_common())


def survey(paths: list[str | Path], *, recursive: bool = False) -> Survey:
    """Survey files, expanding any directory in ``paths``."""
    result = Survey()
    expanded: list[Path] = []
    for raw_path in paths:
        path = Path(raw_path)
        if path.is_dir():
            pattern = "**/*.CRX" if recursive else "*.CRX"
            expanded.extend(sorted(path.glob(pattern)))
        else:
            expanded.append(path)
    for path in expanded:
        try:
            image = analyze(path.read_bytes())
        except (FormatError, OSError) as exc:
            result.failures.append((str(path), str(exc)))
            continue
        result.entries.append(
            SurveyEntry(
                path=str(path),
                width=image.width,
                height=image.height,
                layout=image.layout,
                body_size=len(image.data),
                notes=image.notes,
            )
        )
    return result
