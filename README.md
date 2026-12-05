# ADV32 Toolkit

Standalone tools for inspecting, extracting, translating, rebuilding and
validating the resources of ADV32 / DalSegno visual novels.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

## Introduction

ADV32 is the scripting and graphics container family used by a number of
Japanese visual novels. A game ships its scenes as `.MES` scripts, its art as
`.CRX` images, and its logic in a PE executable that interprets both. The
formats are undocumented; what is known about them has been worked out by
reading the shipped files and, where possible, the engine itself.

This toolkit is a static analysis and translation pipeline for those formats.
It reads a game directory, classifies every file, decodes scripts into
editable rows, records translations against a source snapshot, rebuilds the
containers, and validates the result before anything overwrites a file. It
does not play scenes, and it does not depend on the game being installed to
run its tests.

Design rules the toolkit holds to:

- The parser never guesses. A construct that is not understood is reported with
  its exact offset, not skipped.
- Nothing is reinterpreted globally. Where an opcode's meaning depends on
  context, the context rule is named and the command keeps its original bytes
  and index.
- Every format claim has a confidence level, and the docs say what was verified
  against real files and what was inferred.
- A rebuild that fails structural verification is reported and not written.

What is implemented today, verified against a full shipping game (133 scripts,
208,500 commands, 791 graphics):

- MES reader, writer and validator, with byte-identical round-trip on every
  untouched file.
- Engine text codec: CP932 shifted by `0x20`, full-width transform, single-byte
  control codes and line breaks preserved.
- CRX decoder for 24bpp, 32bpp and paletted frames, all five per-row filters,
  PNG export without an image library, and a re-encoder.
- PE inspection: sections, resources, strings, offset/VA mapping, checksum.
- Translation database with source-snapshot guards and a pre-build checker.

See [docs/](docs/) for the format notes and the confidence vocabulary.

## Credits

This work stands on the reverse engineering done by others.

- **[arisa32](https://github.com/Atho64/arisa32)** by Atho64, and the
  **[SakuraSymphonyReTranslation fork](https://github.com/SakuraSymphonyReTranslation/arisa32)**
  — a C++17 reimplementation of the adv32 runtime. Its `crx.cpp` and
  `mesopcode.cpp` are the authoritative source for the CRX header layout, the
  five per-row filters, the colour-depth rules and the MES opcode profiles. The
  CRX reader here was reconstructed from it and checked byte-for-byte against it
  on real files. The project notes that its own code was largely LLM-generated
  and is not exhaustively validated, so its findings are treated as strong
  evidence rather than gospel — every claim taken from it was re-verified
  against the shipping data.
- **[Dal Segno](https://en.wikipedia.org/wiki/Dal_Segno_(visual_novel))** by
  Circus — the game whose files this toolkit was developed against and
  validated on. No game data is distributed with this repository.
- The wider visual-novel reverse engineering community whose notes on ADV
  engines, MES containers and CP932 text encoding made the format work
  tractable.

If you have corrected a format detail in this toolkit, please open an issue with
the file and offset so the docs can record it.

## Install

```bash
python3 -m pip install -e .
adv32 --help
```

Requires Python 3.11 or newer. No runtime dependency outside the standard
library; PNG output is written with `zlib` and `struct`.

## Quick start

```bash
# What is in this directory?
adv32 scan /path/to/game

# What does one script contain?
adv32 mes /path/to/game/Advdata/MES/SCENE.MES --structure
adv32 mes /path/to/game/Advdata/MES/SCENE.MES --index 12

# Pull every translatable row out of a script directory.
adv32 extract /path/to/game/Advdata/MES --output rows.jsonl

# Build a translation database, then look at what is left to do.
adv32 translate import rows.jsonl --database db.jsonl
adv32 translate check db.jsonl --mes-dir /path/to/game/Advdata/MES

# Rebuild into a separate directory and gate the result.
adv32 build /path/to/game/Advdata/MES db.jsonl build/ --stage
adv32 validate build/
```

## Commands

| Command | Purpose |
| --- | --- |
| `scan` | Walk a game directory and classify every file with a confidence level. |
| `mes` | Show a script's structure, list its commands, or dump bytes. |
| `extract` | Write translatable rows as JSONL; optionally export graphics. |
| `translate import\|export\|check` | Maintain the translation database. |
| `build` | Apply a database to a script directory. `--stage` also validates. |
| `validate` | Check every script against the engine's payload and box limits. |
| `crx` | Survey graphics containers, or export decoded frames as PNG. |
| `pe` | Inspect an executable: sections, resources, strings, offset lookup. |
| `codec decode\|encode\|roundtrip` | Work with the engine's text transform directly. |
| `compare` | Diff two files, either as bytes or as MES command streams. |
| `opcodes` | Print the opcode reference, marking the context-dependent ones. |
| `profiles` | List the built-in engine profiles. |

Add `--profile-file myprofile.json` to run against an engine variant that ships
no built-in profile. See [docs/profiles.md](docs/profiles.md).

## Guarantees

These are enforced by tests, not just intended:

- An unmodified script rebuilds byte-for-byte.
- A command the user never edited is written from its original bytes, so a
  partially understood file still round-trips.
- Opcode `0x64` is never reinterpreted globally. It carries choice text only
  directly after a `0x55` label; changing the rule globally would shift every
  following command index and invalidate every translation key.
- A translation whose source text no longer matches the script is skipped and
  reported, never applied.
- A rebuild whose result fails structural verification is reported and not
  written.

## Documentation

- [docs/workflow.md](docs/workflow.md) — the translation loop in detail.
- [docs/format-mes.md](docs/format-mes.md) — script container layout.
- [docs/format-crx.md](docs/format-crx.md) — graphics container layout.
- [docs/format-pe.md](docs/format-pe.md) — executable inspection and patching.
- [docs/profiles.md](docs/profiles.md) — profiles and engine variants.
- [docs/confidence.md](docs/confidence.md) — what each confidence level means.

## Scope

This is a static toolkit. It reads and writes files; it is not a game engine and
does not play scenes. Previewing decoded graphics and inspecting parsed
commands is supported, and that is where it stops.

## License

MIT. See [LICENSE](LICENSE).
