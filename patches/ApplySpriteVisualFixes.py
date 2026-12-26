#!/usr/bin/env python3
"""Correções finais de renderização de sprites e limpeza do canvas."""
from pathlib import Path
import re

def one(name, parent=None):
    found = [p for p in Path("source").rglob(name) if parent is None or p.parent.name == parent]
    if len(found) != 1:
        raise SystemExit(f"Esperava exatamente um {name}; encontrei {len(found)}")
    return found[0]

workspace = one("EditorWorkspace.cs", "Editor")
drawable = one("PixelCanvasDrawable.cs", "Editor")
renderer = one("SpriteProjectRenderer.cs")

# Desativa etiquetas de objetos que encobrem a arte.
s = workspace.read_text(encoding="utf-8")
old = "public int ObjectLabelMode { get; private set; } = 1; // 0=off, 1=name, 2=hex ID"
new = "public int ObjectLabelMode { get; private set; } = 0; // 0=off, 1=name, 2=hex ID"
if new not in s:
    if s.count(old) != 1:
        raise SystemExit("ObjectLabelMode default não encontrado unicamente")
    workspace.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("Canvas sem etiquetas sobrepostas por padrão.")
else:
    print("Etiquetas do canvas já desativadas por padrão.")

# Corrige escala das sprites, tolerando diferenças de expressão no código-base.
s = drawable.read_text(encoding="utf-8")
for dimension in ("Width", "Height"):
    target = f"float sprite{dimension} = Math.Clamp((float)sprite.{dimension} * DrawScale, 5f, 512f);"
    if target in s:
        continue
    # Earlier workflow patches may already have changed the expression shape.
    # Match the entire declaration regardless of scale expression or clamp.
    pattern = re.compile(rf"float sprite{dimension}\\s*=\\s*[^;]+;")
    matches = list(pattern.finditer(s))
    if len(matches) != 1:
        raise SystemExit(f"Expressão sprite{dimension} não encontrada unicamente; matches={len(matches)}")
    s = s[:matches[0].start()] + target + s[matches[0].end():]
drawable.write_text(s, encoding="utf-8")
print("Dimensões dos sprites ajustadas e verificadas.")

# Preserva o Mapping frame escolhido; não troca por outro quadro da animação.
s = renderer.read_text(encoding="utf-8")
start = s.find("                if (!bitmap.Pixels.Any(pixel => pixel != 0) && frames.Count > 1)")
if start >= 0:
    end = s.find("                sprites.Add(new(objectId", start)
    if end < 0:
        raise SystemExit("Final do fallback de frame não encontrado")
    s = s[:start] + s[end:]
renderer.write_text(s, encoding="utf-8")
print("Frame de Mapping selecionado preservado.")

# Checks finais do patch.
assert "ObjectLabelMode { get; private set; } = 0;" in workspace.read_text(encoding="utf-8")
d = drawable.read_text(encoding="utf-8")
assert "sprite.Width * DrawScale, 5f, 512f" in d
assert "sprite.Height * DrawScale, 5f, 512f" in d
assert "if (!bitmap.Pixels.Any(pixel => pixel != 0) && frames.Count > 1)" not in renderer.read_text(encoding="utf-8")
print("Sanity checks finais passaram.")
