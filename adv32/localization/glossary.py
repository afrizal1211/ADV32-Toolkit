"""Term glossary.

Names and recurring terms belong in one place. The glossary supports consistency
checks and doubles as translator documentation.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Term:
    source: str
    target: str
    category: str = "general"
    note: str = ""
    aliases: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        payload = {"source": self.source, "target": self.target, "category": self.category}
        if self.note:
            payload["note"] = self.note
        if self.aliases:
            payload["aliases"] = self.aliases
        return payload


@dataclass
class Glossary:
    terms: dict[str, Term] = field(default_factory=dict)

    def add(self, term: Term) -> None:
        self.terms[term.source] = term

    def lookup(self, source: str) -> Term | None:
        direct = self.terms.get(source)
        if direct is not None:
            return direct
        for term in self.terms.values():
            if source in term.aliases:
                return term
        return None

    def inconsistent(self, rows: list) -> list[tuple[str, str, str]]:
        """Return ``(source, expected, found)`` for translations that disagree."""
        problems = []
        for row in rows:
            translation = getattr(row, "translation", "")
            if not translation.strip():
                continue
            for term in self.terms.values():
                if term.source in row.source and term.target not in translation:
                    problems.append((term.source, term.target, translation))
        return problems

    @classmethod
    def load(cls, path: str | Path) -> "Glossary":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        entries = raw.get("terms", raw) if isinstance(raw, dict) else raw
        glossary = cls()
        for item in entries:
            glossary.add(
                Term(
                    source=item["source"],
                    target=item["target"],
                    category=item.get("category", "general"),
                    note=item.get("note", ""),
                    aliases=item.get("aliases", []),
                )
            )
        return glossary

    def save(self, path: str | Path) -> None:
        payload = {"terms": [term.to_dict() for term in self.terms.values()]}
        Path(path).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
