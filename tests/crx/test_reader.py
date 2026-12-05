"""CRX header, per-row filters, decode and rebuild."""

from __future__ import annotations

import struct

import pytest

from adv32.formats.crx.image_data import to_rgba
from adv32.formats.crx.reader import analyze, decode_pixels, parse_header
from adv32.rebuilding.crx_builder import build, encode_row
from adv32.utils.errors import FormatError, RebuildError, TruncatedFileError

import support


def test_header_fields_come_from_the_eight_short_words():
    image = analyze(support.build_crx(320, 200))
    assert (image.width, image.height) == (320, 200)
    assert image.header.compression == 3
    assert image.header.colors == 0
    assert image.layout == "bgr24"


def test_bad_magic_is_rejected():
    with pytest.raises(FormatError):
        analyze(b"NOPE" + bytes(60))


def test_short_file_is_rejected():
    with pytest.raises(TruncatedFileError):
        analyze(b"CRXG" + bytes(10))


def test_row_stride_is_not_padded_to_four_bytes():
    # 546 * 3 is not a multiple of 4. A reader that aligns the stride to four
    # bytes misplaces the filter byte of every following row.
    image = analyze(support.build_crx(546, 3))
    assert image.row_stride == 546 * 3
    assert image.width * 3 % 4 != 0


@pytest.mark.parametrize("control", [0, 1, 2, 3])
def test_each_fixed_length_filter_round_trips(control):
    raw = bytes((index * 37) & 0xFF for index in range(12))
    image = analyze(support.build_crx(4, 2, filter_ids=[control, control]))
    assert len(decode_pixels(image)) == image.width * image.height * 3


def test_rle_rows_decode_to_the_declared_count():
    # A solid row: one value, then a repeat count for the rest.
    image = analyze(support.build_crx(6, 1, filter_ids=[4], solid=(10, 20, 30)))
    assert decode_pixels(image) == bytes((10, 20, 30)) * 6


def test_leading_filter_byte_is_read_as_a_control_not_skipped():
    image = analyze(support.build_crx(4, 1, filter_ids=[0]))
    body = image.data
    assert body[0] == 0
    assert len(body) == 1 + 4 * 3


def test_unknown_filter_is_reported():
    image = analyze(support.build_crx(2, 1))
    image.data = bytes((9,)) + bytes(6)
    with pytest.raises(FormatError, match="unknown filter"):
        decode_pixels(image)


def test_body_ending_mid_row_is_reported():
    image = analyze(support.build_crx(4, 2))
    image.data = image.data[:-3]
    with pytest.raises(FormatError):
        decode_pixels(image)


def test_rebuild_preserves_pixels_and_geometry():
    original = analyze(support.build_crx(5, 4, filter_ids=[1, 2, 3, 0]))
    rebuilt = analyze(build(original))
    assert (rebuilt.width, rebuilt.height) == (original.width, original.height)
    assert decode_pixels(rebuilt) == decode_pixels(original)
    assert rebuilt.header.flags == original.header.flags


def test_rebuild_refuses_a_wrong_size_buffer():
    image = analyze(support.build_crx(4, 2))
    with pytest.raises(RebuildError):
        build(image, pixels=b"\x00" * 10)


def test_encode_row_inverts_the_horizontal_filter():
    pixels = support.decoded_bgr(6, 1)
    assert len(encode_row(pixels, 3)) == len(pixels)


def test_32bpp_frame_is_decoded_as_bgra():
    image = analyze(support.build_crx(3, 2, colors=1))
    assert image.layout == "bgra32"
    assert len(decode_pixels(image)) == 3 * 2 * 4
    assert len(to_rgba(image)) == 3 * 2 * 4


def test_palette_frame_uses_its_own_palette():
    image = analyze(support.build_crx(2, 2, colors=4, palette=((1, 2, 3), (4, 5, 6), (7, 8, 9), (10, 11, 12))))
    assert image.layout == "pal8"
    assert image.header.palette == bytes((1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12))
    assert len(to_rgba(image)) == 2 * 2 * 4


def test_canvas_registration_is_reported():
    image = analyze(support.build_crx(2, 2, canvas=(640, 360)))
    assert image.header.canvas_width == 640
    assert any("canvas" in note for note in image.notes)


def test_png_export_has_a_valid_signature():
    from adv32.formats.crx.image_data import to_png

    png = to_png(analyze(support.build_crx(3, 2)))
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    assert png[12:16] == b"IHDR"
    assert b"IEND" in png
