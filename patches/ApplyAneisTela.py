#!/usr/bin/env python3
# Grupos de anéis do S1, arte certa do anel no S3K e faixa lateral. Rodar por último.
from pathlib import Path
root = next(Path('source').rglob('SonLVL.Mobile.csproj')).parent

def edit(rel, old, new):
    p = root / rel
    s = p.read_text(encoding='utf-8-sig')
    if s.count(old) != 1:
        raise SystemExit(f'{rel}: trecho nao encontrado: {old}')
    p.write_text(s.replace(old, new), encoding='utf-8')

d = 'Editor/PixelCanvasDrawable.cs'
# S1: um objeto 25 vale de 1 a 7 anéis (tabela Ring_PosData)
edit(d, 'canvas.DrawImage(sprite, -spriteWidth / 2f, -spriteHeight / 2f, spriteWidth, spriteHeight);\n                canvas.RestoreState();',
 '''canvas.DrawImage(sprite, -spriteWidth / 2f, -spriteHeight / 2f, spriteWidth, spriteHeight);
                canvas.RestoreState();
                if (item.Id == 0x25 && workspace.ObjectLayoutFormat == "S1")
                {
                    int[] dx = { 16, 24, 32, 0, 0, 0, 16, 24, 32, -16, -24, -32, 16, 24, -16, -24 };
                    int[] dy = { 0, 0, 0, 16, 24, 32, 16, 24, 32, 16, 24, 32, 8, 16, 8, 16 };
                    int extra = Math.Min(item.SubType & 7, 6), kind = item.SubType >> 4;
                    for (int n = 1; n <= extra; n++)
                        canvas.DrawImage(sprite, x + dx[kind] * n * ObjectScale - spriteWidth / 2f,
                            y + dy[kind] * n * ObjectScale - spriteHeight / 2f, spriteWidth, spriteHeight);
                }''')

# há dois Ring.nem no S3K: não usar o da fase especial
edit('Editor/RingArt.cs', 'SearchOption.AllDirectories).FirstOrDefault();',
     'SearchOption.AllDirectories)\n                .OrderBy(f => f.Contains("Special", StringComparison.OrdinalIgnoreCase)).ThenBy(f => f.Length).FirstOrDefault();')

# a grade raiz ainda reservava a margem da câmera
edit('MainPage.cs', '        Content = edRoot;', '        edRoot.SafeAreaEdges = SafeAreaEdges.None;\n        Content = edRoot;')
print('ok')
