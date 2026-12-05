"""Binary signature probing.

Signatures answer "what does this file actually contain", independent of its
extension. Extensions in shipped games are routinely wrong or incomplete.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Signature:
    format_id: str
    magic: bytes
    at_offset: int
    description: str


SIGNATURES: tuple[Signature, ...] = (
    Signature("CRX", b"CRXG", 0, "CRX graphics container"),
    Signature("PE", b"MZ", 0, "DOS/PE image"),
    Signature("ZIP", b"PK\x03\x04", 0, "ZIP archive"),
    Signature("PNG", b"\x89PNG\r\n\x1a\n", 0, "PNG image"),
    Signature("JPEG", b"\xff\xd8\xff", 0, "JPEG image"),
    Signature("OGG", b"OggS", 0, "Ogg audio"),
    Signature("RIFF", b"RIFF", 0, "RIFF container (WAV/AVI)"),
    Signature("TTF", b"\x00\x01\x00\x00", 0, "TrueType font"),
    Signature("OTF", b"OTTO", 0, "OpenType font"),
    Signature("TTC", b"ttcf", 0, "TrueType collection"),
    Signature("PDF", b"%PDF", 0, "PDF document"),
    Signature("CAB", b"MSCF", 0, "Microsoft cabinet"),
)

PE_OFFSET_LOCATION = 0x3C
PE_MAGIC = b"PE\x00\x00"


def is_pe(data: bytes) -> bool:
    if len(data) < 0x40 or data[:2] != b"MZ":
        return False
    offset = int.from_bytes(data[PE_OFFSET_LOCATION : PE_OFFSET_LOCATION + 4], "little")
    return 0 <= offset <= len(data) - 4 and data[offset : offset + 4] == PE_MAGIC


def probe(data: bytes) -> list[Signature]:
    found = []
    for signature in SIGNATURES:
        window = data[signature.at_offset : signature.at_offset + len(signature.magic)]
        if window == signature.magic:
            found.append(signature)
    if any(item.format_id == "PE" for item in found) and not is_pe(data):
        found = [item for item in found if item.format_id != "PE"]
    return found


def looks_like_mes(data: bytes) -> bool:
    """A MES file starts with a plausible label count and a version prefix.

    The prefix sits after the label table, so the check reads the count rather
    than scanning the whole file for 0xa1 0xa1.
    """
    # Smallest possible file: a u32 label count, the 3-byte version prefix, and
    # one command byte.
    if len(data) < 8:
        return False
    count = int.from_bytes(data[:4], "little")
    if count > 0x4000:
        return False
    for stride, trailer in ((6, 0), (4, 0)):
        code_offset = 4 + count * stride + trailer
        if code_offset + 2 <= len(data) and data[code_offset : code_offset + 2] == b"\xa1\xa1":
            return True
    return False
