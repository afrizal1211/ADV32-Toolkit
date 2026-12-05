# Executable inspection

`adv32 pe` reads the parts of a PE image needed to inspect it and to relocate
resources: the section table, the optional-header fields that describe the image
and the file-offset to virtual-address mapping.

```bash
adv32 pe GAME.exe                # summary and sections
adv32 pe GAME.exe --sections     # section table only
adv32 pe GAME.exe --resources    # resource leaves
adv32 pe GAME.exe --strings      # ASCII strings with file offset and VA
adv32 pe GAME.exe --find 'text'  # every occurrence of a byte sequence
```

## Mapping

`PeImage.va_to_offset` and `PeImage.offset_to_va` convert between the two
spaces. A virtual address inside the headers maps to the same file offset. An
address outside every section returns `None` rather than raising, because
searching is a normal operation on a partial read.

## Patching sites

`adv32.formats.pe.mapping` turns a documented virtual address into a patch site
with a capacity, and returns a modified copy of the image bytes. The capacity
guard exists because an in-place edit that overruns its slot corrupts whatever
follows it.

```python
from adv32.formats.pe.mapping import apply, locate
from adv32.formats.pe.reader import read

image = read("GAME.exe")
site = locate(image, "font face", va=0x4824D8, capacity=13)
patched = apply(image, site, b"M+ 1c heavy")
```

The slot holds the 13-byte CP932 encoding of `ＭＳ ゴシック` followed by a NUL,
so a shorter replacement must be NUL-padded to the original length. Padding
within the slot keeps every following byte where the engine expects it.

## Checksum

`compute_checksum` reproduces the standard PE checksum: a folded 16-bit sum of
16-bit words over the file with the checksum field itself excluded, plus the file
size. A shipping executable sometimes carries a stale stored value; recomputing
after a patch is the caller's decision, not an automatic step, because some
build tools also leave it stale.

## Strings

`scan_ascii` reports printable runs with both the file offset and the virtual
address, which is the pair needed to find a patch site from a documented address.
