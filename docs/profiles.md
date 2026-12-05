# Profiles

A profile describes one engine variant's script layout. Everything the parser
needs to vary between engines lives in the profile, so the readers stay
engine-agnostic.

```bash
adv32 profiles
adv32 --profile dsif_adv32 validate build/
adv32 --profile-file myengine.json mes script.MES --structure
```

The `ADV32_PROFILE` environment variable sets the default profile id.

## Fields

| Key | Meaning |
| --- | --- |
| `id`, `name` | Identity shown by `adv32 profiles`. |
| `version_prefix` | Bytes that start the command stream, e.g. `a1a100`. Also how the label dialect is detected. |
| `header_size` | Length of that prefix. |
| `ranges` | `{start, end, kind}` opcode ranges, `start` inclusive and `end` exclusive. |
| `layouts` | Byte rules per kind: `fixed_size`, or `prefix_size` plus a NUL terminator. |
| `label_flag_mask`, `label_offset_mask` | How a label entry splits into offset and flags. |
| `text_opcodes`, `speaker_opcodes` | Opcodes that carry text and speaker names. |
| `obfuscated_kinds` | Kinds stored as CP932 minus `0x20`. |
| `context_rules` | Position-dependent reinterpretations. |
| `setstr_limit` | Maximum stored payload size for one text command. |
| `box_lines`, `box_cells` | Rendered dialogue box limits. |

## Context rules

A context rule changes how one opcode is read when a neighbour matches a
condition:

```json
{
  "opcode": 100,
  "when": "previous_command_opcode_is_85",
  "kind": "choice_text",
  "confidence": "confirmed",
  "reason": "Opcode 0x64 directly after a 0x55 label command stores the visible option text."
}
```

Supported conditions are `previous_command_opcode_is_<hex>` and
`next_command_opcode_is_<hex>`.

Rules exist because a flat table would be wrong for at least one opcode. Never
replace a rule with a global range change: that alters a command's byte length,
shifts every following command and invalidates every translation key that names
a command index.

## Adding a variant

Copy the closest built-in profile, change the layout fields, and pass it with
`--profile-file`. A built-in profile is worth adding only once the same layout
is understood well enough to state every field; an unknown field set guesses at
the format instead of documenting it.
