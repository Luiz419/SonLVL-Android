#!/usr/bin/env python3
# Corrige as flags do Enigma (cores do Sonic 1) e desenha os anéis de S2/S3K.
from pathlib import Path
root = next(Path('source').rglob('SonLVL.Mobile.csproj')).parent.parent

def edit(rel, old, new):
    p = root / rel
    s = p.read_text(encoding='utf-8-sig')
    if s.count(old) != 1:
        raise SystemExit(f'{rel}: trecho nao encontrado: {old}')
    p.write_text(s.replace(old, new), encoding='utf-8')

# Enigma: 5 flags, nos bits 15..11 da palavra
p = root / 'SonLVL.Core/Formats/EnigmaDecoder.cs'
s = p.read_text(encoding='utf-8-sig')
a = s.index('            int bit = 15;')
b = s.index('            return flags;', a)
p.write_text(s[:a] + '''            for (int i = 4; i >= 0; i--)
                if ((flagMask & (1 << i)) != 0)
                    flags |= (ushort)(PopBit() << (11 + i));
''' + s[b:], encoding='utf-8')

(root / 'SonLVL.Mobile/Editor/RingArt.cs').write_text('''using SonLVL.Core.Formats;
namespace SonLVL.Mobile.Editor;

// Lê o quadro frontal do anel (4 primeiros tiles de Ring.nem) do projeto aberto.
internal static class RingArt
{
    public static byte[,]? Pixels { get; private set; }

    public static void Load(string configPath)
    {
        Pixels = null;
        try
        {
            string root = Directory.GetParent(Path.GetDirectoryName(configPath)!)!.FullName;
            string? file = Directory.EnumerateFiles(root, "Ring.nem", SearchOption.AllDirectories).FirstOrDefault();
            if (file is null) return;
            byte[] art = NemesisDecoder.Decompress(File.ReadAllBytes(file));
            if (art.Length < 128) return;
            var pixels = new byte[16, 16];
            for (int tile = 0; tile < 4; tile++)
                for (int y = 0; y < 8; y++)
                    for (int x = 0; x < 8; x++)
                    {
                        int b = art[tile * 32 + y * 4 + x / 2];
                        int c = x % 2 == 0 ? b >> 4 : b & 15;
                        // tiles em ordem de coluna; anel usa a linha de paleta 1
                        pixels[tile / 2 * 8 + x, tile % 2 * 8 + y] = (byte)(c == 0 ? 0 : 16 + c);
                    }
            Pixels = pixels;
        }
        catch (Exception ex) when (ex is IOException or InvalidDataException or UnauthorizedAccessException) { }
    }
}
''', encoding='utf-8')

edit('SonLVL.Mobile/MainPage.cs', '_workspace.SetMarkers(ringMarkers, startMarkers);',
     'RingArt.Load(project.ConfigPath);\n        _workspace.SetMarkers(ringMarkers, startMarkers);')
edit('SonLVL.Mobile/Editor/PixelCanvasDrawable.cs', 'var sprite = workspace.GetObjectSprite(ringId);',
     '''var sprite = RingArt.Pixels is null ? workspace.GetObjectSprite(ringId)
            : _bitmaps.GetImage(RingArt.Pixels, workspace.ArtPalette, true);''')
print('ok')
