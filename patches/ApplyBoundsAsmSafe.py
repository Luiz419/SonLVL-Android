#!/usr/bin/env python3
"""Safely update camera/level bounds in disassembly ASM tables.

This tool is deliberately conservative: it edits only a uniquely identified
label row supplied by the user, keeps a .bak copy, and refuses ambiguous
matches. It does not alter runtime/dynamic boundary logic.
"""
from __future__ import annotations
import argparse
import re
import shutil
from pathlib import Path

HEX_WORD = re.compile(r"\$[0-9A-Fa-f]{1,4}")

def parse_word(value: str) -> int:
    value = value.strip()
    number = int(value[1:], 16) if value.startswith("$") else int(value, 0)
    if not 0 <= number <= 0xFFFF:
        raise argparse.ArgumentTypeError("bound must fit an unsigned 16-bit word")
    return number

def asm_word(value: int) -> str:
    return f"${value:04X}"

def replace_label_row(path: Path, label: str, values: list[int], backup: bool) -> None:
    if not path.is_file():
        raise FileNotFoundError(path)
    source = path.read_text(encoding="utf-8-sig")
    # Match label declaration and its immediate data line (dc.w/dc.l).
    pattern = re.compile(
        rf"(?m)^(\s*{re.escape(label)}\s*:\s*\n\s*(?:dc\.[wl]\s+[^\n]*))$",
        re.IGNORECASE,
    )
    matches = list(pattern.finditer(source))
    if len(matches) != 1:
        raise RuntimeError(f"Expected one ASM row for label '{label}', found {len(matches)}")
    old_block = matches[0].group(1)
    data_match = re.search(r"(?im)^\s*dc\.[wl]\s+([^\n]+)$", old_block)
    if not data_match:
        raise RuntimeError(f"Label '{label}' has no supported dc.w/dc.l data row")
    old_values = [x.strip() for x in data_match.group(1).split(",")]
    if len(old_values) != len(values):
        raise RuntimeError(
            f"Label '{label}' has {len(old_values)} values; supplied {len(values)}. "
            "No edit performed."
        )
    directive = re.search(r"(?im)^\s*(dc\.[wl])", data_match.group(0)).group(1)
    new_data = ", ".join(asm_word(v) for v in values)
    new_block = re.sub(r"(?im)(^\s*dc\.[wl]\s+)[^\n]+$", rf"\g<1>{new_data}", old_block)
    updated = source[:matches[0].start()] + new_block + source[matches[0].end():]
    if updated == source:
        print(f"{label}: values already match; file unchanged")
        return
    if backup:
        backup_path = path.with_suffix(path.suffix + ".bak")
        if backup_path.exists():
            raise FileExistsError(f"Backup already exists: {backup_path}; move it before retrying")
        shutil.copy2(path, backup_path)
        print(f"Backup: {backup_path}")
    path.write_text(updated, encoding="utf-8")
    # Read-back validation: label remains unique and values are present.
    verify = path.read_text(encoding="utf-8")
    if len(list(pattern.finditer(verify))) != 1 or new_data not in verify:
        raise RuntimeError("Read-back validation failed after write")

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asm_file", type=Path)
    parser.add_argument("--label", required=True, help="exact ASM table label")
    parser.add_argument("--bounds", required=True, nargs="+", type=parse_word,
                        metavar="WORD", help="replacement words in table's original order")
    parser.add_argument("--no-backup", action="store_true")
    args = parser.parse_args()
    replace_label_row(args.asm_file, args.label, args.bounds, not args.no_backup)
    print("ASM bounds update validated.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
