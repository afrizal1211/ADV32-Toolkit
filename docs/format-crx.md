# CRX graphics container

```
+0x00  "CRXG" magic
+0x04  u32 * 4 flags and reserved fields
+0x24  u32 width_and_height      (height << 16) | width
+0x28  u32 compressed_length
+0x2c  zlib stream
```

The decompressed body holds BGR24 pixels, one row per `width * 3` bytes, plus
one padding byte before each row. Bytes are horizontally delta-encoded per row.

## Detecting the layout

The declared pixel count decides whether a body fits:

| Body size | Layout | Handling |
| --- | --- | --- |
| `(width * 3 + 1) * height` | `bgr24-padded` | decode, export, rebuild |
| `width * 3 * height` | `bgr24` | decode, export, rebuild |
| anything else | `variant` | report only |

A `variant` body declares its dimensions but stores a different packing. Forcing
it through the BGR24 path produces noise, so the reader refuses and the survey
lists it for further research. In one shipping game this is 140 of 789 graphics,
all CG and event frames.

## Delta decoding

Each row is independent. The first pixel of a row is a delta against zero, so its
stored bytes are its value. Every later pixel adds to the pixel three bytes
before it, channel by channel. A decoder that starts at the second pixel silently
loses the first column of every row.

## PNG export

`adv32 crx <file> --extract out/` writes a PNG per decoded frame. It uses only
`zlib` and `struct`, so no image library is required. Rows are flipped
vertically on export, matching how the engine draws them.

## Rebuilding

`adv32.rebuilding.crx_builder` re-packs and recompresses a decoded frame while
preserving the original dimensions and flags. It refuses a `variant` body and
refuses a pixel buffer whose size does not match the declared dimensions.
