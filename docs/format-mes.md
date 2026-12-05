# MES script container

A `.MES` file holds a label table, a version prefix and a stream of commands.

## Header

```
u32  label_count
{ u32 offset_and_flags } * label_count
{ u16 label_id } * label_count      6-byte dialect only
u8[3] version_prefix                 e.g. a1 a1 00
commands...
```

Label offsets are relative to the start of the command stream, not to the file.
`offset_and_flags` packs the offset in the low 24 bits and the flags in the top
byte.

Two dialects exist. The 6-byte dialect stores a trailing `u16` id per label; the
4-byte dialect does not and implies sequential ids. The dialect is detected from
where the version prefix sits, because that position depends on the table size.

## Command classes

The opcode decides the class:

| Range | Class | Layout |
| --- | --- | --- |
| `< 0x01` | `nop` | one byte |
| `0x01..0x38` | `param2` | opcode plus two `u8` arguments |
| `0x39..0x40` | `paramstr` | opcode, `u8` selector, CP932 text, NUL |
| `0x41..0x5e` | `str` | opcode, CP932 text, NUL |
| `0x5f..0x63` | `text` | opcode, obfuscated text, NUL |
| `>= 0x64` | `words4` | opcode plus four `u16` values, 9 bytes |

`text` and `choice_text` bodies are stored obfuscated: CP932 minus `0x20` per
byte. Every other class stores plain CP932 or raw bytes.

## The context rule for `0x64`

`0x64` is normally a 9-byte word command. Directly after a `0x55` label command
it instead carries the visible choice string as NUL-terminated obfuscated text.

The rule is evaluated per command, during the first pass, before the byte length
of that command is measured. Changing it globally would change the length of
some command and shift every command after it, which invalidates every
translation key that names a command index. So the profile records the rule and
the reader applies it with a neighbour check.

The reader reports `confidence confirmed` on a command interpreted by a context
rule and leaves the rule's reason in `command.context["rule"]`.

## Text and control codes

Display text may contain inline codes such as `@b1` (blink), `@w1` (wait),
`@t38` (delay), `@se364` (sound) and `@n` (page break). A code is stored as its
own characters minus `0x20`, one byte per character, wherever it appears. `$n`
is a line break stored as the two bytes `04 4e`.

An encoder that widens these to full-width glyphs turns a live engine command
into visible text. Codes must be split out and written single-byte.

A literal `@` or `$` that is *not* part of a code is also kept narrow. Widening
it changes the stored stream the engine reads.

## Limits

- A text payload must fit 260 bytes. The engine compares against `0x104`.
- The dialogue box holds 3 lines per page and 39 full-width cells per line.
  `@n` starts a new page, so the line limit applies per page.

`adv32 validate` checks both. The line-width check measures rendered cells after
stripping codes, because a code is not a glyph the renderer places.
