"""PE header, section mapping, checksum and resource walking."""

from __future__ import annotations

import struct

import pytest

from adv32.formats.pe.mapping import apply, locate
from adv32.formats.pe.reader import compute_checksum, parse, read
from adv32.formats.pe.resources import list_resources
from adv32.formats.pe.sections import describe_flags, rows
from adv32.utils.errors import FormatError

import support


def test_header_fields_are_read_from_the_optional_header():
    image = parse(support.build_pe())
    assert image.machine == 0x014C
    assert image.is_64bit is False
    assert image.image_base == 0x400000
    assert image.entry_point == 0x1000


def test_sections_are_listed_in_file_order():
    image = parse(support.build_pe())
    assert [section.name for section in rows(image)] == [".text", ".data"]


def test_va_and_offset_map_both_ways():
    image = parse(support.build_pe())
    assert image.va_to_offset(0x400000 + 0x1000) == 0x400
    assert image.offset_to_va(0x400) == 0x400000 + 0x1000
    site = locate(image, "marker", va=0x401000)
    assert site.file_offset == 0x400
    assert site.section == ".text"


def test_unmapped_address_is_none_not_an_exception():
    image = parse(support.build_pe())
    assert image.va_to_offset(0x7FFF0000) is None
    with pytest.raises(ValueError):
        locate(image, "nowhere", va=0x7FFF0000)


def test_patch_capacity_is_enforced():
    image = parse(support.build_pe())
    site = locate(image, "marker", va=0x401000, capacity=9)
    patched = apply(image, site, b"patched!\x00")
    assert patched[0x400:0x409] == b"patched!\x00"
    with pytest.raises(ValueError):
        apply(image, site, b"x" * 10)


def test_missing_mz_is_rejected():
    with pytest.raises(FormatError):
        parse(b"ZM" + bytes(100))


def test_missing_pe_signature_is_rejected():
    data = bytearray(support.build_pe())
    data[0x40:0x44] = b"XX\x00\x00"
    with pytest.raises(FormatError):
        parse(bytes(data))


def test_checksum_matches_the_documented_algorithm():
    # The stored field is excluded from its own sum, so writing the computed
    # value back must reproduce it.
    data = support.build_pe(checksum=0)
    pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
    checksum_offset = pe_offset + 24 + 64
    value = compute_checksum(data, checksum_offset)
    patched = bytearray(data)
    struct.pack_into("<I", patched, checksum_offset, value)
    assert compute_checksum(bytes(patched), checksum_offset) == value


def test_section_flag_letters():
    assert describe_flags(0x60000020) == "XR"
    assert describe_flags(0x40000040) == "RD"
    assert describe_flags(0xC0000040) == "RWD"


def test_resource_walk_returns_nothing_for_an_image_without_one():
    assert list_resources(parse(support.build_pe())) == []


def test_read_is_the_file_entry_point(tmp_path):
    path = tmp_path / "sample.exe"
    path.write_bytes(support.build_pe())
    assert read(path).machine == 0x014C
