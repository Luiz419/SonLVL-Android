using System.Runtime.CompilerServices;
using Microsoft.Maui.Graphics;
using Microsoft.Maui.Graphics.Platform;
using IImage = Microsoft.Maui.Graphics.IImage;

namespace SonLVL.Mobile.Editor;

/// <summary>
/// Converts composed 128x128 chunk pixel arrays into GPU-friendly bitmaps once,
/// so each visible chunk costs a single DrawImage call instead of thousands of
/// FillRectangle calls per frame. Entries live as long as the pixel array does
/// (ConditionalWeakTable), so evicting a chunk from the region cache frees its bitmap.
/// </summary>
internal sealed class ChunkBitmapCache
{
    private sealed class CacheEntry
    {
        public IImage? Image;
        public uint[] Palette = Array.Empty<uint>();
        public Color? Average;
    }

    private readonly ConditionalWeakTable<byte[,], CacheEntry> _opaque = new();
    private readonly ConditionalWeakTable<byte[,], CacheEntry> _transparent = new();

    public IImage? GetImage(byte[,] pixels, uint[] palette, bool transparentZero)
        => GetEntry(pixels, palette, transparentZero).Image;

    /// <summary>Average colour of the chunk, or null when it has no visible pixels.</summary>
    public Color? GetAverage(byte[,] pixels, uint[] palette, bool transparentZero)
        => GetEntry(pixels, palette, transparentZero).Average;

    private CacheEntry GetEntry(byte[,] pixels, uint[] palette, bool transparentZero)
    {
        var table = transparentZero ? _transparent : _opaque;
        if (table.TryGetValue(pixels, out CacheEntry? existing) && ReferenceEquals(existing.Palette, palette))
            return existing;
        if (existing is not null) table.Remove(pixels);
        CacheEntry created = Build(pixels, palette, transparentZero);
        table.Add(pixels, created);
        return created;
    }

    private static CacheEntry Build(byte[,] pixels, uint[] palette, bool transparentZero)
    {
        int width = pixels.GetLength(0), height = pixels.GetLength(1);
        var argb = new int[width * height];
        long r = 0, g = 0, b = 0;
        int visible = 0;
        for (int y = 0; y < height; y++)
        {
            for (int x = 0; x < width; x++)
            {
                int index = palette.Length == 0 ? 0 : pixels[x, y] % palette.Length;
                if (transparentZero && index == 0) continue; // stays 0 = fully transparent
                uint c = palette[index];
                argb[y * width + x] = unchecked((int)c);
                r += (c >> 16) & 0xFF; g += (c >> 8) & 0xFF; b += c & 0xFF;
                visible++;
            }
        }

        var entry = new CacheEntry { Palette = palette };
        if (visible > 0)
        {
            entry.Average = Color.FromRgb((int)(r / visible), (int)(g / visible), (int)(b / visible));
            Android.Graphics.Bitmap? bitmap = Android.Graphics.Bitmap.CreateBitmap(
                argb, width, height, Android.Graphics.Bitmap.Config.Argb8888!);
            if (bitmap is not null) entry.Image = new PlatformImage(bitmap);
        }
        return entry;
    }
}
