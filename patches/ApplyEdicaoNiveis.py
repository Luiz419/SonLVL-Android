#!/usr/bin/env python3
# Salvar layouts S1/S2/S3K e chunks, inclusive comprimidos em Kosinski.
from pathlib import Path
root = next(Path('source').rglob('SonLVL.Mobile.csproj')).parent.parent
main = root / 'SonLVL.Mobile/MainPage.cs'
s = main.read_text(encoding='utf-8-sig')

def rep(old, new):
    global s
    if s.count(old) != 1:
        raise SystemExit('trecho nao encontrado: ' + old)
    s = s.replace(old, new)

(root / 'SonLVL.Core/Formats/KosinskiCompressor.cs').write_text('''namespace SonLVL.Core.Formats;
using System.Collections.Generic;
public static class KosinskiCompressor
{
    public static byte[] Compress(byte[] d)
    {
        var o = new List<byte> { 0, 0 };
        int slot = 0, desc = 0, n = 0, i = 0;
        void Bit(int b)
        {
            desc |= b << n;
            if (++n < 16) return;
            o[slot] = (byte)desc; o[slot + 1] = (byte)(desc >> 8);
            slot = o.Count; o.Add(0); o.Add(0); desc = 0; n = 0;
        }
        while (i < d.Length)
        {
            int best = 0, dist = 0;
            for (int k = 1; k <= System.Math.Min(i, 8192) && best < 256; k++)
            {
                int len = 0;
                while (len < 256 && i + len < d.Length && d[i + len - k] == d[i + len]) len++;
                if (len > best) { best = len; dist = k; }
            }
            if (best >= 2 && best <= 5 && dist <= 256)
            {
                Bit(0); Bit(0); Bit((best - 2) >> 1); Bit((best - 2) & 1);
                o.Add((byte)(256 - dist));
            }
            else if (best >= 3)
            {
                int v = 8192 - dist;
                Bit(0); Bit(1);
                o.Add((byte)v);
                o.Add((byte)(((v >> 5) & 0xF8) | (best <= 9 ? best - 2 : 0)));
                if (best > 9) o.Add((byte)(best - 1));
            }
            else { Bit(1); o.Add(d[i]); best = 1; }
            i += best;
        }
        Bit(0); Bit(1); o.Add(0); o.Add(0xF0); o.Add(0);
        o[slot] = (byte)desc; o[slot + 1] = (byte)(desc >> 8);
        return o.ToArray();
    }
}
''', encoding='utf-8')

# Carregamento S1: registrar os dois arquivos de layout
rep('_workspace.SetLayout(layout, LayoutGameFormat.Sonic1Separate);\n                status.Add',
    '''_workspace.SetLayout(layout, LayoutGameFormat.Sonic1Separate);
                _workspace.SetLayoutSaveTarget(foregroundAsset.Path, byteOrder, fc);
                _s1BackgroundPath = bg.Path;
                status.Add''')

# Liberar Kosinski no salvamento (as travas antigas exigiam sem compressao)
a = s.index('    private async Task SaveProjectChanges()')
b = s.index('bool confirm = await DisplayAlert', a)
body = s[a:b]
for name in ('LayoutCompression', 'BlocksCompression', 'ChunksCompression'):
    body = body.replace(f'LevelGraphicsLoader.ParseCompression(_workspace.{name}) != GenesisCompression.Uncompressed', 'false')
s = s[:a] + body + s[b:]

rep('await WriteWithBackup(_workspace.LayoutSavePath!, encoded.Foreground);',
    '''await WriteWithBackup(_workspace.LayoutSavePath!, Pack(_workspace.LayoutSavePath!, _workspace.LayoutCompression, encoded.Foreground));
                if (_workspace.LayoutFormat == LayoutGameFormat.Sonic1Separate && _s1BackgroundPath is not null && encoded.Background is not null)
                    await WriteWithBackup(_s1BackgroundPath, Pack(_s1BackgroundPath, _workspace.LayoutCompression, encoded.Background));''')
rep('await WriteWithBackup(_workspace.BlocksSavePath!, ChunkBlockCodec.WriteBlocks(_workspace.Blocks, ByteOrder.BigEndian));',
    'await WriteWithBackup(_workspace.BlocksSavePath!, Pack(_workspace.BlocksSavePath!, _workspace.BlocksCompression, ChunkBlockCodec.WriteBlocks(_workspace.Blocks, ByteOrder.BigEndian)));')
rep('await WriteWithBackup(_workspace.ChunksSavePath!, ChunkBlockCodec.WriteChunks(_workspace.Chunks, ByteOrder.BigEndian));',
    'await WriteWithBackup(_workspace.ChunksSavePath!, Pack(_workspace.ChunksSavePath!, _workspace.ChunksCompression, ChunkBytes()));')

rep('    private async Task SaveProjectChanges()', '''    private string? _s1BackgroundPath;

    // Mantem o arquivo se nada mudou; recomprime so o que sabemos gravar.
    private static byte[] Pack(string path, string compression, byte[] raw)
    {
        byte[] original = File.ReadAllBytes(path);
        byte[] old;
        try { old = LevelGraphicsLoader.DecodeResource(original, compression, "S3K", path); }
        catch (InvalidDataException) { old = original; }
        if (old.SequenceEqual(raw)) return original;
        string ext = Path.GetExtension(path).ToLowerInvariant();
        if (ext is ".eni" or ".nem")
            throw new NotSupportedException("Ainda não há compressor para " + Path.GetFileName(path));
        if (ext == ".unc" || old.SequenceEqual(original)) return raw;
        if (LevelGraphicsLoader.ParseCompression(compression) != GenesisCompression.Kosinski)
            throw new NotSupportedException("Compressão não suportada: " + compression);
        return KosinskiCompressor.Compress(raw);
    }

    private byte[] ChunkBytes()
    {
        if (_workspace.Chunks[0].Length != 256)
            return ChunkBlockCodec.WriteChunks(_workspace.Chunks, ByteOrder.BigEndian);
        var data = new List<byte>();
        foreach (var chunk in _workspace.Chunks)
            foreach (var e in chunk)
            {
                int v = (e.Block & 0x3FF) | (e.XFlip ? 0x400 : 0) | (e.YFlip ? 0x800 : 0) | ((e.Solidity1 & 3) << 12) | ((e.Solidity2 & 3) << 14);
                data.Add((byte)(v >> 8)); data.Add((byte)v);
            }
        return data.ToArray();
    }

    private async Task SaveProjectChanges()''')
main.write_text(s, encoding='utf-8')
print('ok')
