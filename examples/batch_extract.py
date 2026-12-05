"""Extract every script in a directory and summarise the result as JSON.

    python3 examples/batch_extract.py path/to/Advdata/MES output.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Run from a checkout without installing: put the package root on the path.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from adv32.extraction.metadata import extract_game


def main(directory: str, output: str) -> int:
    bundle = extract_game(directory)
    payload = bundle.summary()
    payload["speakers"] = [
        {"name": entry.name, "count": entry.count, "files": sorted(entry.files)}
        for entry in bundle.speakers
    ]
    payload["choices"] = [
        {"file": entry.file, "cmd_idx": entry.command_index, "jp": entry.text, "label_key": entry.label_key}
        for entry in bundle.choices
    ]
    Path(output).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(bundle.summary())
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__.strip())
        raise SystemExit(2)
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
