# ADV32 Toolkit

Standalone tools for inspecting, extracting, translating, rebuilding and
validating the resources of ADV32 / DalSegno visual novels.

The toolkit parses the game's own containers. It does not need a game
installation to run its tests, and it never writes into a source directory.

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
