# Translation workflow

The loop is: extract rows, translate them, rebuild into a separate directory,
validate, then deploy.

## 1. Inventory

```bash
adv32 scan /path/to/game --output inventory.json
```

Counts by category and by confidence, plus duplicates and unknown files. An
unknown file is a research target, not an error.

## 2. Extract

```bash
adv32 extract /path/to/game/Advdata/MES --output rows.jsonl
```

One row per text command: file, command index, byte offset, opcode, kind, the
source text and any leading control prefix. The source snapshot is what makes
re-applying a database safe after a rebuild.

Separate reports are available for choice rows, speaker names and system text,
which are short, highly reused, and belong in a glossary rather than among story
lines.

## 3. Translate

Edit the `en` field in `rows.jsonl`, or import into a database and translate
there:

```bash
adv32 translate import rows.jsonl --database db.jsonl
adv32 translate export db.jsonl translated.csv --format csv
adv32 translate check db.jsonl --mes-dir /path/to/game/Advdata/MES
```

`check` is the gate. It reports duplicate keys, rows marked translated but
empty, characters with no CP932 form, payloads over the engine limit, inline
codes dropped from a translation, and rows whose source no longer matches the
script.

## 4. Rebuild

```bash
adv32 build /path/to/game/Advdata/MES db.jsonl build/ --stage
```

`--stage` rebuilds, then re-parses every written file and validates it. The
rebuild itself re-parses its own output and compares command count, opcode
sequence and label targets before writing; a file that fails is reported and not
written.

Only edited commands are re-encoded. Everything else is copied from its original
bytes, so a translation pass over a large directory does not disturb commands it
never touched.

## 5. Validate and deploy

```bash
adv32 validate build/ --show-warnings
```

`validate` returns a non-zero exit code on any error, and also when the
directory holds no scripts at all — an empty result is not a passing gate.

Copy the validated files over the game's `Advdata/MES` directory, keeping a
backup. Test in game; a build that passes every check can still read badly in
the rendered box, which is a wording problem rather than a format one.

## Text rules that bite

- An ASCII space is stored as U+3000. A narrow space becomes a `$` glyph.
- Full-width ASCII is the normal form for dialogue. Half-width ASCII renders but
  wastes cells, because the box is measured in full-width cells.
- `@` codes must be preserved where they appear. A translation that drops them
  loses its pauses, blinks and sound cues.
- `$n` is a line break stored as two bytes. It is not literal text.
