"""Shared utilities."""

from .binary import Span, find_nul, hexdump, read_u16, read_u32
from .errors import (
    Adv32Error,
    EncodingError,
    FormatError,
    ProfileError,
    RebuildError,
    SourceGuardError,
    TruncatedFileError,
    UnencodableCharacterError,
)
from .hashing import sha256_bytes, sha256_file

__all__ = [
    "Adv32Error",
    "EncodingError",
    "FormatError",
    "ProfileError",
    "RebuildError",
    "SourceGuardError",
    "Span",
    "TruncatedFileError",
    "UnencodableCharacterError",
    "find_nul",
    "hexdump",
    "read_u16",
    "read_u32",
    "sha256_bytes",
    "sha256_file",
]
