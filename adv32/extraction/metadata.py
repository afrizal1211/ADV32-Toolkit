"""Aggregate extraction metadata.

One place that answers "what did we find" for a whole game: counts, sizes and the
rows themselves, ready for JSON export.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ..formats.mes.reader import read
from .choices import ChoiceEntry, collect as collect_choices
from .dialogue import UNDECODABLE, TextRow, extract_directory
from .speakers import SpeakerEntry, collect_directory as collect_speakers


@dataclass
class ExtractBundle:
    directory: str
    files: int = 0
    commands: int = 0
    dialogue: list[TextRow] = field(default_factory=list)
    choices: list[ChoiceEntry] = field(default_factory=list)
    speakers: list[SpeakerEntry] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    # Text commands whose stored bytes are not valid CP932. They are reported,
    # never offered for translation: rewriting bytes nobody has decoded would
    # replace engine data with a guess.
    undecodable: list[tuple[str, int]] = field(default_factory=list)

    def summary(self) -> dict:
        return {
            "directory": self.directory,
            "files": self.files,
            "commands": self.commands,
            "dialogue_rows": len(self.dialogue),
            "choice_rows": len(self.choices),
            "speakers": len(self.speakers),
            "warnings": len(self.warnings),
            "undecodable_rows": len(self.undecodable),
        }


def extract_game(directory: str | Path, *, include_empty: bool = False) -> ExtractBundle:
    root = Path(directory)
    bundle = ExtractBundle(directory=str(root))
    for path in sorted(root.glob("*.MES")):
        mes = read(path)
        bundle.files += 1
        bundle.commands += len(mes.commands)
        bundle.warnings.extend(mes.warnings)
        bundle.choices.extend(collect_choices(mes))
        bundle.undecodable.extend(
            (mes.name, command.index)
            for command in mes.dialogue_commands
            if UNDECODABLE in (command.text or "")
        )
    bundle.dialogue = extract_directory(root, include_empty=include_empty)
    bundle.speakers = collect_speakers(root)
    return bundle
