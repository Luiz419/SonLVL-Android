#!/usr/bin/env python3
"""Correções finais de renderização de sprites e limpeza do canvas."""
from pathlib import Path

def one(name, parent=None):
    found = [p for p in Path("source").rglob(name) if parent is None or p.parent.name == parent]
    if len(found) != 1:
        raise SystemExit(f"Esperava exatamente um {name}; encontrei {len(found)}")
    return found[0]

workspace = one("EditorWorkspace.cs", "Editor")
drawable = one("PixelCanvasDrawable.cs", "Editor")
renderer = one("SpriteProjectRenderer.cs")

# 1) Evita texto dos IDs/nomes cobrindo a arte como se fosse HUD.
s = workspace.read_text(encoding="utf-8")
old = "public int ObjectLabelMode { get; private set; } = 1; // 0=off, 1=name, 2=hex ID"
new = "public int ObjectLabelMode { get; private set; } = 0; // 0=off, 1=name, 2=hex ID"
if new not in s:
    if s.count(old) != 1: raise SystemExit("ObjectLabelMode default não encontrado unicamente")
    workspace.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("Canvas sem etiquetas sobrepostas por padrão.")
else: print("Etiquetas do canvas já desativadas por padrão.")

# 2) Mantém dimensões integrais dos sprites compostos; limite somente de segurança.
s = drawable.read_text(encoding="utf-8")
oldw = "float spriteWidth = Math.Clamp((float)sprite.Width * ObjectScale, 5f, 96f);"
neww = "float spriteWidth = Math.Clamp((float)sprite.Width * DrawScale, 5f, 512f);"
oldh = "float spriteHeight = Math.Clamp((float)sprite.Height * ObjectScale, 5f, 96f);"
newh = "float spriteHeight = Math.Clamp((float)sprite.Height * DrawScale, 5f, 512f);"
for old, new in ((oldw,neww),(oldh,newh)):
    if new not in s:
        if s.count(old) != 1: raise SystemExit(f"Dimensão de sprite não encontrada: {old}")
        s = s.replace(old,new,1)
drawable.write_text(s,encoding="utf-8")
print("Dimensões de sprites escaladas pelo formato do layout sem limite apertado.")

# 3) Não troca silenciosamente o frame pedido por outro frame de animação.
# Esse fallback fazia monitores/objetos mostrar o item de uma animação diferente.
s = renderer.read_text(encoding="utf-8")
start = s.find("                if (!bitmap.Pixels.Any(pixel => pixel != 0) && frames.Count > 1)")
if start >= 0:
    end = s.find("                sprites.Add(new(objectId", start)
    if end < 0: raise SystemExit("Final do fallback de frame não encontrado")
    s = s[:start] + s[end:]
elif "if (!bitmap.Pixels.Any(pixel => pixel != 0) && frames.Count > 1)" not in s:
    print("Fallback de frame alternativo já removido.")
renderer.write_text(s,encoding="utf-8")
print("Frame do Mapping selecionado preservado para monitores e objetos.")

# 4) Sanity check das mudanças antes do build.
assert "ObjectLabelMode { get; private set; } = 0;" in workspace.read_text(encoding="utf-8")
d = drawable.read_text(encoding="utf-8")
assert "sprite.Width * DrawScale, 5f, 512f" in d
assert "sprite.Height * DrawScale, 5f, 512f" in d
assert "if (!bitmap.Pixels.Any(pixel => pixel != 0) && frames.Count > 1)" not in renderer.read_text(encoding="utf-8")
print("Sanity checks finais passaram.")
