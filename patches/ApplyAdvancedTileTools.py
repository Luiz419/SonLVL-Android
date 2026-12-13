from pathlib import Path
import re

root = Path("source")

def one(name):
    matches = list(root.rglob(name))
    if len(matches) != 1:
        raise SystemExit(f"{name}: esperado 1 arquivo, encontrado {len(matches)}")
    return matches[0]

wp = one("EditorWorkspace.cs")
w = wp.read_text(encoding="utf-8")

if "CopySelectedArtTile" not in w:
    anchor = "    public int ArtTileColumns => ArtPixels is { } a ? (a.GetLength(0) + 7) / 8 : 0;\n"
    code = """    private byte[,]? _artTileClipboard;
    public bool HasArtTileClipboard => _artTileClipboard is not null;

    private bool TryGetFullSelectedArtTile(out byte[,] art, out int ox, out int oy)
    {
        art = ArtPixels!;
        ox = oy = 0;
        if (art is null || SelectedArtTileIndex < 0 || ArtTileColumns == 0) return false;
        ox = (SelectedArtTileIndex % ArtTileColumns) * 8;
        oy = (SelectedArtTileIndex / ArtTileColumns) * 8;
        return ox + 8 <= art.GetLength(0) && oy + 8 <= art.GetLength(1);
    }

    public bool CopySelectedArtTile()
    {
        if (!TryGetFullSelectedArtTile(out var art, out int ox, out int oy)) return false;
        var copy = new byte[8, 8];
        for (int y = 0; y < 8; y++)
            for (int x = 0; x < 8; x++)
                copy[x, y] = art[ox + x, oy + y];
        _artTileClipboard = copy;
        return true;
    }

    public bool PasteSelectedArtTile()
    {
        if (_artTileClipboard is null || !TryGetFullSelectedArtTile(out var art, out int ox, out int oy)) return false;
        bool changed = false;
        for (int y = 0; y < 8; y++)
            for (int x = 0; x < 8; x++)
                if (art[ox + x, oy + y] != _artTileClipboard[x, y]) changed = true;
        if (!changed) return false;
        BeginArtTileStroke();
        for (int y = 0; y < 8; y++)
            for (int x = 0; x < 8; x++)
                art[ox + x, oy + y] = _artTileClipboard[x, y];
        EndArtTileStroke();
        return true;
    }

    public bool FlipSelectedArtTile(bool horizontal)
    {
        if (!TryGetFullSelectedArtTile(out var art, out int ox, out int oy)) return false;
        BeginArtTileStroke();
        for (int y = 0; y < (horizontal ? 8 : 4); y++)
            for (int x = 0; x < (horizontal ? 4 : 8); x++)
            {
                int sx = horizontal ? 7 - x : x;
                int sy = horizontal ? y : 7 - y;
                byte value = art[ox + x, oy + y];
                art[ox + x, oy + y] = art[ox + sx, oy + sy];
                art[ox + sx, oy + sy] = value;
            }
        EndArtTileStroke();
        return true;
    }

    public bool RotateSelectedArtTileClockwise()
    {
        if (!TryGetFullSelectedArtTile(out var art, out int ox, out int oy)) return false;
        var rotated = new byte[8, 8];
        for (int y = 0; y < 8; y++)
            for (int x = 0; x < 8; x++)
                rotated[7 - y, x] = art[ox + x, oy + y];
        BeginArtTileStroke();
        for (int y = 0; y < 8; y++)
            for (int x = 0; x < 8; x++)
                art[ox + x, oy + y] = rotated[x, y];
        EndArtTileStroke();
        return true;
    }

"""
    if w.count(anchor) != 1:
        raise SystemExit("Âncora ArtTileColumns não encontrada")
    w = w.replace(anchor, code + anchor, 1)
    wp.write_text(w, encoding="utf-8")

mp = one("MainPage.cs")
m = mp.read_text(encoding="utf-8")
button_anchor = '        modes.Add(MakeButton("Selecionar cor da paleta", OpenPaletteEditor));\n'
buttons = button_anchor + """        modes.Add(MakeButton("Copiar Tile", CopySelectedArtTile));
        modes.Add(MakeButton("Colar Tile", PasteSelectedArtTile));
        modes.Add(MakeButton("Espelhar Tile X", () => TransformSelectedArtTile(false)));
        modes.Add(MakeButton("Espelhar Tile Y", () => TransformSelectedArtTile(true)));
        modes.Add(MakeButton("Girar Tile 90°", RotateSelectedArtTile));
"""
if 'MakeButton("Copiar Tile"' not in m:
    if m.count(button_anchor) != 1:
        raise SystemExit("Âncora dos botões do Editor de Tiles não encontrada")
    m = m.replace(button_anchor, buttons, 1)

helper_anchor = "    private void SelectArtTileAt(float screenX, float screenY)\n"
helpers = """    private Task CopySelectedArtTile()
    {
        bool ok = _workspace.CopySelectedArtTile();
        return DisplayAlert("Editor de Tiles", ok ? "Tile copiado para a área de transferência." : "Selecione um Tile completo de 8×8.", "OK");
    }

    private Task PasteSelectedArtTile()
    {
        bool ok = _workspace.PasteSelectedArtTile();
        if (ok) _canvas.Invalidate();
        return DisplayAlert("Editor de Tiles", ok ? "Tile colado. A operação pode ser desfeita." : "Não há Tile copiado ou o Tile selecionado não é completo.", "OK");
    }

    private Task TransformSelectedArtTile(bool horizontal)
    {
        bool ok = _workspace.FlipSelectedArtTile(horizontal);
        if (ok) _canvas.Invalidate();
        return ok ? Task.CompletedTask : DisplayAlert("Editor de Tiles", "Selecione um Tile completo de 8×8.", "OK");
    }

    private Task RotateSelectedArtTile()
    {
        bool ok = _workspace.RotateSelectedArtTileClockwise();
        if (ok) _canvas.Invalidate();
        return ok ? Task.CompletedTask : DisplayAlert("Editor de Tiles", "Selecione um Tile completo de 8×8.", "OK");
    }

"""
if "private Task CopySelectedArtTile()" not in m:
    if m.count(helper_anchor) != 1:
        raise SystemExit("Ponto de inserção dos comandos de Tiles não encontrado")
    m = m.replace(helper_anchor, helpers + helper_anchor, 1)
mp.write_text(m, encoding="utf-8")

project = one("SonLVL.Mobile.csproj")
cs = project.read_text(encoding="utf-8")
cs, a = re.subn(r"<ApplicationDisplayVersion>[^<]+</ApplicationDisplayVersion>", "<ApplicationDisplayVersion>3.0.0</ApplicationDisplayVersion>", cs, count=1)
cs, b = re.subn(r"<ApplicationVersion>\d+</ApplicationVersion>", "<ApplicationVersion>77</ApplicationVersion>", cs, count=1)
if a != 1 or b != 1:
    raise SystemExit("Metadados de versão não encontrados")
project.write_text(cs, encoding="utf-8")

(root / "CHANGELOG-3.0.0.md").write_text("""# SonLVL Mobile 3.0.0

## Ferramentas avançadas de Tiles 8×8

- Copiar e colar o Tile selecionado usando uma área de transferência interna.
- Espelhar horizontalmente e verticalmente.
- Girar 90 graus no sentido horário.
- Operações aplicadas apenas a Tiles completos de 8×8 pixels.
- Transformações e colagem registradas no histórico Undo/Redo do editor de Tiles.
- Android versionCode 77.
""", encoding="utf-8")
print("Ferramentas avançadas de Tiles aplicadas; versão 3.0.0.")
