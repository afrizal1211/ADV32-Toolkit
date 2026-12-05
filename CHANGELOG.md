# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions follow
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-05

First release.

### Added

- MES reader with a context rule for opcode `0x64`, keeping command indices
  stable across the two interpretations.
- MES writer that re-encodes only edited commands, so untouched files round-trip
  byte-for-byte.
- Engine text codec: CP932 minus `0x20`, full-width transform, `$n` line break
  and inline `@` control codes kept single-byte.
- Validation against the engine's payload limit and per-page box limits.
- Translation database with source-snapshot guards, JSONL/JSON/CSV export and a
  checker for unencodable text, oversized payloads and dropped control codes.
- Rebuild pipeline that re-parses its own output and refuses to write a file
  whose structure changed.
- CRX graphics reader (BGR24, per-row padding byte, horizontal delta), PNG
  export without an image library, and a re-encoder.
- PE reader: sections, resources, ASCII strings, offset/VA mapping, checksum.
- Game directory scanner with per-file confidence levels and duplicate detection.
- CLI with `scan`, `mes`, `extract`, `translate`, `build`, `validate`, `crx`,
  `pe`, `codec`, `compare`, `opcodes` and `profiles`.

### Known limits

- CRX files that store a different pixel packing are reported as `variant` and
  are neither exported nor rebuilt. In one shipping game this is 140 of 789
  graphics, all CG and event frames.
- A handful of payloads in shipping scripts contain byte pairs that are not
  valid CP932. They decode to U+FFFD and are left untouched on rebuild.
