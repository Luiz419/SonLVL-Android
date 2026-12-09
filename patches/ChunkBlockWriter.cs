using System.Buffers.Binary;
using SonLVL.Core.Formats;

namespace SonLVL.Mobile.Editor;

internal static class ChunkBlockWriter
{
    public static byte[] WriteBlocks(IReadOnlyList<BlockPattern> blocks)
    {
        var data = new byte[checked(blocks.Count * ChunkBlockCodec.BlockEntrySize)];
        for (int i = 0; i < blocks.Count; i++)
        {
            WriteTile(data, i * 8, blocks[i].TopLeft);
            WriteTile(data, i * 8 + 2, blocks[i].TopRight);
            WriteTile(data, i * 8 + 4, blocks[i].BottomLeft);
            WriteTile(data, i * 8 + 6, blocks[i].BottomRight);
        }
        return data;
    }

    public static byte[] WriteChunks(IReadOnlyList<ChunkBlockEntry[]> chunks)
    {
        var data = new byte[checked(chunks.Count * ChunkBlockCodec.ChunkEntrySize)];
        for (int c = 0; c < chunks.Count; c++)
        {
            if (chunks[c] is null || chunks[c].Length != 64)
                throw new InvalidDataException($"Chunk {c} precisa conter 64 blocos.");
            for (int i = 0; i < 64; i++)
            {
                var e = chunks[c][i];
                ushort word = (ushort)(e.Block | (e.XFlip ? 0x0400 : 0) | (e.YFlip ? 0x0800 : 0) | (e.Solidity1 << 12) | (e.Solidity2 << 14));
                BinaryPrimitives.WriteUInt16BigEndian(data.AsSpan(c * 128 + i * 2, 2), word);
            }
        }
        return data;
    }

    private static void WriteTile(byte[] data, int offset, TilePattern t)
    {
        ushort word = (ushort)(t.Tile | (t.XFlip ? 0x0800 : 0) | (t.YFlip ? 0x1000 : 0) | (t.Palette << 13) | (t.Priority ? 0x8000 : 0));
        BinaryPrimitives.WriteUInt16BigEndian(data.AsSpan(offset, 2), word);
    }
}
