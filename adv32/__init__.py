"""ADV32 Toolkit.

Standalone tools for inspecting, extracting, translating, rebuilding and
validating resources in ADV32 / DalSegno based visual novels.
"""

from .formats.mes import Command, MesFile, read as read_mes

__version__ = "0.1.0"

__all__ = ["Command", "MesFile", "__version__", "read_mes"]
