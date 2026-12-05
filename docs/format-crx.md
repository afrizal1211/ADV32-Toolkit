# CRX graphics container

```
+0x00  "CRXG" magic
+0x04  i16 offset_x
+0x06  i16 offset_y
+0x08  u16 width
+0x0a  u16 height
+0x0c  u16 compression     1 = custom LZ77, 2 and 3 = zlib
+0x0e  u16 flags           bit 0x10: a u32 body length follows the header
+0x10  u16 colors          0 = 24bpp, 1 = 32bpp, otherwise 8bpp palette
+0x12  u16 mode            alpha arrangement for 32bpp frames
+0x14  optional blocks, in this order:
         palette            8bpp only: 0x100 entries of 3 or 4 bytes
         registry           compression >= 3: u32 count, count * 0x10 bytes
         body length        flags bit 0x10 only: u32
         zlib stream
```

Bytes per pixel follow `colors`, not the container: `0` is 24bpp, `1` is 32bpp,
anything else is 8bpp. Row width is exactly `width * bytes_per_pixel`. Rows are
not padded to a four-byte boundary.

## Rows and filters

Each row starts with a filter id, then that row's payload:

| Filter | Payload | Meaning |
| --- | --- | --- |
| `0` | `row_stride` bytes | horizontal delta against the previous pixel |
| `1` | `row_stride` bytes | vertical delta against the row above |
| `2` | `row_stride` bytes | diagonal delta against the row above, shifted one pixel left |
| `3` | `row_stride` bytes | vertical delta against the row above, shifted one pixel right |
| `4` | variable | per-channel run-length encoding |

The first row's "row above" is all zeroes. Filter 0 leaves the first pixel of
each row as its literal value, because its delta is against zero.

Filter 4 is the reason the body size cannot be computed from the header. Each
channel is encoded separately: a literal value, then either a different literal
or a repeat marker followed by a count. A reader that assumes a fixed row size
misaligns every following row.

All five filters appear in shipping data. Reading the filter byte as padding and
always applying filter 0 produces a plausible image for most files and noise for
the rest.

## Verified coverage

All 791 CRX files in the reference game decode with these rules and consume
their decompressed stream exactly. 678 are 24bpp, 111 are 32bpp, and two use a
lowercase extension that a case-sensitive glob misses. Filter histogram over all
rows: `0` 198786, `1` 272502, `2` 34183, `3` 29475, `4` 27969.

The reconstruction was checked byte-for-byte against an independent C decoder
on samples covering every filter and both colour depths.

## 32bpp alpha

32bpp frames store `alpha, blue, green, red` per pixel. `mode` decides how the
alpha byte is read:

| Mode | Alpha |
| --- | --- |
| `0` | inverted, `0xFF ^ stored` |
| `1`, `2` | stored value used directly |

Every shipping 32bpp frame in the reference game uses mode 0.

## Transparency key

24bpp and palette frames treat magenta `R=0xFF G=0x00 B=0xFF` as fully
transparent on export.

## PNG export

`adv32 crx <file> --extract out/` writes a PNG per decoded frame using only
`zlib` and `struct`. Rows are flipped vertically on export, matching how the
engine draws them.

## Rebuilding

`adv32.rebuilding.crx_builder` re-encodes every row with filter 0 and
recompresses the body. Header fields, palette, and the registry block are copied
from the original, so geometry and canvas registration survive. The writer
re-parses its own output and refuses to return a file this reader cannot decode.

## Open questions

- `compression == 1` is a custom LZ77 stream with a 64KB ring window. No file in
  the reference game uses it, and it is not implemented.
- The `0x10`-byte registry entries carry a canvas size at `+0x04`. The remaining
  fields are not identified.
