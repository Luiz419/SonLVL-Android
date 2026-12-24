#!/usr/bin/env python3
# Rodar DEPOIS dos outros patches. S1: chunk do mapa; anéis; desselecionar.
from pathlib import Path
root = next(Path('source').rglob('SonLVL.Mobile.csproj')).parent.parent

def edit(rel, old, new):
    p = root / rel
    s = p.read_text(encoding='utf-8-sig')
    if s.count(old) != 1:
        raise SystemExit(f'{rel}: trecho nao encontrado: {old}')
    p.write_text(s.replace(old, new), encoding='utf-8')

# Sonic 1: no layout, 0 = vazio e N = chunk N-1
edit('SonLVL.Core/Formats/LevelSceneRegionCache.cs', 'this.chunks=chunks;',
 'this.chunks=chunks.Count>0&&chunks[0].Length==256 ? System.Linq.Enumerable.ToArray(System.Linq.Enumerable.Prepend(chunks, System.Linq.Enumerable.ToArray(System.Linq.Enumerable.Select(System.Linq.Enumerable.Range(0,256), _ => new ChunkBlockEntry(ushort.MaxValue,false,false,0,0))))) : chunks;')

d = 'SonLVL.Mobile/Editor/PixelCanvasDrawable.cs'
# Anéis: usa o sprite do projeto; sem sprite, desenha um anel vazado
s = (root / d).read_text(encoding='utf-8-sig')
a = s.index('    private void DrawRings(')
start = s.index('        foreach (LevelMarker marker in workspace.Rings)', a)
tail = s.index('canvas.FillEllipse(x - inner / 2f, y - inner / 2f, inner, inner);', start)
end = s.index('\n        }', tail) + len('\n        }')
loop = '''        // ID do anel: 00 no S3K (256 px/128 px usam 25 no S1/S2)
        byte ringId = workspace.ObjectLayoutFormat == "S1" || workspace.ObjectLayoutFormat == "S2" ? (byte)0x25 : (byte)0x00;
        var sprite = workspace.GetObjectSprite(ringId);
        foreach (LevelMarker marker in workspace.Rings)
        {
            float x = marker.X * scale;
            float y = marker.Y * scale;
            if (x < left - size || x > right + size || y < top - size || y > bottom + size) continue;
            if (sprite is not null)
            {
                float w = sprite.Width * scale, h = sprite.Height * scale;
                canvas.DrawImage(sprite, x - w / 2f, y - h / 2f, w, h);
                continue;
            }
            canvas.StrokeColor = Color.FromArgb("#F6C945");
            canvas.StrokeSize = size * 0.22f;
            canvas.DrawEllipse(x - size * 0.39f, y - size * 0.39f, size * 0.78f, size * 0.78f);
        }'''
(root / d).write_text(s[:start] + loop + s[end:], encoding='utf-8')

# Tocar de novo no objeto, ou no vazio, desseleciona
edit('SonLVL.Mobile/MainPage.cs',
 '_workspace.ToggleObjectSelectionAt(worldX, worldY, 1d / WorldPixelFactor, 40);',
 '''int before = _workspace.SelectedObjectIndex;
            bool hit = _workspace.ToggleObjectSelectionAt(worldX, worldY, 1d / WorldPixelFactor, 16);
            if (!_workspace.MultiSelectEnabled && (!hit || _workspace.SelectedObjectIndex == before))
                _workspace.ClearObjectSelection();''')
print('ok')
