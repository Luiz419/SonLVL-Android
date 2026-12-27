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

# Corrige escala somente no método DrawObjects, evitando declarações homônimas
# em outras rotinas de desenho do canvas.
s = drawable.read_text(encoding="utf-8")
method_start = s.find("private void DrawObjects(")
method_end = s.find("private void DrawLayout(", method_start)
if method_start < 0 or method_end < 0:
    raise SystemExit("Método DrawObjects/DrawLayout não encontrado")
segment = s[method_start:method_end]
# Sonic 1: dimensiona o sprite inteiro por um fator uniforme. O limite anterior
# aplicava Clamp separado a largura e altura, deformando sprites e não resolvendo
# frames cujo bounding box era muito maior. Ajusta proporcionalmente para caber
# em 32 unidades de tela, preservando a razão de aspecto.
s1_scale = 'float s1SpriteScale = Math.Min(1f, 32f / Math.Max(1f, Math.Max((float)sprite.Width * DrawScale, (float)sprite.Height * DrawScale)));'
if s1_scale not in segment:
    segment = segment.replace("private void DrawObjects(", "private void DrawObjects(") # method signature remains untouched
    first = segment.find("{")
    if first < 0: raise SystemExit("Corpo DrawObjects não encontrado")
    segment = segment[:first + 1] + "\n        " + s1_scale + segment[first + 1:]
for dimension in ("Width", "Height"):
    target = f'float sprite{dimension} = workspace.ObjectLayoutFormat == "S1" ? Math.Max(1f, (float)sprite.{dimension} * DrawScale * s1SpriteScale) : Math.Max(1f, (float)sprite.{dimension} * ObjectScale);'
    if target in segment:
        continue
    pattern = re.compile(rf"float sprite{dimension}\s*=\s*[^;]+;")
    matches = list(pattern.finditer(segment))
    if len(matches) != 1:
        raise SystemExit(f"Expressão sprite{dimension} no DrawObjects não encontrada unicamente; matches={len(matches)}")
    segment = segment[:matches[0].start()] + target + segment[matches[0].end():]
s = s[:method_start] + segment + s[method_end:]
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
assert 'workspace.ObjectLayoutFormat == "S1" ? Math.Max(1f, (float)sprite.Width * DrawScale * s1SpriteScale)' in d
assert 'workspace.ObjectLayoutFormat == "S1" ? Math.Max(1f, (float)sprite.Height * DrawScale * s1SpriteScale)' in d
assert 'float s1SpriteScale = Math.Min(1f, 32f / Math.Max(1f, Math.Max((float)sprite.Width * DrawScale, (float)sprite.Height * DrawScale)))' in d
assert "if (!bitmap.Pixels.Any(pixel => pixel != 0) && frames.Count > 1)" not in renderer.read_text(encoding="utf-8")
print("Sanity checks finais passaram.")
