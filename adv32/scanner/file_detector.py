"""Format detection for one file.

Every verdict carries a confidence level. A wrong extension alone never
produces a confident verdict.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..formats.base import Confidence
from .signatures import is_pe, looks_like_mes, probe

MES_EXTENSIONS = {".mes"}
GRAPHICS_EXTENSIONS = {".crx"}
FONT_EXTENSIONS = {".ttf", ".otf", ".ttc", ".fon"}
PE_EXTENSIONS = {".exe", ".dll"}
MEDIA_EXTENSIONS = {".pcm", ".wav", ".ogg", ".mpg", ".mp4", ".avi"}


@dataclass
class FileVerdict:
    path: Path
    size: int
    extension: str
    format_id: str
    confidence: Confidence
    evidence: list[str]
    category: str


def classify_extension(extension: str) -> str:
    extension = extension.lower()
    if extension in MES_EXTENSIONS:
        return "mes"
    if extension in GRAPHICS_EXTENSIONS:
        return "graphics"
    if extension in FONT_EXTENSIONS:
        return "font"
    if extension in PE_EXTENSIONS:
        return "pe"
    if extension in MEDIA_EXTENSIONS:
        return "media"
    return "other"


def detect_file(path: str | Path, *, head_size: int = 65536) -> FileVerdict:
    source = Path(path)
    size = source.stat().st_size
    with source.open("rb") as handle:
        head = handle.read(head_size)
    extension = source.suffix
    evidence = [f"{item.description} magic at +{item.at_offset:#x}" for item in probe(head)]

    if is_pe(head):
        return FileVerdict(source, size, extension, "PE", Confidence.CONFIRMED, evidence, "pe")

    if looks_like_mes(head):
        confidence = Confidence.CONFIRMED if extension.lower() in MES_EXTENSIONS else Confidence.PROBABLE
        evidence.append("label table followed by an a1a1 version prefix")
        return FileVerdict(source, size, extension, "MES", confidence, evidence, "mes")

    for item in probe(head):
        if item.format_id == "CRX":
            confidence = Confidence.CONFIRMED if extension.lower() in GRAPHICS_EXTENSIONS else Confidence.PROBABLE
            return FileVerdict(source, size, extension, "CRX", confidence, evidence, "graphics")
        if item.format_id in {"TTF", "OTF", "TTC"}:
            return FileVerdict(source, size, extension, "Font", Confidence.CONFIRMED, evidence, "font")

    category = classify_extension(extension)
    if category in {"mes", "graphics", "pe"}:
        guess = {"mes": "MES?", "graphics": "CRX?", "pe": "PE?"}[category]
        return FileVerdict(source, size, extension, guess, Confidence.CANDIDATE, ["extension only"], category)

    label = ",".join(item.format_id for item in probe(head)) or "unknown"
    return FileVerdict(source, size, extension, label, Confidence.UNKNOWN, evidence, category)
