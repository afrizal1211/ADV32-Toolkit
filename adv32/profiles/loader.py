"""Profile loading.

Profiles ship as JSON inside the package and can be overridden by a file passed
on the command line. A project-local ``profiles/`` directory is also searched,
so a user can add an engine variant without editing the installed package.
"""

from __future__ import annotations

import json
from pathlib import Path

from ..utils.errors import ProfileError
from .models import CommandLayout, CommandRange, ContextRule, MesProfile

PACKAGE_PROFILE_DIR = Path(__file__).resolve().parent


def _profile_from_dict(raw: dict) -> MesProfile:
    try:
        ranges = [CommandRange(item["start"], item["end"], item["kind"]) for item in raw["ranges"]]
        layouts = {
            name: CommandLayout(
                kind=name,
                fixed_size=item.get("fixed_size"),
                prefix_size=item.get("prefix_size", 0),
                text_offset=item.get("text_offset", 1),
                nested_prefix=item.get("nested_prefix", False),
            )
            for name, item in raw["layouts"].items()
        }
        context_rules = [
            ContextRule(
                opcode=item["opcode"],
                when=item["when"],
                kind=item["kind"],
                confidence=item.get("confidence", "probable"),
                reason=item.get("reason", ""),
            )
            for item in raw.get("context_rules", [])
        ]
        return MesProfile(
            id=raw["id"],
            name=raw["name"],
            version_prefix=bytes.fromhex(raw["version_prefix"]),
            header_size=raw["header_size"],
            ranges=ranges,
            layouts=layouts,
            label_flag_mask=raw.get("label_flag_mask", 0xFF),
            label_offset_mask=raw.get("label_offset_mask", 0x00FFFFFF),
            text_opcodes=frozenset(raw.get("text_opcodes", [])),
            speaker_opcodes=frozenset(raw.get("speaker_opcodes", [])),
            obfuscated_kinds=frozenset(raw.get("obfuscated_kinds", ["text"])),
            context_rules=context_rules,
            setstr_limit=raw.get("setstr_limit"),
            box_lines=raw.get("box_lines"),
            box_cells=raw.get("box_cells"),
            notes=raw.get("notes", {}),
        )
    except KeyError as exc:
        raise ProfileError(f"profile {raw.get('id', '?')} is missing key {exc}") from exc


def load_profile_file(path: str | Path) -> MesProfile:
    source = Path(path)
    if not source.is_file():
        raise ProfileError(f"profile not found: {source}")
    try:
        raw = json.loads(source.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ProfileError(f"profile {source} is not valid JSON: {exc}") from exc
    return _profile_from_dict(raw)


def available_profiles() -> list[str]:
    return sorted(path.stem for path in PACKAGE_PROFILE_DIR.glob("*.json"))


def load_profile(profile_id: str = "dsif_adv32") -> MesProfile:
    """Load a built-in profile by id."""
    candidate = PACKAGE_PROFILE_DIR / f"{profile_id}.json"
    if not candidate.is_file():
        known = ", ".join(available_profiles()) or "none"
        raise ProfileError(f"unknown profile {profile_id!r}; available: {known}")
    return load_profile_file(candidate)
