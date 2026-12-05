"""Report what one MES file contains, without the CLI.

    python3 examples/inspect_script.py path/to/SCENE.MES
"""

from __future__ import annotations

import sys
from pathlib import Path

# Run from a checkout without installing: put the package root on the path.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from adv32.codecs.control_codes import code_inventory
from adv32.formats.mes.reader import read


def main(path: str) -> int:
    mes = read(path)
    dialogue = mes.dialogue_commands
    print(f"{mes.name}: {len(mes.commands)} commands, {len(mes.labels)} labels")
    print(f"dialogue rows: {len(dialogue)}")
    if mes.warnings:
        print(f"warnings: {len(mes.warnings)}")
        for warning in mes.warnings:
            print(f"  {warning}")
    for command in dialogue[:20]:
        text = (command.text or "").replace("\n", "\\n")
        print(f"  #{command.index:<4} {command.kind:<12} {text[:60]}")
    codes: dict[str, int] = {}
    for command in dialogue:
        for code, count in code_inventory(command.text or "").items():
            codes[code] = codes.get(code, 0) + count
    if codes:
        print("control codes:")
        for code, count in sorted(codes.items(), key=lambda item: -item[1])[:10]:
            print(f"  {code:<10} {count}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__.strip())
        raise SystemExit(2)
    raise SystemExit(main(sys.argv[1]))
