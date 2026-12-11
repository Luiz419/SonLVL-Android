"""Performance patch for SonLVL Mobile.

Runs after ApplySonic2Regions.py. Fixes:
  1. Chunks are drawn as cached bitmaps (1 DrawImage per chunk) instead of
     thousands of FillRectangle calls per frame.
  2. Zoomed-out view draws merged runs of average colours instead of every chunk.
  3. Region cache is large enough to hold the whole zone (no thrashing).
  4. Cache-ready redraws are throttled instead of one Invalidate per chunk.
  5. Painting layout cells no longer recomposes the entire level.
  6. Layout grid is skipped when cells are too small to see.
"""
from pathlib import Path
import shutil

# Use the same structure-based project discovery as ApplySonic2Regions.py.
source = Path("source")
candidates = []
for core_dir in source.rglob("SonLVL.Core"):
    root_candidate = core_dir.parent
    required = (
        root_candidate / "SonLVL.Mobile" / "MainPage.cs",
        root_candidate / "SonLVL.Mobile" / "Editor",
        root_candidate / "SonLVL.Core.Tests" / "Program.cs",
        core_dir / "Formats",
    )
    if all(path.exists() for path in required):
        candidates.append(root_candidate)

if len(candidates) != 1:
    print("Raizes candidatas encontradas:")
    for candidate in candidates:
        print(" -", candidate)
    print("Projetos C# encontrados em source/:")
    for path in sorted(source.rglob("*.csproj")):
        print(" -", path)
    raise SystemExit(
        f"Esperava exatamente uma raiz SonLVL Android compativel; encontrei {len(candidates)}."
    )

root = candidates[0]
print("Projeto SonLVL localizado para performance:", root)

core = root / "SonLVL.Core/Formats"
editor = root / "SonLVL.Mobile/Editor"
main_page = root / "SonLVL.Mobile/MainPage.cs"


def replace_once(text: str, old: str, new: str, label: str) -> str:
    if old not in text:
        raise SystemExit(f"Trecho nao encontrado ({label})")
    return text.replace(old, new, 1)


# 1) Bitmap cache class
shutil.copy("patches/ChunkBitmapCache.cs", editor / "ChunkBitmapCache.cs")

# 2) Region cache capacity limit
path = core / "LevelSceneRegionCache.cs"
text = path.read_text(encoding="utf-8")
text = replace_once(text, "Math.Clamp(capacity,8,256)", "Math.Clamp(capacity,8,1024)", "capacity clamp")
path.write_text(text, encoding="utf-8")

# 3) Drawable: bitmap-based region drawing + grid skip
path = editor / "PixelCanvasDrawable.cs"
text = path.read_text(encoding="utf-8")
start = text.index("    private void DrawRegionPlane(")
end = text.index("    private void DrawScene(ICanvas canvas, byte[,] pixels, uint[] palette,")
new_method = '''    private readonly ChunkBitmapCache _bitmaps = new();
    private uint[]? _fallbackPalette;

    private void DrawRegionPlane(ICanvas canvas, LevelSceneRegionCache cache, ushort[,] plane, uint[] palette,
        float left, float top, float right, float bottom, float zoom, bool transparentZero)
    {
        if (palette.Length == 0) palette = _fallbackPalette ??= GenesisArtCodec.CreateDefaultPalette();
        int width = plane.GetLength(0), height = plane.GetLength(1);
        int x0 = Math.Clamp((int)Math.Floor(left / LayoutCell), 0, width);
        int x1 = Math.Clamp((int)Math.Ceiling(right / LayoutCell), 0, width);
        int y0 = Math.Clamp((int)Math.Floor(top / LayoutCell), 0, height);
        int y1 = Math.Clamp((int)Math.Ceiling(bottom / LayoutCell), 0, height);
        if (x1 <= x0 || y1 <= y0) return;

        // Cells smaller than ~10 screen pixels are drawn as flat average colours,
        // merged into horizontal runs, which keeps the zoomed-out view fast.
        bool overview = LayoutCell * zoom < 10f;
        const float overlap = 0.3f;

        for (int y = y0; y < y1; y++)
        {
            int runStart = -1;
            ushort runId = 0;
            Color? runColor = null;
            for (int x = x0; x < x1; x++)
            {
                ushort id = plane[x, y];
                if (overview)
                {
                    if (runStart >= 0 && id == runId) continue;
                    if (runStart >= 0)
                    {
                        FillRun(canvas, runColor, runStart, x, y);
                        runStart = -1;
                    }
                    if (!cache.TryGetChunk(id, out byte[,]? overviewChunk) || overviewChunk is null) continue;
                    Color? average = _bitmaps.GetAverage(overviewChunk, palette, transparentZero);
                    if (average is null) continue;
                    runStart = x; runId = id; runColor = average;
                }
                else
                {
                    if (!cache.TryGetChunk(id, out byte[,]? chunk) || chunk is null) continue;
                    Microsoft.Maui.Graphics.IImage? image = _bitmaps.GetImage(chunk, palette, transparentZero);
                    if (image is null) continue;
                    canvas.DrawImage(image, x * LayoutCell, y * LayoutCell, LayoutCell + overlap, LayoutCell + overlap);
                }
            }
            if (overview && runStart >= 0) FillRun(canvas, runColor, runStart, x1, y);
        }
    }

    private static void FillRun(ICanvas canvas, Color? color, int startX, int endX, int y)
    {
        if (color is null) return;
        canvas.FillColor = color;
        canvas.FillRectangle(startX * LayoutCell, y * LayoutCell,
            (endX - startX) * LayoutCell + 0.3f, LayoutCell + 0.3f);
    }

'''
text = text[:start] + new_method + text[end:]
text = replace_once(text,
    "        if (!workspace.LayoutGridVisible) return;",
    "        if (!workspace.LayoutGridVisible || LayoutCell * zoom < 8f) return;",
    "grid skip")
path.write_text(text, encoding="utf-8")

# 4) MainPage: bigger cache, throttled invalidate, no full recompose on paint
text = main_page.read_text(encoding="utf-8")
# The Sonic 2 patch installs the region cache using this callback. Replace
# only that callback/capacity pair; fail with useful context if it is absent.
old_cache_callback = "() => MainThread.BeginInvokeOnMainThread(() => _canvas.Invalidate()), 48));"
new_cache_callback = "RequestCanvasInvalidate, Math.Clamp(sceneData.ChunkCount + 8, 48, 640)));"
if old_cache_callback in text:
    text = text.replace(old_cache_callback, new_cache_callback, 1)
elif new_cache_callback not in text:
    raise SystemExit("Criação do cache regional não encontrada na MainPage.cs; verifique ApplySonic2Regions.py.")
text = replace_once(text,
    "    private async Task RefreshLayoutPreviewAsync()\n    {\n",
    '''    private int _invalidatePending;

    // Chunks finish composing on background threads; coalesce the redraw requests
    // so a burst of finished chunks causes one redraw instead of hundreds.
    private void RequestCanvasInvalidate()
    {
        if (Interlocked.Exchange(ref _invalidatePending, 1) != 0) return;
        MainThread.BeginInvokeOnMainThread(async () =>
        {
            await Task.Delay(40);
            Interlocked.Exchange(ref _invalidatePending, 0);
            _canvas.Invalidate();
        });
    }

    private async Task RefreshLayoutPreviewAsync()
    {
        // With the region cache the canvas reads the layout directly, so painting
        // cells only needs a redraw, not a recomposition of the whole level.
        if (_workspace.RegionCache is not null) { _canvas.Invalidate(); return; }
''',
    "RefreshLayoutPreviewAsync")
main_page.write_text(text, encoding="utf-8")
print("Patch de desempenho aplicado.")
