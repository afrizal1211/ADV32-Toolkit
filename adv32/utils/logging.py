"""Minimal logging setup.

The CLI writes human output to stdout and diagnostics to stderr. Keeping this in
one helper stops each command from inventing its own verbosity handling.
"""

from __future__ import annotations

import logging
import sys


def configure(verbose: bool = False) -> logging.Logger:
    level = logging.DEBUG if verbose else logging.INFO
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    logger = logging.getLogger("adv32")
    logger.handlers.clear()
    logger.addHandler(handler)
    logger.setLevel(level)
    return logger


def get_logger() -> logging.Logger:
    return logging.getLogger("adv32")
