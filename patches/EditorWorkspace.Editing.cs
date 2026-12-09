using SonLVL.Core.Formats;

namespace SonLVL.Mobile.Editor;

public sealed partial class EditorWorkspace
{
    private readonly List<BlockPattern> _blocks = new();
    private readonly List<ChunkBlockEntry[]> _chunks = new();
    public IReadOnlyList<BlockPattern> Blocks => _blocks;
    public IReadOnlyList<ChunkBlockEntry[]> Chunks => _chunks;
    public int SelectedChunkIndex { get; private set; } = -1;
    public int SelectedBlockIndex { get; private set; } = -1;

    public void SetBlocksAndChunks(IReadOnlyList<BlockPattern>? blocks, IReadOnlyList<ChunkBlockEntry[]>? chunks)
    {
        _blocks.Clear(); if (blocks is not null) _blocks.AddRange(blocks);
        _chunks.Clear(); if (chunks is not null) _chunks.AddRange(chunks.Select(c => c.ToArray()));
        SelectedBlockIndex = _blocks.Count == 0 ? -1 : 0;
        SelectedChunkIndex = _chunks.Count == 0 ? -1 : 0;
    }

    public bool SetChunkBlock(int chunk, int x, int y, ushort block)
    {
        if ((uint)chunk >= (uint)_chunks.Count || (uint)x >= 8 || (uint)y >= 8 || block >= _blocks.Count) return false;
        int i = y * 8 + x;
        _chunks[chunk][i] = _chunks[chunk][i] with { Block = block };
        SelectedChunkIndex = chunk;
        return true;
    }

    public bool SetBlockTiles(int index, ushort topLeft, ushort topRight, ushort bottomLeft, ushort bottomRight)
    {
        if ((uint)index >= (uint)_blocks.Count || topLeft > 2047 || topRight > 2047 || bottomLeft > 2047 || bottomRight > 2047) return false;
        BlockPattern old = _blocks[index];
        _blocks[index] = old with
        {
            TopLeft = old.TopLeft with { Tile = topLeft },
            TopRight = old.TopRight with { Tile = topRight },
            BottomLeft = old.BottomLeft with { Tile = bottomLeft },
            BottomRight = old.BottomRight with { Tile = bottomRight }
        };
        SelectedBlockIndex = index;
        return true;
    }

    public bool DeleteChunk(int index)
    {
        if ((uint)index >= (uint)_chunks.Count || _chunks.Count <= 1) return false;
        _chunks.RemoveAt(index);
        if (Layout is not null)
        {
            Remap(Layout.Foreground, index);
            Remap(Layout.Background, index);
        }
        SelectedChunkIndex = Math.Clamp(index, 0, _chunks.Count - 1);
        return true;
    }

    private static void Remap(ushort[,] plane, int removed)
    {
        for (int y = 0; y < plane.GetLength(1); y++)
        for (int x = 0; x < plane.GetLength(0); x++)
        {
            ushort value = plane[x, y];
            plane[x, y] = value == removed ? (ushort)0 : value > removed ? (ushort)(value - 1) : value;
        }
    }

    public void SetLayoutCell(bool background, int x, int y, ushort chunk)
    {
        if (Layout is null) return;
        ushort[,] plane = background ? Layout.Background : Layout.Foreground;
        if ((uint)x >= (uint)plane.GetLength(0) || (uint)y >= (uint)plane.GetLength(1)) return;
        if (_chunks.Count > 0 && chunk >= _chunks.Count) return;
        plane[x, y] = chunk;
    }

    public void CreateNewLevel(int width, int height, LayoutGameFormat format)
    {
        Layout = LayoutDocument.Create(width, height);
        LayoutFormat = format;
        _objects.Clear(); _undo.Clear(); _redo.Clear();
        _blocks.Clear(); _chunks.Clear();
        SelectedObjectIndex = SelectedBlockIndex = SelectedChunkIndex = -1;
        ScenePixels = BackgroundScenePixels = null;
        PanX = PanY = 0;
        Mode = EditorMode.Level;
    }

    public void AddObject(LevelObject item)
    {
        BeginObjectEdit();
        _objects.Add(item);
        SelectedObjectIndex = _objects.Count - 1;
        EndObjectEdit();
    }

    public bool DeleteSelectedObject()
    {
        if ((uint)SelectedObjectIndex >= (uint)_objects.Count) return false;
        BeginObjectEdit();
        _objects.RemoveAt(SelectedObjectIndex);
        SelectedObjectIndex = _objects.Count == 0 ? -1 : Math.Min(SelectedObjectIndex, _objects.Count - 1);
        EndObjectEdit();
        return true;
    }
}
