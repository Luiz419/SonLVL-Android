from pathlib import Path
import re

root = Path("source")

def one(name):
    xs = list(root.rglob(name))
    if len(xs) != 1:
        raise SystemExit(f"{name}: esperado 1 arquivo, encontrado {len(xs)}")
    return xs[0]

wp = one("EditorWorkspace.cs")
w = wp.read_text(encoding="utf-8")
if "SelectedArtTileIndex" not in w:
    anchor = "    public byte[,]? ArtPixels { get; private set; }\n"
    code = """    public int SelectedArtTileIndex { get; private set; } = -1;
    public bool ArtTilePaintEnabled { get; private set; }
    private readonly Stack<byte[,]> _artTileUndo = new();
    private readonly Stack<byte[,]> _artTileRedo = new();
    private bool _artTileStrokeOpen;

    public int ArtTileColumns => ArtPixels is { } a ? (a.GetLength(0) + 7) / 8 : 0;
    public int ArtTileRows => ArtPixels is { } a ? (a.GetLength(1) + 7) / 8 : 0;
    public void SelectArtTile(int index)
    {
        int count = ArtTileColumns * ArtTileRows;
        SelectedArtTileIndex = index >= 0 && index < count ? index : -1;
    }
    public void ToggleArtTilePaint() => ArtTilePaintEnabled = !ArtTilePaintEnabled;
    private byte[,] CloneArtPixels()
    {
        var source = ArtPixels!;
        return (byte[,])source.Clone();
    }
    public void BeginArtTileStroke()
    {
        if (ArtPixels is null || SelectedArtTileIndex < 0 || _artTileStrokeOpen) return;
        _artTileUndo.Push(CloneArtPixels());
        while (_artTileUndo.Count > 100)
        {
            var keep = _artTileUndo.Reverse().Take(100).ToArray();
            _artTileUndo.Clear();
            foreach (var item in keep) _artTileUndo.Push(item);
        }
        _artTileRedo.Clear();
        _artTileStrokeOpen = true;
    }
    public void EndArtTileStroke() => _artTileStrokeOpen = false;
    public bool PaintArtTilePixel(int pixelX, int pixelY)
    {
        if (ArtPixels is not { } art || SelectedArtTileIndex < 0 ||
            SelectedPaletteColorIndex < 0 || ArtPalette.Length == 0) return false;
        int tileX = (SelectedArtTileIndex % ArtTileColumns) * 8;
        int tileY = (SelectedArtTileIndex / ArtTileColumns) * 8;
        if (pixelX < tileX || pixelX >= Math.Min(tileX + 8, art.GetLength(0)) ||
            pixelY < tileY || pixelY >= Math.Min(tileY + 8, art.GetLength(1))) return false;
        if (!_artTileStrokeOpen) BeginArtTileStroke();
        byte value = (byte)(SelectedPaletteColorIndex % ArtPalette.Length);
        if (art[pixelX, pixelY] == value) return false;
        art[pixelX, pixelY] = value;
        return true;
    }
    public bool UndoArtTile()
    {
        if (ArtPixels is null || _artTileUndo.Count == 0) return false;
        _artTileRedo.Push(CloneArtPixels());
        ArtPixels = _artTileUndo.Pop();
        _artTileStrokeOpen = false;
        return true;
    }
    public bool RedoArtTile()
    {
        if (ArtPixels is null || _artTileRedo.Count == 0) return false;
        _artTileUndo.Push(CloneArtPixels());
        ArtPixels = _artTileRedo.Pop();
        _artTileStrokeOpen = false;
        return true;
    }

"""
    if w.count(anchor) != 1: raise SystemExit("ArtPixels anchor não encontrado")
    w = w.replace(anchor, code + anchor, 1)
    wp.write_text(w, encoding="utf-8")

mp = one("MainPage.cs")
m = mp.read_text(encoding="utf-8")
# Add controls to the editor action strip.
anchor = '        modes.Add(MakeButton("Navegar blocos/chunks", BrowseChunkBlockCatalog));\n'
buttons = anchor + """        modes.Add(MakeButton("Pintar Tile: ligar/desligar", ToggleArtTilePaint));
        modes.Add(MakeButton("Selecionar cor da paleta", OpenPaletteEditor));
"""
if 'MakeButton("Pintar Tile: ligar/desligar"' not in m:
    if m.count(anchor) != 1: raise SystemExit("Âncora dos botões de editor não encontrada")
    m = m.replace(anchor, buttons, 1)

# Touch routing: Tiles mode selects an 8x8 tile or paints within the selected tile.
anchor = """            if (_workspace.Mode == EditorMode.Palette)
            {
                SelectPaletteColorAt(touch.X, touch.Y);
                return;
            }
"""
replacement = anchor + """            if (_workspace.Mode == EditorMode.Tiles)
            {
                if (_workspace.ArtTilePaintEnabled)
                {
                    _workspace.BeginArtTileStroke();
                    PaintArtTileAt(touch.X, touch.Y);
                }
                else SelectArtTileAt(touch.X, touch.Y);
                return;
            }
"""
if "SelectArtTileAt(touch.X, touch.Y)" not in m:
    if m.count(anchor) != 1: raise SystemExit("Roteamento de toque da paleta não encontrado")
    m = m.replace(anchor, replacement, 1)

# Add drag painting and end stroke handling using the actual DragInteraction block.
anchor = """            if (_workspace.Mode == EditorMode.Collision)
            {
                PaintCollisionAt(touch.X, touch.Y);
                return;
            }
            if (_rectangleSelecting)
"""
replacement = """            if (_workspace.Mode == EditorMode.Collision)
            {
                PaintCollisionAt(touch.X, touch.Y);
                return;
            }
            if (_workspace.Mode == EditorMode.Tiles)
            {
                if (_workspace.ArtTilePaintEnabled) PaintArtTileAt(touch.X, touch.Y);
                return;
            }
            if (_rectangleSelecting)
"""
if "if (_workspace.Mode == EditorMode.Tiles)\n            {\n                if (_workspace.ArtTilePaintEnabled) PaintArtTileAt" not in m:
    if m.count(anchor) == 1:
        m = m.replace(anchor, replacement, 1)
    else:
        # Search only inside the DragInteraction handler; tolerate indentation and line-ending differences.
        drag_start = m.find("_canvas.DragInteraction")
        drag_end = m.find("_canvas.EndInteraction", drag_start)
        if drag_start < 0 or drag_end < 0:
            raise SystemExit("Handler DragInteraction não encontrado")
        drag = m[drag_start:drag_end]
        collision = re.compile(
            r'(if\s*\(_workspace\.Mode\s*==\s*EditorMode\.Collision\)\s*\{.*?return;\s*\})\s*(if\s*\(_rectangleSelecting\))',
            re.S
        )
        tile_branch = """if (_workspace.Mode == EditorMode.Tiles)
            {
                if (_workspace.ArtTilePaintEnabled) PaintArtTileAt(touch.X, touch.Y);
                return;
            }
            """
        drag, count = collision.subn(lambda match: match.group(1) + "\\n            " + tile_branch + match.group(2), drag, count=1)
        if count != 1:
            raise SystemExit("Bloco Collision/rectangle dentro de DragInteraction não encontrado")
        m = m[:drag_start] + drag + m[drag_end:]
# Close the active stroke at the end or cancellation of the gesture.
end_anchor = "        _canvas.EndInteraction += (_, _) =>\n        {\n"
if end_anchor in m and "EndArtTileStroke" not in m:
    m = m.replace(end_anchor, end_anchor + "            _workspace.EndArtTileStroke();\n", 1)
cancel_anchor = "        _canvas.CancelInteraction += (_, _) => {"
if cancel_anchor in m and "EndArtTileStroke" not in m:
    m = m.replace(cancel_anchor, cancel_anchor + " _workspace.EndArtTileStroke();", 1)

# Insert tile helpers before palette selection helper.
anchor = "    private void SelectPaletteColorAt(float screenX, float screenY)\n"
methods = """    private void SelectArtTileAt(float screenX, float screenY)
    {
        if (_workspace.ArtPixels is not { } art) return;
        float x = (screenX - (float)_workspace.PanX) / (float)_workspace.Zoom / 2f;
        float y = (screenY - (float)_workspace.PanY) / (float)_workspace.Zoom / 2f;
        if (x < 0 || y < 0 || x >= art.GetLength(0) || y >= art.GetLength(1)) return;
        int columns = _workspace.ArtTileColumns;
        int index = ((int)y / 8) * columns + ((int)x / 8);
        _workspace.SelectArtTile(index);
        _modeLabel.Text = $"Tile {index:X3} • posição {(int)x % 8},{(int)y % 8} • 8×8 pixels.";
        _canvas.Invalidate();
    }

    private void PaintArtTileAt(float screenX, float screenY)
    {
        float x = (screenX - (float)_workspace.PanX) / (float)_workspace.Zoom / 2f;
        float y = (screenY - (float)_workspace.PanY) / (float)_workspace.Zoom / 2f;
        if (_workspace.PaintArtTilePixel((int)x, (int)y))
        {
            _modeLabel.Text = $"Pintando Tile {_workspace.SelectedArtTileIndex:X3} com a cor {_workspace.SelectedPaletteColorIndex:X2}.";
            _canvas.Invalidate();
        }
    }

    private Task ToggleArtTilePaint()
    {
        if (_workspace.ArtPixels is null)
            return DisplayAlert("Editor de Tiles", "Carregue a arte primeiro.", "OK");
        _workspace.ToggleArtTilePaint();
        _modeLabel.Text = _workspace.ArtTilePaintEnabled
            ? "Pintura ativada: selecione um Tile e pinte com a cor ativa da paleta."
            : "Seleção de Tiles ativada: toque em um bloco 8×8 para selecioná-lo.";
        _canvas.Invalidate();
        return Task.CompletedTask;
    }

"""
if "private void SelectArtTileAt(" not in m:
    if m.count(anchor) != 1: raise SystemExit("Ponto de inserção do editor de Tiles não encontrado")
    m = m.replace(anchor, methods + anchor, 1)

# Route global Undo/Redo through tile-pixel history.
m = m.replace(
    "        if (_workspace.Mode == EditorMode.Palette) _workspace.UndoPalette();",
    "        if (_workspace.Mode == EditorMode.Palette) _workspace.UndoPalette();\n        else if (_workspace.Mode == EditorMode.Tiles) _workspace.UndoArtTile();",
    1)
m = m.replace(
    "        if (_workspace.Mode == EditorMode.Palette) _workspace.RedoPalette();",
    "        if (_workspace.Mode == EditorMode.Palette) _workspace.RedoPalette();\n        else if (_workspace.Mode == EditorMode.Tiles) _workspace.RedoArtTile();",
    1)
mp.write_text(m, encoding="utf-8")

dp = one("PixelCanvasDrawable.cs")
d = dp.read_text(encoding="utf-8")
old = "        else if (workspace.Mode == EditorMode.Art && workspace.ArtPixels is { } art)\n            DrawArt(canvas, art, left, top, right, bottom, zoom);\n"
new = old + """        else if (workspace.Mode == EditorMode.Tiles && workspace.ArtPixels is { } tileArt)
        {
            DrawArt(canvas, tileArt, left, top, right, bottom, zoom);
            DrawTileAtlasGrid(canvas, tileArt, left, top, right, bottom);
        }
"""
if "DrawTileAtlasGrid(canvas" not in d:
    if d.count(old) != 1: raise SystemExit("Ramo de renderização Art não encontrado")
    d = d.replace(old, new, 1)
    anchor = "    private void DrawArt(ICanvas canvas, byte[,] pixels, float left, float top, float right, float bottom, float zoom)\n"
    helper = """    private void DrawTileAtlasGrid(ICanvas canvas, byte[,] pixels, float left, float top, float right, float bottom)
    {
        int width = pixels.GetLength(0), height = pixels.GetLength(1);
        canvas.StrokeSize = 0.7f;
        canvas.StrokeColor = Color.FromRgba(210, 220, 235, 85);
        int startX = Math.Max(0, (int)Math.Floor(left / 16f));
        int endX = Math.Min((width + 7) / 8, (int)Math.Ceiling(right / 16f));
        int startY = Math.Max(0, (int)Math.Floor(top / 16f));
        int endY = Math.Min((height + 7) / 8, (int)Math.Ceiling(bottom / 16f));
        for (int ty = startY; ty < endY; ty++)
            for (int tx = startX; tx < endX; tx++)
                canvas.DrawRectangle(tx * 16f, ty * 16f, Math.Min(8, width - tx * 8) * 2f, Math.Min(8, height - ty * 8) * 2f);
        if (workspace.SelectedArtTileIndex >= 0 && workspace.ArtTileColumns > 0)
        {
            int tx = workspace.SelectedArtTileIndex % workspace.ArtTileColumns;
            int ty = workspace.SelectedArtTileIndex / workspace.ArtTileColumns;
            canvas.StrokeColor = Color.FromArgb("#FFD34E");
            canvas.StrokeSize = 2.2f;
            canvas.DrawRectangle(tx * 16f, ty * 16f, Math.Min(8, width - tx * 8) * 2f, Math.Min(8, height - ty * 8) * 2f);
        }
    }

"""
    if d.count(anchor) != 1: raise SystemExit("DrawArt method não encontrado")
    d = d.replace(anchor, helper + anchor, 1)
    dp.write_text(d, encoding="utf-8")

project = one("SonLVL.Mobile.csproj")
cs = project.read_text(encoding="utf-8")
cs, a = re.subn(r"<ApplicationDisplayVersion>[^<]+</ApplicationDisplayVersion>", "<ApplicationDisplayVersion>2.9.0</ApplicationDisplayVersion>", cs, count=1)
cs, b = re.subn(r"<ApplicationVersion>\d+</ApplicationVersion>", "<ApplicationVersion>76</ApplicationVersion>", cs, count=1)
if a != 1 or b != 1: raise SystemExit("Metadados de versão não encontrados")
project.write_text(cs, encoding="utf-8")
(root / "CHANGELOG-2.9.0.md").write_text("""# SonLVL Mobile 2.9.0

## Editor visual de Tiles 8×8

- Modo Tiles exibe a arte carregada como atlas dividido em células 8×8.
- Toque para selecionar um Tile e visualizar sua posição no atlas.
- Grade visual e contorno destacado identificam o Tile selecionado.
- Modo de pintura permite editar pixels do Tile usando a cor ativa da paleta.
- Pintura limitada ao Tile selecionado para evitar alterações acidentais em células vizinhas.
- Cada traço é agrupado no histórico global Undo/Redo, com até 100 estados.
- Android versionCode 76.
""", encoding="utf-8")
print("Editor visual de Tiles 8x8 aplicado; versão 2.9.0.")
