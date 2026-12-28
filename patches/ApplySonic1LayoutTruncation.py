#!/usr/bin/env python3
"""Make Sonic 1 truncated layout resources load safely by zero-filling absent cells."""
from pathlib import Path
import re

matches = [
    p for p in Path("source").rglob("LayoutCodec.cs")
    if p.parent.name == "Formats" and p.parent.parent.name == "SonLVL.Core"
]
if len(matches) != 1:
    raise SystemExit(f"Expected one SonLVL.Core/Formats/LayoutCodec.cs; found {len(matches)}")

path = matches[0]
text = path.read_text(encoding="utf-8-sig")
marker = "private static (ushort[,] Tiles, bool[,] Loop) ReadS1Plane(byte[] raw)"
start = text.find(marker)
if start < 0:
    raise SystemExit("ReadS1Plane(byte[] raw) not found")

open_brace = text.find("{", start)
if open_brace < 0:
    raise SystemExit("ReadS1Plane opening brace not found")
depth = 0
end = -1
for i in range(open_brace, len(text)):
    if text[i] == "{":
        depth += 1
    elif text[i] == "}":
        depth -= 1
        if depth == 0:
            end = i + 1
            break
if end < 0:
    raise SystemExit("ReadS1Plane closing brace not found")

current = text[start:end]
if "int available = Math.Max(0, Math.Min(width * height, raw.Length - 2));" in current:
    if "for (int index = 0; index < available; index++)" not in current:
        raise SystemExit("ReadS1Plane has inconsistent partial-data handling")
    print("Sonic 1 layout zero-fill handling is already present; verified.")
else:
    replacement = '''private static (ushort[,] Tiles, bool[,] Loop) ReadS1Plane(byte[] raw)
    {
        if (raw.Length < 2) throw new InvalidDataException("Layout Sonic 1 inválido: cabeçalho incompleto.");
        int width = raw[0] + 1, height = raw[1] + 1;
        if (width > 64 || height > 8 || (long)width * height > 512)
            throw new InvalidDataException("Dimensões Sonic 1 fora do limite.");
        var tiles = new ushort[width, height];
        var loop = new bool[width, height];
        int available = Math.Max(0, Math.Min(width * height, raw.Length - 2));
        int p = 2;
        for (int index = 0; index < available; index++)
        {
            int x = index % width, y = index / width;
            byte value = raw[p++];
            tiles[x, y] = (ushort)(value & 0x7F);
            loop[x, y] = (value & 0x80) != 0;
        }
        return (tiles, loop);
    }'''
    text = text[:start] + replacement + text[end:]
    path.write_text(text, encoding="utf-8")
    print(f"Applied Sonic 1 truncated-layout zero-fill fix: {path}")
