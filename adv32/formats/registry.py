"""Format handler registry.

Handlers register themselves here; the scanner asks the registry instead of
keeping a hard-coded list, so adding an engine variant touches one module.
"""

from __future__ import annotations

from pathlib import Path

from .base import Detection, FormatHandler

_handlers: list[type[FormatHandler]] = []


def register(handler: type[FormatHandler]) -> type[FormatHandler]:
    if handler not in _handlers:
        _handlers.append(handler)
    return handler


def handlers() -> list[type[FormatHandler]]:
    return list(_handlers)


def detect(data: bytes, path: Path | None = None) -> list[Detection]:
    results: list[Detection] = []
    for handler in _handlers:
        try:
            found = handler.detect(data, path)
        except Exception:  # a broken handler must not stop the scan
            continue
        if found is not None:
            results.append(found)
    return results
