"""CRX header, delta decode and rebuild."""

from __future__ import annotations

import pytest

from adv32.formats.crx.reader import analyze, decode_pixels, decode_row
from adv32.rebuilding.crx_builder import build, encode_row
from adv32.utils.errors import FormatError, RebuildError

import support


def test_header_dimensions_come_from_the_packed_field():
    image = analyze(support.build_crx(320, 200))
    assert (image.width, image.height) == (320, 200)
    assert image.layout == "bgr24-padded"


def test_bad_magic_is_rejected():
    with pytest.raises(FormatError):
        analyze(b"NOPE" + bytes(60))


def test_short_file_is_rejected():
    with pytest.raises(FormatError):
        analyze(b"CRXG" + bytes(10))


def test_first_pixel_is_preserved():
    # Delta encoding leaves the first pixel a delta against zero, so its stored
    # bytes are its value; a decoder that starts at the second pixel drops it.
    raw = bytes((0x10, 0x20, 0x30, 0x01, 0x02, 0x03))
    assert decode_row(raw) == bytes((0x10, 0x20, 0x30, 0x11, 0x22, 0x33))


def test_output_fits_tightest_calling_convention():
    """The declared image must be fully covered, one first pixel included."""
    image = analyze(support.build_crx(4, 3))
    pixels = decode_pixels(image)
    assert len(pixels) == image.width * image.height * 3
    assert pixels == support.decoded_bgr(4, 3)


def test_unpadded_body_is_detected_and_decoded_without_the_padding_skip():
    image = analyze(support.build_crx(4, 3, padded=False))
    assert image.layout == "bgr24"
    assert decode_pixels(image) == support.decoded_bgr(4, 3)


def test_variant_body_is_reported_not_forced():
    data = support.build_crx(4, 3)
    # Rebuild with a body of the wrong size to land in the variant branch.
    import struct
    import zlib

    body = b"\x00" * 7
    compressed = zlib.compress(body)
    header = b"CRXG" + struct.pack("<9I", *support.crx_fields(4, 3)[:9]) + struct.pack("<I", len(compressed))
    image = analyze(header + compressed)
    assert image.layout == "variant"
    with pytest.raises(FormatError):
        decode_pixels(image)
    with pytest.raises(RebuildError):
        build(image)


def test_rebuild_preserves_pixels_and_dimensions():
    original = analyze(support.build_crx(5, 4))
    rebuilt = analyze(build(original))
    assert (rebuilt.width, rebuilt.height) == (original.width, original.height)
    assert rebuild_pixels_equal(original, rebuilt)


def rebuild_pixels_equal(left, right) -> bool:
    return decode_pixels(left) == decode_pixels(right)


def test_encode_row_inverts_decode_row():
    pixels = support.decoded_bgr(6, 1)
    for offset in range(0, len(pixels), 3):
        row = pixels[offset : offset + 18]
        assert decode_row(encode_row(row)) == row


def test_png_export_has_a_valid_signature():
    from adv32.formats.crx.image_data import to_png

    png = to_png(analyze(support.build_crx(3, 2)))
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    assert png[12:16] == b"IHDR"
    assert b"IEND" in png
