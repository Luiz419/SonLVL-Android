#!/usr/bin/env python3
"""Monitores e espinhos do S3K e comprimento das pontes do S1/S2.
Rodar depois de ApplyAneisMolasNomes.py."""
from pathlib import Path

root = next(Path("source").rglob("SonLVL.Mobile.csproj")).parent.parent
main = root / "SonLVL.Mobile" / "MainPage.cs"
canvas = root / "SonLVL.Mobile" / "Editor" / "PixelCanvasDrawable.cs"
renderer = root / "SonLVL.Core" / "Sprites" / "SpriteProjectRenderer.cs"

def sub(path, old, new):
    text = path.read_text(encoding="utf-8-sig")
    if text.count(old) != 1:
        raise SystemExit(f"{path.name}: esperava 1 trecho, achei {text.count(old)}: {old[:70]}")
    path.write_text(text.replace(old, new), encoding="utf-8")

# 1. Ani_Monitor: o subtipo N (1 a 9) mostra o frame N+1.
sub(main, """&& pair.Key == 0x01 && byNumber.TryGetValue(2, out int oneUp))
                        byNumber[1] = oneUp;""",
    """&& pair.Key == 0x01)
                        for (byte monitor = 1; monitor <= 9; monitor++)
                            if (byNumber.TryGetValue((byte)(monitor + 1), out int icon))
                                byNumber[monitor] = icon;
                    // Espinhos: o nibble alto escolhe tamanho e direção.
                    if (project.GameVersion.Equals("S3K", StringComparison.OrdinalIgnoreCase)
                        && pair.Key == 0x08 && byNumber.Count > 0)
                    {
                        var spikes = new Dictionary<byte, int>();
                        for (int value = 0; value < 256; value++)
                        {
                            int index = value >> 4;
                            byte shape = (byte)((index < 4 ? 0 : 4) + (index & 3));
                            if (byNumber.TryGetValue(shape, out int picture)) spikes[(byte)value] = picture;
                        }
                        byNumber = spikes;
                    }""")

# 2. Spikes.cs: os espinhos verticais (frames 0-3) pulam 256 bytes da arte.
sub(renderer, "int shown = selectedMappingFrame;",
    """int shown = selectedMappingFrame;
                bool s3kSpikes = project.GameVersion.Equals("S3K", StringComparison.OrdinalIgnoreCase)
                    && objectId == 0x08 && definition.ImageId == "cs" && art.Length > 256;
                var verticalArt = s3kSpikes ? art.Skip(256).ToArray() : art;""")
sub(renderer, "SpriteFrameRenderer.Render(frames[shown], art, palette,",
    "SpriteFrameRenderer.Render(frames[shown], verticalArt, palette,")
sub(renderer, "SpriteFrameRenderer.Render(frames[extra], art, palette,",
    "SpriteFrameRenderer.Render(frames[extra], extra < 4 ? verticalArt : art, palette,")

# 3. Ponte (ID 11): o subtipo é o número de troncos, um a cada 16 px.
sub(canvas, "                drewSprite = true;\n",
    """                if (item.Id == 0x11 && workspace.ObjectLayoutFormat is "S1" or "S2")
                {
                    int logs = item.SubType & 0x1F;
                    for (int n = 0; n < logs; n++)
                    {
                        int offset = (n - logs / 2) * 16;
                        if (offset != 0)
                            canvas.DrawImage(sprite, x + offset * ObjectScale - spriteWidth / 2f,
                                y - spriteHeight / 2f, spriteWidth, spriteHeight);
                    }
                }
                drewSprite = true;
""")
print("Monitores, espinhos e pontes aplicados.")
