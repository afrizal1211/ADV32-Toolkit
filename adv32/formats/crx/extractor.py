"""Write decoded CRX frames to disk."""

from __future__ import annotations

from pathlib import Path

from .image_data import to_png
from .reader import analyze


def extract_png(path: str | Path, destination: str | Path) -> Path:
    image = analyze(Path(path).read_bytes())
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(to_png(image))
    return target


def extract_many(paths: list[str | Path], output_dir: str | Path) -> tuple[int, list[tuple[str, str]]]:
    """Extract every decodable file, returning ``(written, failures)``."""
    output = Path(output_dir)
    written = 0
    failures: list[tuple[str, str]] = []
    for raw_path in paths:
        source = Path(raw_path)
        try:
            extract_png(source, output / (source.stem + ".png"))
            written += 1
        except Exception as exc:  # report and continue; one bad file must not stop a batch
            failures.append((str(source), str(exc)))
    return written, failures
