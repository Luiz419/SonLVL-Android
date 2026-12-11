from pathlib import Path
import shutil

root = Path("source/SonLVL-Android-Port")
if not root.exists():
    raise SystemExit("Pasta extraida do SonLVL nao encontrada")
editor = root / "SonLVL.Mobile/Editor"
main = root / "SonLVL.Mobile/MainPage.cs"

# Workspace ring sprite cache.
p = editor / "EditorWorkspace.cs"
s = p.read_text(encoding="utf-8")
anchor = "    private readonly List<LevelObject> _objects = new();"
add = """    private ObjectSprite? _ringSprite;
    internal ObjectSprite? RingSprite => _ringSprite;
    internal void SetRingSprite(ObjectSprite? sprite) => _ringSprite = sprite;
"""
if "internal ObjectSprite? RingSprite" not in s:
    if anchor not in s: raise SystemExit("Workspace sprite cache anchor missing")
    s = s.replace(anchor, add + anchor, 1)
s = s.replace("_playerSprite = null;", "_playerSprite = null;\n        _ringSprite = null;", 1)
p.write_text(s, encoding="utf-8")

# Hide verbose internal object-definition labels and draw real ring sprites.
p = editor / "PixelCanvasDrawable.cs"
s = p.read_text(encoding="utf-8")
s = s.replace(
    "            DrawMarkers(canvas, workspace.Rings, left, top, right, bottom, Color.FromArgb(\"#42D392\"), false);",
    "            DrawRingSprites(canvas, workspace.Rings, left, top, right, bottom);", 1)
label = """            if (workspace.Zoom >= 0.7)
            {
                canvas.FontColor = Colors.White;
                canvas.FontSize = 7;
                canvas.DrawString(workspace.GetObjectName(item.Id), x + 5, y - 5, 112, 12,
                    HorizontalAlignment.Left, VerticalAlignment.Center);
            }
"""
if label in s:
    s = s.replace(label, "", 1)
method = """    private void DrawRingSprites(ICanvas canvas, IReadOnlyList<LevelMarker> markers,
        float left, float top, float right, float bottom)
    {
        if (workspace.RingSprite is not { } sprite)
        {
            DrawMarkers(canvas, markers, left, top, right, bottom, Color.FromArgb("#FFD84A"), false);
            return;
        }
        int width = sprite.Pixels.GetLength(0), height = sprite.Pixels.GetLength(1);
        Color[] colors = GetPaletteColors(sprite.Palette);
        foreach (LevelMarker marker in markers)
        {
            float x = marker.X * ObjectScale + sprite.OriginX;
            float y = marker.Y * ObjectScale + sprite.OriginY;
            if (x + width < left || x > right || y + height < top || y > bottom) continue;
            for (int py = 0; py < height; py++)
            {
                int px = 0;
                while (px < width)
                {
                    int index = sprite.Pixels[px, py];
                    if (index == 0) { px++; continue; }
                    int run = px + 1;
                    while (run < width && sprite.Pixels[run, py] == index) run++;
                    canvas.FillColor = colors[index % colors.Length];
                    canvas.FillRectangle(x + px, y + py, run - px + 0.02f, 1.02f);
                    px = run;
                }
            }
        }
    }

"""
anchor = "    private static void DrawMarkers(ICanvas canvas,"
if "private void DrawRingSprites(" not in s:
    if anchor not in s: raise SystemExit("Drawable ring method anchor missing")
    s = s.replace(anchor, method + anchor, 1)
p.write_text(s, encoding="utf-8")

# Load ring graphics independently from the placed-object list (rings are a separate data stream).
s = main.read_text(encoding="utf-8")
load_anchor = """        if (_workspace.StartPositions.Count > 0)
        {
            try
                """
if "ObjectSpriteLoader.LoadRingAsync(" not in s:
    player_anchor = """        if (_workspace.StartPositions.Count > 0)
        {
            try
            {
                var playerSprite = await Task.Run(async () => await ObjectSpriteLoader.LoadPlayerAsync("""
    ring_load = """        try
        {
            var ringSprite = await Task.Run(async () => await ObjectSpriteLoader.LoadRingAsync(
                project.ConfigPath, project.GameVersion, loadedGraphics?.Palette ?? _workspace.ArtPalette));
            _workspace.SetRingSprite(ringSprite);
            if (ringSprite is not null) status.Add("Sprite dos anéis carregado da decompilação.");
        }
        catch (Exception ex) { status.Add("Sprite dos anéis não carregado: " + ex.Message); }

"""
    if player_anchor not in s: raise SystemExit("Player load anchor missing in MainPage")
    s = s.replace(player_anchor, ring_load + player_anchor, 1)
main.write_text(s, encoding="utf-8")

# Add the options and level-dimension editor as a separate partial class.
options = root / "SonLVL.Mobile/MainPage.Options.cs"
options.write_text("""using SonLVL.Core.Formats;
using SonLVL.Mobile.Editor;

namespace SonLVL.Mobile;

public sealed partial class MainPage
{
    private async Task ShowEditorOptions()
    {
        string choice = await DisplayActionSheet("Opções do editor", "Fechar", null,
            "Editar dimensões da fase", "Alternar grade", "Zoom 100%", "Ajustar à tela",
            "Modo Fase", "Modo Frente", "Modo Fundo", "Editar célula");
        switch (choice)
        {
            case "Editar dimensões da fase": await EditLevelDimensions(); break;
            case "Alternar grade": _workspace.ToggleLayoutGrid(); _canvas.Invalidate(); break;
            case "Zoom 100%":
                _workspace.SetZoom(1);
                _workspace.Pan(-_workspace.PanX, -_workspace.PanY);
                _canvas.Invalidate();
                break;
            case "Ajustar à tela":
                if (_workspace.Layout is { } fit)
                {
                    double zx = Math.Max(1, _canvas.Width) / (fit.Foreground.GetLength(0) * 24.0);
                    double zy = Math.Max(1, _canvas.Height) / (fit.Foreground.GetLength(1) * 24.0);
                    _workspace.SetZoom(Math.Clamp(Math.Min(zx, zy), 0.25, 8));
                    _workspace.Pan(-_workspace.PanX, -_workspace.PanY);
                    _canvas.Invalidate();
                }
                break;
            case "Modo Fase": _workspace.SetMode(EditorMode.Level); _canvas.Invalidate(); break;
            case "Modo Frente": _workspace.SetMode(EditorMode.Foreground); _canvas.Invalidate(); break;
            case "Modo Fundo": _workspace.SetMode(EditorMode.Background); _canvas.Invalidate(); break;
            case "Editar célula": await EditSelectedData(); break;
        }
    }

    private async Task EditLevelDimensions()
    {
        if (_workspace.Layout is not { } current || _workspace.LayoutFormat is not { } format)
        {
            await DisplayAlert("Editar fase", "Abra ou crie uma fase antes de alterar suas dimensões.", "OK");
            return;
        }
        string? ws = await DisplayPromptAsync("Dimensões da fase", "Largura em células:", initialValue: current.Foreground.GetLength(0).ToString(), keyboard: Keyboard.Numeric);
        if (ws is null) return;
        string? hs = await DisplayPromptAsync("Dimensões da fase", "Altura em células:", initialValue: current.Foreground.GetLength(1).ToString(), keyboard: Keyboard.Numeric);
        if (hs is null) return;
        if (!int.TryParse(ws, out int width) || !int.TryParse(hs, out int height))
        {
            await DisplayAlert("Dimensões", "Informe números inteiros válidos.", "OK");
            return;
        }
        bool valid = format switch
        {
            LayoutGameFormat.Sonic1Separate => width is >= 1 and <= 64 && height is >= 1 and <= 8,
            LayoutGameFormat.Sonic2Combined => width == 128 && height == 16,
            _ => width is >= 1 and <= 200 && height is >= 1 and <= 32
        };
        if (!valid)
        {
            await DisplayAlert("Dimensões", format == LayoutGameFormat.Sonic2Combined
                ? "O formato combinado do Sonic 2 exige 128×16 células."
                : format == LayoutGameFormat.Sonic1Separate
                    ? "Sonic 1 aceita largura 1–64 e altura 1–8."
                    : "Sonic 3 & Knuckles aceita largura 1–200 e altura 1–32.", "OK");
            return;
        }
        if (width == current.Foreground.GetLength(0) && height == current.Foreground.GetLength(1)) return;
        var resized = LayoutDocument.Create(width, height);
        Copy(current.Foreground, resized.Foreground);
        Copy(current.Background, resized.Background);
        Copy(current.ForegroundLoop, resized.ForegroundLoop);
        Copy(current.BackgroundLoop, resized.BackgroundLoop);
        _workspace.SetLayout(resized, format);
        _canvas.Invalidate();
        await DisplayAlert("Fase atualizada", $"Novo tamanho: {width}×{height} células. Use Salvar ou Exportar para gravar as alterações.", "OK");
    }

    private static void Copy<T>(T[,] source, T[,] destination)
    {
        int width = Math.Min(source.GetLength(0), destination.GetLength(0));
        int height = Math.Min(source.GetLength(1), destination.GetLength(1));
        for (int y = 0; y < height; y++)
        for (int x = 0; x < width; x++)
            destination[x, y] = source[x, y];
    }
}
""", encoding="utf-8")

# Mark the existing page partial so the new options file can extend it.
s = s.replace("public sealed class MainPage : ContentPage", "public sealed partial class MainPage : ContentPage", 1)

# Add options entry to the horizontally scrollable editor toolbar.
if 'MakeButton("Opções", ShowEditorOptions)' not in s:
    anchor = '        modes.Add(MakeButton("Novo bloco/chunk", AddChunkBlock));'
    if anchor not in s: raise SystemExit("Toolbar insertion point missing")
    s = s.replace(anchor, anchor + '\n        modes.Add(MakeButton("Opções", ShowEditorOptions));', 1)
main.write_text(s, encoding="utf-8")
print("Correções visuais, sprite dos anéis e opções/edição de dimensões instaladas.")
