"""Game and resource discovery."""

from .file_detector import FileVerdict, detect_file
from .game_scanner import scan_game
from .inventory import Inventory, InventoryEntry
from .signatures import SIGNATURES, is_pe, looks_like_mes, probe

__all__ = [
    "FileVerdict",
    "Inventory",
    "InventoryEntry",
    "SIGNATURES",
    "detect_file",
    "is_pe",
    "looks_like_mes",
    "probe",
    "scan_game",
]
