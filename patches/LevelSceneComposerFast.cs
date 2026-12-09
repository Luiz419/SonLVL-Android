using SonLVL.Core.Formats;

namespace SonLVL.Mobile.Editor;

internal static class LevelSceneComposerFast
{
    public static byte[,] ComposeForeground(LayoutDocument layout, byte[,] art, IReadOnlyList<BlockPattern> blocks, IReadOnlyList<ChunkBlockEntry[]> chunks)
        => Compose(layout.Foreground, art, blocks, chunks);
    public static byte[,] ComposeBackground(LayoutDocument layout, byte[,] art, IReadOnlyList<BlockPattern> blocks, IReadOnlyList<ChunkBlockEntry[]> chunks)
        => Compose(layout.Background, art, blocks, chunks);

    private static byte[,] Compose(ushort[,] plane, byte[,] art, IReadOnlyList<BlockPattern> blocks, IReadOnlyList<ChunkBlockEntry[]> chunks)
    {
        int width = checked(plane.GetLength(0) * 128), height = checked(plane.GetLength(1) * 128);
        if ((long)width * height > 32_000_000) throw new InvalidDataException("Fase excede o limite de memória.");
        int tileColumns = art.GetLength(0) / 8, tileCount = tileColumns * (art.GetLength(1) / 8);
        var output = new byte[width, height];
        var cache = new Dictionary<int, byte[,]>();
        for (int cy = 0; cy < plane.GetLength(1); cy++)
        for (int cx = 0; cx < plane.GetLength(0); cx++)
        {
            int id = plane[cx, cy];
            if ((uint)id >= (uint)chunks.Count) continue;
            if (!cache.TryGetValue(id, out byte[,]? pixels))
            {
                pixels = Render(chunks[id], art, blocks, tileColumns, tileCount);
                cache.Add(id, pixels);
            }
            for (int y = 0; y < 128; y++)
            for (int x = 0; x < 128; x++)
                output[cx * 128 + x, cy * 128 + y] = pixels[x, y];
        }
        return output;
    }

    private static byte[,] Render(ChunkBlockEntry[] chunk, byte[,] art, IReadOnlyList<BlockPattern> blocks, int tileColumns, int tileCount)
    {
        var output = new byte[128, 128];
        for (int by = 0; by < 8; by++)
        for (int bx = 0; bx < 8; bx++)
        {
            ChunkBlockEntry entry = chunk[by * 8 + bx];
            if (entry.Block >= blocks.Count) continue;
            BlockPattern block = blocks[entry.Block];
            for (int ty = 0; ty < 2; ty++)
            for (int tx = 0; tx < 2; tx++)
            {
                TilePattern source = block.Get(entry.XFlip ? 1 - tx : tx, entry.YFlip ? 1 - ty : ty);
                TilePattern t = source with { XFlip = source.XFlip ^ entry.XFlip, YFlip = source.YFlip ^ entry.YFlip };
                if (t.Tile >= tileCount) continue;
                int sx0 = (t.Tile % tileColumns) * 8, sy0 = (t.Tile / tileColumns) * 8;
                int dx0 = bx * 16 + tx * 8, dy0 = by * 16 + ty * 8;
                for (int y = 0; y < 8; y++)
                for (int x = 0; x < 8; x++)
                {
                    int sx = sx0 + (t.XFlip ? 7 - x : x), sy = sy0 + (t.YFlip ? 7 - y : y);
                    output[dx0 + x, dy0 + y] = (byte)(t.Palette * 16 + (art[sx, sy] & 15));
                }
            }
        }
        return output;
    }
}
