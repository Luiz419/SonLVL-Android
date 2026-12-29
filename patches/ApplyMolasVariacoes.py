#!/usr/bin/env python3
"""Molas S3K: vermelha/amarela, vertical/horizontal. Rodar depois de ApplyMonitorEspinhoPonte.py."""
from pathlib import Path

root = next(Path("source").rglob("SonLVL.Mobile.csproj")).parent.parent
main = root / "SonLVL.Mobile" / "MainPage.cs"
renderer = root / "SonLVL.Core" / "Sprites" / "SpriteProjectRenderer.cs"

def sub(path, old, new):
    text = path.read_text(encoding="utf-8-sig")
    if text.count(old) != 1:
        raise SystemExit(f"{path.name}: esperava 1 trecho, achei {text.count(old)}: {old[:70]}")
    path.write_text(text.replace(old, new), encoding="utf-8")

# Spring.cs: índices 0/1 = vertical vermelha/amarela, 2/3 = horizontal vermelha/amarela.
# A arte já chega sem os 512 bytes dos espinhos; a horizontal pula mais 512.
# A decisão vem antes do primeiro desenho: nas fases com mola diagonal (ICZ, MGZ, MHZ)
# a arte lida do .cs é a diagonal, então a base é recarregada dos arquivos certos.
sub(renderer, "int shown = selectedMappingFrame;",
    '''int shown = selectedMappingFrame;
                bool s3kSpring = project.GameVersion.Equals("S3K", StringComparison.OrdinalIgnoreCase)
                    && objectId == 0x07 && definition.ImageId == "cs" && frames.Count > 3
                    && mapping.Path.EndsWith("Map - Spring.asm", StringComparison.OrdinalIgnoreCase);
                byte[] diagonalArt = Array.Empty<byte>();
                if (s3kSpring)
                {
                    string folder = Path.GetDirectoryName(mapping.Path)!;
                    byte[] sheet = LevelGraphicsLoader.DecodeResource(await File.ReadAllBytesAsync(Path.Combine(folder, "SpikesSprings.nem"), cancellationToken),
                        "Nemesis", project.GameVersion, "SpikesSprings.nem");
                    art = sheet.Skip(512).ToArray();
                    string diagonalPath = Path.Combine(folder, "Diagonal Spring.nem");
                    if (File.Exists(diagonalPath))
                        diagonalArt = LevelGraphicsLoader.DecodeResource(await File.ReadAllBytesAsync(diagonalPath, cancellationToken),
                            "Nemesis", project.GameVersion, "Diagonal Spring.nem");
                }''')

sub(renderer, 'if (definition.ImageId == "cs" && frames.Count > 1 && string.IsNullOrWhiteSpace(mapping.DplcPath))',
    '''if (s3kSpring)
                {
                    // Amarela: primeira peça 4 tiles adiante, na linha de paleta seguinte.
                    byte[] yellow = (byte[])mappingBytes.Clone();
                    foreach (int frame in new[] { 0, 3 })
                    {
                        int piece = (yellow[frame * 2] << 8 | yellow[frame * 2 + 1]) + 2;
                        int pattern = (yellow[piece + 2] << 8 | yellow[piece + 3]) + 0x2004;
                        yellow[piece + 2] = (byte)(pattern >> 8);
                        yellow[piece + 3] = (byte)pattern;
                    }
                    var yellowFrames = SpriteFrameDecoder.DecodeMappings(yellow, format);
                    var horizontalArt = art.Skip(512).ToArray();
                    var variants = new List<SpriteBitmap>
                    {
                        SpriteFrameRenderer.Render(frames[0], art, palette, DplcFor(0), mapping.StartPalette),
                        SpriteFrameRenderer.Render(yellowFrames[0], art, palette, DplcFor(0), mapping.StartPalette),
                        SpriteFrameRenderer.Render(frames[3], horizontalArt, palette, DplcFor(3), mapping.StartPalette),
                        SpriteFrameRenderer.Render(yellowFrames[3], horizontalArt, palette, DplcFor(3), mapping.StartPalette)
                    };
                    if (diagonalArt.Length > 0)
                    {
                        // Frames 6 a 9 ficam fora da primeira tabela; são montados pelo rótulo.
                        var converted = SpriteAsmConverter.Convert(await File.ReadAllTextAsync(mapping.Path, cancellationToken), format);
                        foreach (string label in new[] { "word_23834", "word_2389C", "word_23882", "word_238EA" })
                        {
                            var single = new byte[] { 0, 2 }.Concat(converted.Data.Skip(converted.Labels[label])).ToArray();
                            variants.Add(SpriteFrameRenderer.Render(SpriteFrameDecoder.DecodeMappings(single, format)[0],
                                diagonalArt, palette, null, mapping.StartPalette));
                        }
                        // Índices 4 e 5 (para baixo) repetem 0 e 1; as diagonais começam em 6.
                    }
                    for (int v = 0; v < variants.Count; v++)
                        sprites.Add(new(objectId, definition.ObjectName, (v < 4 ? v : v + 2).ToString(System.Globalization.CultureInfo.InvariantCulture), Centered(variants[v])));
                }
                if (!s3kSpring && definition.ImageId == "cs" && frames.Count > 1 && string.IsNullOrWhiteSpace(mapping.DplcPath))''')

sub(main, "                    if (byNumber.Count > 0) subtypeFrames[pair.Key] = byNumber;",
    """                    // Molas: bit 1 = amarela; bits 4-6 = direção (6 a 9 = diagonais).
                    if (project.GameVersion.Equals("S3K", StringComparison.OrdinalIgnoreCase)
                        && pair.Key == 0x07 && byNumber.Count > 0)
                    {
                        var springs = new Dictionary<byte, int>();
                        for (int value = 0; value < 256; value++)
                        {
                            byte kind = (byte)(((value & 0x02) >> 1) | ((value & 0x70) >> 3));
                            if (kind is 4 or 5) kind -= 4; // para baixo: o mapa já espelha
                            if (byNumber.TryGetValue(kind, out int picture)) springs[(byte)value] = picture;
                        }
                        byNumber = springs;
                    }
                    if (byNumber.Count > 0) subtypeFrames[pair.Key] = byNumber;""")
print("Variações das molas aplicadas.")
