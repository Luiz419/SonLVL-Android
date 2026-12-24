from pathlib import Path
root = Path("source")
mains = list(root.rglob("MainPage.cs"))
if len(mains) != 1: raise SystemExit(f"MainPage.cs: {len(mains)}")
main = mains[0]; project = main.parent.parent
codec = project / "SonLVL.Core/Formats/ChunkBlockCodec.cs"
composer = project / "SonLVL.Core/Formats/LevelSceneComposer.cs"
drawable = main.parent / "Editor/PixelCanvasDrawable.cs"

s = main.read_text(encoding="utf-8")
old = '''        bool s3kLayout = layoutFormatName.Equals("S3K", StringComparison.OrdinalIgnoreCase)
            || layoutFormatName.Equals("SKC", StringComparison.OrdinalIgnoreCase);
        ProjectAssetReference? layoutAsset = level.Assets.FirstOrDefault(a =>
            a.Key.Equals("layout", StringComparison.OrdinalIgnoreCase));
        if (layoutAsset is { Exists: true } && s3kLayout)
        {
            try
            {
                string layoutCompression = level.Settings.GetValueOrDefault("layoutcmp")
                    ?? project.Settings.GetValueOrDefault("layoutcmp") ?? "Uncompressed";
                byte[] layoutSource = await File.ReadAllBytesAsync(layoutAsset.Path);
                byte[] layoutBytes = await Task.Run(() => LevelGraphicsLoader.DecodeResource(
                    layoutSource, layoutCompression, project.GameVersion, layoutAsset.Path));
                LayoutDocument layout = await Task.Run(() =>
                    LayoutCodec.Read(layoutBytes, LayoutGameFormat.Sonic3KCombined, byteOrder: byteOrder));
                _workspace.SetLayout(layout, LayoutGameFormat.Sonic3KCombined);
                _workspace.SetLayoutSaveTarget(layoutAsset.Path, byteOrder, layoutCompression);
                status.Add($"Layout S3K carregado: {layout.Foreground.GetLength(0)}×{layout.Foreground.GetLength(1)} frente, {layout.Background.GetLength(0)}×{layout.Background.GetLength(1)} fundo.");
            }
            catch (Exception ex) { status.Add("Falha no layout: " + ex.Message); }
        }
        else if (layoutAsset is { Exists: false })
            status.Add("Layout não encontrado: " + layoutAsset.Path);
        else if (layoutAsset is not null)
            status.Add($"Formato de layout '{layoutFormatName}' ainda não é carregado automaticamente.");'''
new = '''        string layoutFormatName = level.Settings.GetValueOrDefault("layoutfmt")
            ?? project.Settings.GetValueOrDefault("layoutfmt")
            ?? project.GameVersion;
        bool s1Layout = layoutFormatName.Equals("S1", StringComparison.OrdinalIgnoreCase)
            || layoutFormatName.Equals("SCD", StringComparison.OrdinalIgnoreCase);
        bool s2Layout = layoutFormatName.Equals("S2", StringComparison.OrdinalIgnoreCase)
            || layoutFormatName.Equals("S2NA", StringComparison.OrdinalIgnoreCase);
        bool s3kLayout = layoutFormatName.Equals("S3K", StringComparison.OrdinalIgnoreCase)
            || layoutFormatName.Equals("SKC", StringComparison.OrdinalIgnoreCase);
        ProjectAssetReference? layoutAsset = level.Assets.FirstOrDefault(a => a.Key.Equals("layout", StringComparison.OrdinalIgnoreCase));
        if (s1Layout)
        {
            var fg = level.Assets.FirstOrDefault(a => a.Key.Equals("fglayout", StringComparison.OrdinalIgnoreCase));
            var bg = level.Assets.FirstOrDefault(a => a.Key.Equals("bglayout", StringComparison.OrdinalIgnoreCase));
            try
            {
                // Alguns INIs Sonic 1 usam "layout" como arquivo de frente e "bglayout" separado.
                // Use fglayout quando existir; caso contrário, recupere a frente pelo asset "layout".
                ProjectAssetReference? foregroundAsset = fg is { Exists: true } ? fg : layoutAsset;
                if (foregroundAsset is null || !foregroundAsset.Exists || bg is null || !bg.Exists)
                    throw new FileNotFoundException("Layout Sonic 1 exige um arquivo de frente (fglayout ou layout) e bglayout.");
                string fc = level.Settings.GetValueOrDefault("fglayoutcmp") ?? project.Settings.GetValueOrDefault("fglayoutcmp") ?? level.Settings.GetValueOrDefault("layoutcmp") ?? project.Settings.GetValueOrDefault("layoutcmp") ?? "Uncompressed";
                string bc = level.Settings.GetValueOrDefault("bglayoutcmp") ?? project.Settings.GetValueOrDefault("bglayoutcmp") ?? level.Settings.GetValueOrDefault("layoutcmp") ?? project.Settings.GetValueOrDefault("layoutcmp") ?? "Uncompressed";
                byte[] fb = await File.ReadAllBytesAsync(foregroundAsset.Path), bb = await File.ReadAllBytesAsync(bg.Path);
                fb = await Task.Run(() => LevelGraphicsLoader.DecodeResource(fb, fc, project.GameVersion, foregroundAsset.Path));
                bb = await Task.Run(() => LevelGraphicsLoader.DecodeResource(bb, bc, project.GameVersion, bg.Path));
                LayoutDocument layout = await Task.Run(() => LayoutCodec.Read(fb, LayoutGameFormat.Sonic1Separate, bb));
                _workspace.SetLayout(layout, LayoutGameFormat.Sonic1Separate);
                status.Add($"Layout Sonic 1: frente {layout.Foreground.GetLength(0)}×{layout.Foreground.GetLength(1)}, fundo {layout.Background.GetLength(0)}×{layout.Background.GetLength(1)}.");
            }
            catch (Exception ex) { status.Add("Falha no layout Sonic 1: " + ex.Message); }
        }
        else if (layoutAsset is { Exists: true } && (s2Layout || s3kLayout))
        {
            try
            {
                string cmp = level.Settings.GetValueOrDefault("layoutcmp") ?? project.Settings.GetValueOrDefault("layoutcmp") ?? (s2Layout ? "Kosinski" : "Uncompressed");
                byte[] raw = await File.ReadAllBytesAsync(layoutAsset.Path);
                byte[] data = await Task.Run(() => LevelGraphicsLoader.DecodeResource(raw, cmp, project.GameVersion, layoutAsset.Path));
                LayoutGameFormat format = s2Layout ? LayoutGameFormat.Sonic2Combined : LayoutGameFormat.Sonic3KCombined;
                LayoutDocument layout = await Task.Run(() => LayoutCodec.Read(data, format, byteOrder: byteOrder));
                _workspace.SetLayout(layout, format);
                _workspace.SetLayoutSaveTarget(layoutAsset.Path, byteOrder, cmp);
                status.Add($"Layout {format} carregado: {layout.Foreground.GetLength(0)}×{layout.Foreground.GetLength(1)} frente, {layout.Background.GetLength(0)}×{layout.Background.GetLength(1)} fundo.");
            }
            catch (Exception ex) { status.Add("Falha no layout: " + ex.Message); }
        }
        else if (layoutAsset is { Exists: false }) status.Add("Layout não encontrado: " + layoutAsset.Path);
        else if (layoutAsset is not null) status.Add($"Formato de layout '{layoutFormatName}' ainda não é carregado automaticamente.");'''
if new not in s:
 start = s.find("// Load the real S3K/SKC layout")
 end = s.find("// S3K object position records", start + 1)
 if start < 0 or end < 0:
  print("AVISO: bloco de layout já alterado — mantido.")
 else:
  s = s[:start] + new + "\n\n        " + s[end:]

s=s.replace('''                string blockCompression = level.Settings.GetValueOrDefault("blockcmp")
                    ?? project.Settings.GetValueOrDefault("blockcmp") ?? "Kosinski";''','''                bool isS1Scene = project.GameVersion.Equals("S1", StringComparison.OrdinalIgnoreCase) || project.GameVersion.Equals("SCD", StringComparison.OrdinalIgnoreCase);
                string chunkFormatName = level.Settings.GetValueOrDefault("chunkfmt")
                    ?? project.Settings.GetValueOrDefault("chunkfmt") ?? project.GameVersion;
                bool uses256pxChunks = chunkFormatName.Equals("S1", StringComparison.OrdinalIgnoreCase)
                    || chunkFormatName.Equals("S1_256", StringComparison.OrdinalIgnoreCase)
                    || chunkFormatName.Equals("S1-256", StringComparison.OrdinalIgnoreCase);
                string blockCompression = level.Settings.GetValueOrDefault("blockcmp")
                    ?? project.Settings.GetValueOrDefault("blockcmp") ?? (isS1Scene ? "Enigma" : "Kosinski");''',1)
s=s.replace('ChunkBlockCodec.ReadChunks(chunkBytes.ToArray(), ByteOrder.BigEndian)','ChunkBlockCodec.ReadChunks(chunkBytes.ToArray(), ByteOrder.BigEndian, uses256pxChunks ? 16 : 8)',1)
main.write_text(s, encoding="utf-8")

c=codec.read_text(encoding="utf-8")
try:
 a=c.index("    public static IReadOnlyList<ChunkBlockEntry[]> ReadChunks(")
 b=c.index("\n    public static byte[] WriteBlocks",a)
except ValueError:
 print("AVISO: ReadChunks/WriteBlocks não encontrados — codec mantido.")
 a=b=-1
if a>=0:
    c=c[:a]+'''    public static IReadOnlyList<ChunkBlockEntry[]> ReadChunks(byte[] data, ByteOrder order = ByteOrder.BigEndian)
        => ReadChunks(data, order, BlocksPerChunkSide);

    public static IReadOnlyList<ChunkBlockEntry[]> ReadChunks(byte[] data, ByteOrder order, int blocksPerSide)
    {
        ArgumentNullException.ThrowIfNull(data);
        if (blocksPerSide is not (8 or 16)) throw new ArgumentOutOfRangeException(nameof(blocksPerSide));
        int count = checked(blocksPerSide * blocksPerSide), bytesPerChunk = checked(count * 2);
        if (data.Length % bytesPerChunk != 0) throw new InvalidDataException($"Arquivo de chunks inválido: esperado múltiplo de {bytesPerChunk} bytes, recebido {data.Length}.");
        var result = new ChunkBlockEntry[data.Length / bytesPerChunk][];
        for (int chunk = 0; chunk < result.Length; chunk++)
        {
            result[chunk] = new ChunkBlockEntry[count];
            for (int i = 0; i < count; i++)
            {
                ushort v = ReadU16(data, chunk * bytesPerChunk + i * 2, order);
                result[chunk][i] = new ChunkBlockEntry((ushort)(v & 0x03FF), (v & 0x0400) != 0, (v & 0x0800) != 0, (byte)((v >> 12) & 3), (byte)((v >> 14) & 3));
            }
        }
        return result;
    }
''' + c[b:]
codec.write_text(c, encoding="utf-8")

q=composer.read_text(encoding="utf-8")
a=q.index("    private static byte[,] ComposePlane("); b=q.rindex("\n}")
q=q[:a]+'''    private static byte[,] ComposePlane(ushort[,] plane, byte[,] tilePixels,
        IReadOnlyList<BlockPattern> blocks, IReadOnlyList<ChunkBlockEntry[]> chunks, int maxPixels)
    {
        ArgumentNullException.ThrowIfNull(plane); ArgumentNullException.ThrowIfNull(tilePixels);
        ArgumentNullException.ThrowIfNull(blocks); ArgumentNullException.ThrowIfNull(chunks);
        int side = chunks.Count > 0 && chunks[0].Length == 256 ? 16 : 8, chunkSize = side * 16;
        int width = checked(plane.GetLength(0) * chunkSize), height = checked(plane.GetLength(1) * chunkSize);
        if ((long)width * height > maxPixels) throw new InvalidDataException($"A fase teria {width}×{height} pixels; limite seguro excedido.");
        var output = new byte[width, height]; int tileCols = tilePixels.GetLength(0) / 8;
        int tileCount = tileCols * (tilePixels.GetLength(1) / 8);
        if (tileCols == 0) throw new InvalidDataException("A arte não contém tiles completos.");
        for (int cy=0; cy<plane.GetLength(1); cy++) for (int cx=0; cx<plane.GetLength(0); cx++)
        {
            int id=plane[cx,cy]; if ((uint)id >= (uint)chunks.Count) continue;
            var chunk=chunks[id]; if(chunk.Length != side*side) throw new InvalidDataException($"Chunk {id} inválido.");
            for(int by=0;by<side;by++) for(int bx=0;bx<side;bx++)
            {
                var e=chunk[by*side+bx]; if(e.Block>=blocks.Count) continue; var block=blocks[e.Block];
                for(int ty=0;ty<2;ty++) for(int tx=0;tx<2;tx++)
                {
                    var src=block.Get(e.XFlip?1-tx:tx,e.YFlip?1-ty:ty);
                    var pat=src with { XFlip=src.XFlip^e.XFlip, YFlip=src.YFlip^e.YFlip };
                    if(pat.Tile>=tileCount) continue;
                    int sx0=(pat.Tile%tileCols)*8, sy0=(pat.Tile/tileCols)*8, dx=cx*chunkSize+bx*16+tx*8, dy=cy*chunkSize+by*16+ty*8;
                    for(int py=0;py<8;py++) for(int px=0;px<8;px++)
                        output[dx+px,dy+py]=(byte)(pat.Palette*16+(tilePixels[sx0+(pat.XFlip?7-px:px),sy0+(pat.YFlip?7-py:py)]&15));
                }
            }
        }
        return output;
    }''' + q[b:]
composer.write_text(q, encoding="utf-8")

d=drawable.read_text(encoding="utf-8")
d=d.replace("        const float scale = LayoutCell / 128f;","""        int layoutWidth = workspace.Mode == EditorMode.Background && workspace.Layout is { } active
            ? active.Background.GetLength(0) : workspace.Layout?.Foreground.GetLength(0) ?? 0;
        int chunkSize = layoutWidth > 0 && pixels.GetLength(0) % layoutWidth == 0
            ? Math.Max(128, pixels.GetLength(0) / layoutWidth) : 128;
        float scale = LayoutCell / chunkSize;""",1)
drawable.write_text(d, encoding="utf-8")

test=project/"SonLVL.Core.Tests/Program.cs"
t=test.read_text(encoding="utf-8")
mark='Console.WriteLine("All SonLVL Core regression tests passed.");'
if mark in t and "Sonic 1 256px chunk decode" not in t:
 t=t.replace(mark,'''var s1chunks = ChunkBlockCodec.ReadChunks(new byte[512], ByteOrder.BigEndian, 16);
if (s1chunks.Count != 1 || s1chunks[0].Length != 256) throw new Exception("Sonic 1 256px chunk decode");
var legacyChunks = ChunkBlockCodec.ReadChunks(new byte[128], ByteOrder.BigEndian);
if (legacyChunks.Count != 1 || legacyChunks[0].Length != 64) throw new Exception("Legacy 128px chunk decode");
bool rejectedTruncatedChunk = false;
try { ChunkBlockCodec.ReadChunks(new byte[127], ByteOrder.BigEndian); }
catch (InvalidDataException) { rejectedTruncatedChunk = true; }
if (!rejectedTruncatedChunk) throw new Exception("Truncated chunk data must be rejected");
Console.WriteLine("All SonLVL Core regression tests passed.");''')
 test.write_text(t,encoding="utf-8")
print("Sonic 1 separate layouts and 256px chunk support applied.")
